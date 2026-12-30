import asyncio, datetime, json, os, requests
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonCommands, Update
from telegram.ext import Application, ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8711420029"))
CONFIG_FILE, USERS_FILE = "config.json", "users.json"
PROTECTED_NUMS = {"9899764953"}
DAILY_LIMIT = 5

DEFAULT_CONFIG = {
    "api_url": os.environ.get("API_URL", ""),
    "banner_url": os.environ.get("BANNER_URL", ""),
    "force_channel": "@DarkXgiveawayy",
    "force_channels": ["@DarkXgiveawayy"],
    "uncheck_channels": [],
    "folder_url": "",
    "support_user": "@toji07777",
    "welcome_text": (
        "<blockquote><b>⚡ NUMBER TO INFO</b>\nFast • Clean • 24/7 Online</blockquote>\n"
        "╭─ <b>Welcome, {name}!</b>\n"
        "├─ 📡 <b>Status:</b> <code>🟢 Active</code>\n"
        "╰─ 💡 Send any phone number or tap below:"
    ),
    "maintenance": False,
    "total_lookups": 0,
    "verified_users": [],
    "daily_usage": {},
    "referral_reward": 2.5,
    "lookup_cost": 5.0,
    "points": {},
    "referred_by": {},
    "protected_nums": list(PROTECTED_NUMS),
}

def load_json(path, default):
    if not os.path.exists(path):
        return default.copy() if isinstance(default, dict) else list(default)
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
            return {**default, **d} if isinstance(default, dict) else d
    except Exception:
        return default.copy() if isinstance(default, dict) else list(default)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def fmt_pts(val):
    return f"{val:g}"

def get_pts(uid, cfg):
    return float(cfg.setdefault("points", {}).get(str(uid), 0.0))

def add_pts(uid, amount, cfg):
    pts = cfg.setdefault("points", {})
    pts[str(uid)] = round(float(pts.get(str(uid), 0.0)) + float(amount), 2)
    save_json(CONFIG_FILE, cfg)

def track_user(user):
    u = load_json(USERS_FILE, [])
    is_new = user.id not in u
    if is_new:
        u.append(user.id)
        save_json(USERS_FILE, u)
    return is_new

def is_verified(uid, cfg):
    if uid == ADMIN_ID or not cfg.get("force_channels", []):
        return True
    return uid in cfg.get("verified_users", [])

def mark_verified(uid, cfg):
    v = cfg.setdefault("verified_users", [])
    if uid not in v:
        v.append(uid)
        save_json(CONFIG_FILE, cfg)

async def missing_channels(bot, uid, cfg):
    missing = []
    for ch in cfg.get("force_channels", []):
        try:
            m = await bot.get_chat_member(chat_id=ch, user_id=uid)
            if m.status not in ("member", "administrator", "creator"):
                missing.append(ch)
        except Exception:
            missing.append(ch)
    return missing
async def send_home(msg, user, cfg, edit=False):
    pts = get_pts(user.id, cfg)
    text = (
        cfg["welcome_text"].replace("{name}", user.first_name)
        + f"\n\n<blockquote>💎 <b>Your Points:</b> <code>{fmt_pts(pts)}</code>  |  🔍 <b>Lookup Cost:</b> <code>{fmt_pts(cfg['lookup_cost'])}</code> pts</blockquote>"
    )
    kb = main_kb(cfg, user.id == ADMIN_ID)
    if edit:
        try:
            return await (msg.edit_caption(caption=text, parse_mode="HTML", reply_markup=kb) if msg.photo else msg.edit_text(text, parse_mode="HTML", reply_markup=kb))
        except Exception:
            pass
    banner = cfg.get("banner_url", "").strip()
    if banner:
        try: return await msg.reply_photo(photo=banner, caption=text, parse_mode="HTML", reply_markup=kb)
        except Exception: pass
    if os.path.exists("banner.jpg"):
        try:
            with open("banner.jpg", "rb") as f:
                return await msg.reply_photo(photo=f, caption=text, parse_mode="HTML", reply_markup=kb)
        except Exception: pass
    await msg.reply_text(text, parse_mode="HTML", reply_markup=kb)

async def post_init(app: Application):
    await app.bot.set_my_commands([
        BotCommand("start", "🚀 Start The Bot"),
        BotCommand("info", "🔍 Lookup Phone Number"),
        BotCommand("refer", "🎁 Referral Link & Points"),
        BotCommand("build", "👨‍💻 About Our Builder"),
        BotCommand("about", "ℹ️ About This Bot"),
        BotCommand("help", "📖 Show Help & Commands"),
        BotCommand("admin", "⚙️ Admin Panel (Owner)"),
        BotCommand("addpts", "💎 Add Points to User (Owner)"),
        BotCommand("addnum", "🛡 Add Protected Number (Owner)"),
        BotCommand("rmch", "🗑 Remove Channel (Owner)"),
        BotCommand("cancel", "❌ Cancel Action"),
    ])
    await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())

def main_kb(cfg, is_adm=False):
    ch = (cfg.get("force_channels") or [cfg.get("force_channel", "@DarkXgiveawayy")])[0].lstrip("@")
    sup = cfg["support_user"].lstrip("@")
    rows = [
        [InlineKeyboardButton("🔍 ʟᴏᴏᴋᴜᴘ ɴᴜᴍʙᴇʀ", callback_data="m_lookup"), InlineKeyboardButton("🎁 ʀᴇꜰᴇʀ & ᴇᴀʀɴ", callback_data="m_refer")],
        [InlineKeyboardButton("ℹ️ ᴀʙᴏᴜᴛ ʙᴏᴛ", callback_data="m_about"), InlineKeyboardButton("👨‍💻 ʙᴜɪʟᴅᴇʀ", callback_data="m_build")],
        [InlineKeyboardButton("📖 ʜᴇʟᴘ", callback_data="m_help"), InlineKeyboardButton("💬 sᴜᴘᴘᴏʀᴛ", url=f"https://t.me/{sup}")],
        [InlineKeyboardButton("📢 ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ", url=f"https://t.me/{ch}")],
    ]
    if is_adm: rows.append([InlineKeyboardButton("⚙️ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ", callback_data="a_ref")])
    return InlineKeyboardMarkup(rows)

def back_kb(cfg, extra=None):
    rows = [extra] if extra else []
    rows.append([InlineKeyboardButton("🔍 ʟᴏᴏᴋᴜᴘ ᴀɢᴀɪɴ", callback_data="m_lookup"), InlineKeyboardButton("🎁 ʀᴇꜰᴇʀ & ᴇᴀʀɴ", callback_data="m_refer")])
    rows.append([InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data="m_home")])
    return InlineKeyboardMarkup(rows)

def fj_kb(cfg):
    rows = []
    if cfg.get("folder_url", "").strip():
        rows.append([InlineKeyboardButton("📂 ᴊᴏɪɴ ꜰᴏʟᴅᴇʀ", url=cfg["folder_url"].strip())])
    for ch in cfg.get("force_channels", []):
        rows.append([InlineKeyboardButton(f"📢 ᴊᴏɪɴ {ch} ✅", url=f"https://t.me/{ch.lstrip('@')}")])
    for ch in cfg.get("uncheck_channels", []):
        url = ch if ch.startswith("http") else f"https://t.me/{ch.lstrip('@')}"
        label = ch if not ch.startswith("http") else "📢 ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ"
        rows.append([InlineKeyboardButton(label, url=url)])
    rows.append([InlineKeyboardButton("✅ ɪ ᴊᴏɪɴᴇᴅ — ᴠᴇʀɪꜰʏ", callback_data="check_join")])
    return InlineKeyboardMarkup(rows)

def adm_kb(cfg):
    m = "🔴 ᴍᴀɪɴᴛ: ᴏɴ" if cfg["maintenance"] else "🟢 ᴍᴀɪɴᴛ: ᴏꜰꜰ"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 sᴛᴀᴛs", callback_data="a_stats"), InlineKeyboardButton(m, callback_data="a_maint")],
        [InlineKeyboardButton("🎁 sᴇᴛ ʀᴇꜰᴇʀʀᴀʟ", callback_data="a_rpts"), InlineKeyboardButton("💎 sᴇᴛ ʟᴏᴏᴋᴜᴘ ᴄᴏsᴛ", callback_data="a_lcost")],
        [InlineKeyboardButton("🔌 sᴇᴛ ᴀᴘɪ ᴜʀʟ", callback_data="a_api"), InlineKeyboardButton("🖼 sᴇᴛ ʙᴀɴɴᴇʀ", callback_data="a_ban")],
        [InlineKeyboardButton("📢 sᴇᴛ ᴄʜᴀɴɴᴇʟ", callback_data="a_ch"), InlineKeyboardButton("👨‍💻 sᴇᴛ sᴜᴘᴘᴏʀᴛ", callback_data="a_sup")],
        [InlineKeyboardButton("📝 sᴇᴛ ᴡᴇʟᴄᴏᴍᴇ", callback_data="a_wel"), InlineKeyboardButton("📣 ʙʀᴏᴀᴅᴄᴀsᴛ", callback_data="a_bc")],
        [InlineKeyboardButton("🔄 ʀᴇꜰʀᴇsʜ", callback_data="a_ref"), InlineKeyboardButton("🔙 ᴍᴀɪɴ ᴍᴇɴᴜ", callback_data="m_home")],
    ])

def adm_text(cfg, cnt):
    api = f"<code>{cfg['api_url']}</code>" if cfg["api_url"] else "🔴 <i>Not set</i>"
    ban = "🟢 Set" if (cfg.get("banner_url") or os.path.exists("banner.jpg")) else "🔴 None"
    return (
        f"<blockquote><b>⚙️ ADMIN CONTROL PANEL</b></blockquote>\n"
        f"╭─ 👥 <b>Users:</b> {cnt} | ✅ <b>Verified:</b> {len(cfg.get('verified_users', []))}\n"
        f"├─ 🔍 <b>Lookups:</b> {cfg['total_lookups']} | 🖼 <b>Banner:</b> {ban}\n"
        f"├─ 🎁 <b>1 Referral:</b> <code>{fmt_pts(cfg['referral_reward'])}</code> pts | 💎 <b>Lookup Cost:</b> <code>{fmt_pts(cfg['lookup_cost'])}</code> pts\n"
        f"├─ 📢 <b>Check:</b> {len(cfg.get('force_channels', []))} | 🔓 <b>Uncheck:</b> {len(cfg.get('uncheck_channels', []))} | 📂 <b>Folder:</b> {'🟢 Set' if cfg.get('folder_url') else '🔴 None'}\n"
        f"├─ 👨‍💻 <b>Support:</b> {cfg['support_user']} | 🛠 <b>Maint:</b> {'🔴 ON' if cfg['maintenance'] else '🟢 OFF'}\n"
        f"╰─ 🔌 <b>API:</b> {api}"
    )
async def start_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    is_new = track_user(u)

    if is_new and ctx.args and ctx.args[0].isdigit():
        ref_id = int(ctx.args[0])
        if ref_id != u.id and str(u.id) not in cfg.get("referred_by", {}):
            cfg.setdefault("referred_by", {})[str(u.id)] = ref_id
            reward = float(cfg.get("referral_reward", 2.5))
            add_pts(ref_id, reward, cfg)
            try:
                await ctx.bot.send_message(
                    ref_id,
                    f"🎉 <b>New Referral!</b>\n╭─ 👤 <b>{u.first_name}</b> joined via your link!\n╰─ 💎 You earned <b>+{fmt_pts(reward)} points</b> (Total: <code>{fmt_pts(get_pts(ref_id, cfg))}</code>)",
                    parse_mode="HTML",
                )
            except Exception:
                pass

    if is_new and u.id != ADMIN_ID:
        try:
            await ctx.bot.send_message(ADMIN_ID, f"🆕 <b>New User:</b> {u.first_name} (@{u.username or 'none'})\n🆔 <code>{u.id}</code>", parse_mode="HTML")
        except Exception:
            pass
    if cfg["maintenance"] and u.id != ADMIN_ID:
        return await update.message.reply_text("<blockquote><b>🛠 MAINTENANCE</b></blockquote>\nBot is temporarily paused. Back soon!", parse_mode="HTML", reply_markup=back_kb(cfg))
    if u.id != ADMIN_ID and cfg.get("force_channels", []):
        missing = await missing_channels(ctx.bot, u.id, cfg)
        if missing:
            return await update.message.reply_text(
                f"<blockquote><b>🔒 ACCESS LOCKED</b></blockquote>\n╭─ Please join: <b>{', '.join(missing)}</b>\n╰─ Then tap <b>Verify</b> to unlock!",
                parse_mode="HTML",
                reply_markup=fj_kb(cfg),
            )
    await send_home(update.message, u, cfg)

async def refer_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    bot_user = (await ctx.bot.get_me()).username
    link = f"https://t.me/{bot_user}?start={u.id}"
    pts = get_pts(u.id, cfg)
    text = (
        f"<blockquote><b>🎁 REFER & EARN POINTS</b></blockquote>\n"
        f"╭─ 💎 <b>Your Points:</b> <code>{fmt_pts(pts)}</code>\n"
        f"├─ 👥 <b>1 Referral =</b> <code>+{fmt_pts(cfg['referral_reward'])}</code> pts\n"
        f"├─ 🔍 <b>1 Lookup =</b> <code>{fmt_pts(cfg['lookup_cost'])}</code> pts\n"
        f"╰─ 🔗 <b>Your Link:</b>\n<code>{link}</code>"
    )
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=back_kb(cfg))

async def build_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    sup = cfg["support_user"].lstrip("@")
    await update.message.reply_text(f"<blockquote><b>⚡ ABOUT OUR BUILDER</b></blockquote>\n╭─ 🛠 Built by: <b>{cfg['support_user']}</b>\n╰─ Need a custom bot? Tap below!", parse_mode="HTML", reply_markup=back_kb(cfg, [InlineKeyboardButton(f"👨‍💻 Contact {cfg['support_user']}", url=f"https://t.me/{sup}")]))

async def about_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text(f"<blockquote><b>ℹ️ ABOUT BOT</b></blockquote>\n╭─ ⚡ Fast number lookup\n├─ 👨‍💻 Builder: <b>{cfg['support_user']}</b>\n╰─ 📢 Channel: {cfg['force_channel']}", parse_mode="HTML", reply_markup=back_kb(cfg))

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text("<blockquote><b>📖 HELP & COMMANDS</b></blockquote>\n╭─ 🚀 <code>/start</code> — Main Menu\n├─ 🔍 <code>/info &lt;num&gt;</code> — Lookup\n├─ 🎁 <code>/refer</code> — Referral Link & Points\n├─ 👨‍💻 <code>/build</code> — Developer\n╰─ ℹ️ <code>/about</code> — Bot Info", parse_mode="HTML", reply_markup=main_kb(cfg, update.effective_user.id == ADMIN_ID))

async def cancel_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    ctx.user_data.pop("act", None)
    await update.message.reply_text("❌ Action cancelled.", reply_markup=main_kb(load_json(CONFIG_FILE, DEFAULT_CONFIG), update.effective_user.id == ADMIN_ID))

async def admin_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    if update.effective_user.id != ADMIN_ID:
        return await update.message.reply_text("⛔ Owner only.", reply_markup=back_kb(cfg))
    await update.message.reply_text(adm_text(cfg, len(load_json(USERS_FILE, []))), parse_mode="HTML", reply_markup=adm_kb(cfg))

async def edit_msg(q, text, kb):
    if q.message.photo: await q.message.edit_caption(caption=text, parse_mode="HTML", reply_markup=kb)
    else: await q.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
async def cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q, uid = update.callback_query, update.callback_query.from_user.id
    d, cfg, users = q.data, load_json(CONFIG_FILE, DEFAULT_CONFIG), load_json(USERS_FILE, [])
    ckb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="a_can")]])

    if d.startswith("a_"):
        if uid != ADMIN_ID: return await q.answer("⛔ Owner only!", show_alert=True)
        if d in ("a_can", "a_ref"):
            ctx.user_data.pop("act", None); await q.answer("Updated")
            try: await edit_msg(q, adm_text(cfg, len(users)), adm_kb(cfg))
            except Exception: pass
        elif d == "a_stats":
            await q.answer()
            await edit_msg(q, f"<blockquote><b>📊 BOT STATS</b></blockquote>\n╭─ 👥 Users: <b>{len(users)}</b>\n├─ ✅ Verified: <b>{len(cfg.get('verified_users', []))}</b>\n├─ 🎁 1 Referral: <b>{fmt_pts(cfg['referral_reward'])}</b> pts\n├─ 💎 Lookup Cost: <b>{fmt_pts(cfg['lookup_cost'])}</b> pts\n╰─ 🔍 Lookups: <b>{cfg['total_lookups']}</b>", InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴀᴅᴍɪɴ", callback_data="a_ref")]]))
        elif d == "a_maint":
            cfg["maintenance"] = not cfg["maintenance"]; save_json(CONFIG_FILE, cfg)
            await q.answer(f"Maintenance {'ON' if cfg['maintenance'] else 'OFF'}")
            await edit_msg(q, adm_text(cfg, len(users)), adm_kb(cfg))
        elif d == "a_rpts":
            ctx.user_data["act"] = "rpts"; await q.answer()
            await q.message.reply_text(f"🎁 Send new <b>points per referral</b> (current: <code>{fmt_pts(cfg['referral_reward'])}</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_lcost":
            ctx.user_data["act"] = "lcost"; await q.answer()
            await q.message.reply_text(f"💎 Send new <b>points cost per lookup</b> (current: <code>{fmt_pts(cfg['lookup_cost'])}</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_api":
            ctx.user_data["act"] = "api"; await q.answer()
            await q.message.reply_text("🔌 Send new <b>API_URL</b> (or <code>clear</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_ban":
            ctx.user_data["act"] = "ban"; await q.answer()
            await q.message.reply_text("🖼 Send a direct <b>Banner Image URL</b> (https://... or <code>clear</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_ch":
            await q.answer()
            ch_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ ᴄʜᴇᴄᴋ ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟs", callback_data="a_ch_chk")],
                [InlineKeyboardButton("🔓 ᴜɴᴄʜᴇᴄᴋ ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟs", callback_data="a_ch_unc")],
                [InlineKeyboardButton("📂 sᴇᴛ ᴄʜᴀᴛ ꜰᴏʟᴅᴇʀ", callback_data="a_fld")],
                [InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴀᴅᴍɪɴ", callback_data="a_ref")],
            ])
            chk = ", ".join(cfg.get("force_channels", [])) or "None"
            unc = ", ".join(cfg.get("uncheck_channels", [])) or "None"
            fld = cfg.get("folder_url") or "None"
            await edit_msg(
                q,
                f"<blockquote><b>📢 CHANNEL SETTINGS</b></blockquote>\n"
                f"╭─ ✅ <b>Check Join (Verified):</b> <code>{chk}</code>\n"
                f"├─ 🔓 <b>Uncheck Join (No Verify):</b> <code>{unc}</code>\n"
                f"╰─ 📂 <b>Chat Folder:</b> <code>{fld}</code>",
                ch_kb,
            )
        elif d == "a_ch_chk":
            ctx.user_data["act"] = "ch_chk"; await q.answer()
            await q.message.reply_text("✅ Send <b>Check Join</b> channels separated by commas (bot must be Admin in these):\nExample: <code>@DarkXgiveawayy, @Channel2</code>\n(or send <code>clear</code>)", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_ch_unc":
            ctx.user_data["act"] = "ch_unc"; await q.answer()
            await q.message.reply_text("🔓 Send <b>Uncheck Join</b> channels/links separated by commas (no verification):\nExample: <code>@PromoChannel, https://t.me/+abc123</code>\n(or send <code>clear</code>)", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_fld":
            ctx.user_data["act"] = "fld"; await q.answer()
            await q.message.reply_text("📂 Send your <b>Telegram Chat Folder link</b> (e.g. <code>https://t.me/addlist/...</code>) or <code>clear</code>:", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_sup":
            ctx.user_data["act"] = "sup"; await q.answer()
            await q.message.reply_text("👨‍💻 Send new <b>Support username</b> (e.g. <code>@toji07777</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_wel":
            ctx.user_data["act"] = "wel"; await q.answer()
            await q.message.reply_text("📝 Send new <b>Welcome text</b> (HTML + <code>{name}</code> supported):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_bc":
            ctx.user_data["act"] = "bc"; await q.answer()
            await q.message.reply_text(f"📣 Send broadcast message for <b>{len(users)}</b> users:", parse_mode="HTML", reply_markup=ckb)
        return

    if d == "check_join":
        missing = await missing_channels(ctx.bot, uid, cfg)
        if not missing:
            mark_verified(uid, cfg)
            await q.answer("✅ Verified! Welcome!")
            return await send_home(q.message, q.from_user, cfg, edit=True)
        return await q.answer(f"❌ Join first: {', '.join(missing)}\n(Make sure bot is Admin in each Check Join channel!)", show_alert=True)

    await q.answer()
    hb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data="m_home")]])
    if d == "m_home":
        await send_home(q.message, q.from_user, cfg, edit=True)
    elif d == "m_refer":
        bot_user = (await ctx.bot.get_me()).username
        link = f"https://t.me/{bot_user}?start={uid}"
        pts = get_pts(uid, cfg)
        await edit_msg(q, f"<blockquote><b>🎁 REFER & EARN POINTS</b></blockquote>\n╭─ 💎 <b>Your Points:</b> <code>{fmt_pts(pts)}</code>\n├─ 👥 <b>1 Referral =</b> <code>+{fmt_pts(cfg['referral_reward'])}</code> pts\n├─ 🔍 <b>1 Lookup =</b> <code>{fmt_pts(cfg['lookup_cost'])}</code> pts\n╰─ 🔗 <b>Your Link:</b>\n<code>{link}</code>", hb)
    elif d == "m_lookup":
        pts = get_pts(uid, cfg)
        cost = float(cfg.get("lookup_cost", 5.0))
        if uid != ADMIN_ID and pts < cost:
            bot_user = (await ctx.bot.get_me()).username
            link = f"https://t.me/{bot_user}?start={uid}"
            return await edit_msg(q, f"<blockquote><b>🔒 NEED {fmt_pts(cost)} POINTS</b></blockquote>\n╭─ 💎 <b>Your Points:</b> <code>{fmt_pts(pts)}/{fmt_pts(cost)}</code>\n├─ 🎁 <b>1 Referral =</b> <code>{fmt_pts(cfg['referral_reward'])}</code> points\n╰─ 🔗 <b>Share your link to earn:</b>\n<code>{link}</code>", hb)
        await edit_msg(q, "<blockquote><b>🔍 NUMBER LOOKUP</b></blockquote>\n╭─ Send any phone number directly\n╰─ Or use: <code>/info 9876543210</code>", hb)
    elif d == "m_build":
        sup = cfg["support_user"].lstrip("@")
        await edit_msg(q, f"<blockquote><b>⚡ ABOUT OUR BUILDER</b></blockquote>\n╭─ 🛠 Built by: <b>{cfg['support_user']}</b>\n╰─ Need a custom bot? Tap below!", back_kb(cfg, [InlineKeyboardButton(f"👨‍💻 Contact {cfg['support_user']}", url=f"https://t.me/{sup}")]))
    elif d == "m_about":
        await edit_msg(q, f"<blockquote><b>ℹ️ ABOUT BOT</b></blockquote>\n╭─ ⚡ Fast lookup\n├─ 👨‍💻 Builder: <b>{cfg['support_user']}</b>\n╰─ 📢 Channel: {cfg['force_channel']}", back_kb(cfg))
    elif d == "m_help":
        await edit_msg(q, "<blockquote><b>📖 HELP & COMMANDS</b></blockquote>\n╭─ 🚀 <code>/start</code> — Main Menu\n├─ 🔍 <code>/info &lt;num&gt;</code> — Lookup\n├─ 🎁 <code>/refer</code> — Referral Link & Points\n├─ 👨‍💻 <code>/build</code> — Developer\n╰─ ℹ️ <code>/about</code> — Bot Info", hb)
async def lookup(update: Update, ctx: ContextTypes.DEFAULT_TYPE, num: str):
    if not update.message:
        return
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    track_user(u)
    if cfg["maintenance"] and u.id != ADMIN_ID:
        return await update.message.reply_text("<blockquote><b>🛠 MAINTENANCE</b></blockquote>\nBack soon!", parse_mode="HTML", reply_markup=back_kb(cfg))
    if u.id != ADMIN_ID and cfg.get("force_channels", []):
        missing = await missing_channels(ctx.bot, u.id, cfg)
        if missing:
            return await update.message.reply_text(
                f"<blockquote><b>🔒 ACCESS LOCKED</b></blockquote>\n╭─ Please rejoin: <b>{', '.join(missing)}</b>\n╰─ Then tap <b>Verify</b> to continue.",
                parse_mode="HTML",
                reply_markup=fj_kb(cfg),
            )

    clean = num.strip().replace(" ", "").replace("-", "")
    digits = clean.lstrip("+")
    if not digits.isdigit() or len(digits) < 7:
        return await update.message.reply_text("⚠️ Invalid number. Example: <code>/info 9876543210</code>", parse_mode="HTML", reply_markup=back_kb(cfg))

    if any(digits.endswith(p) for p in cfg.get("protected_nums", list(PROTECTED_NUMS))):
        return await update.message.reply_text("😂😂😂\n<blockquote><b>Son, don't find the info of your big B! 😎</b></blockquote>", parse_mode="HTML", reply_markup=back_kb(cfg))

    cost = float(cfg.get("lookup_cost", 5.0))
    if u.id != ADMIN_ID:
        pts = get_pts(u.id, cfg)
        if pts < cost:
            bot_user = (await ctx.bot.get_me()).username
            link = f"https://t.me/{bot_user}?start={u.id}"
            return await update.message.reply_text(f"<blockquote><b>🔒 NEED {fmt_pts(cost)} POINTS</b></blockquote>\n╭─ 💎 <b>Your Points:</b> <code>{fmt_pts(pts)}/{fmt_pts(cost)}</code>\n├─ 🎁 <b>1 Referral =</b> <code>{fmt_pts(cfg['referral_reward'])}</code> points\n╰─ 🔗 <b>Share your link to earn:</b>\n<code>{link}</code>", parse_mode="HTML", reply_markup=back_kb(cfg))

    api = cfg["api_url"].strip()
    if not api:
        return await update.message.reply_text(f"<blockquote><b>📲 NUMBER RECEIVED</b></blockquote>\n╭─ 📱 <b>Number:</b> <code>{clean}</code>\n╰─ ⚠️ API not set yet (use <code>/admin</code>).", parse_mode="HTML", reply_markup=back_kb(cfg))
    msg = await update.message.reply_text("⏳ <i>Checking number...</i>", parse_mode="HTML")
    try:
        r = requests.get(f"{api}{clean}" if api.endswith(("=", "/")) else f"{api}?number={clean}", timeout=15).json()
        if "message" in r and str(r.get("message")).lower() == "unauthorized":
            return await msg.edit_text("❌ <b>API Error:</b> Unauthorized — check your API URL/key in <code>/admin</code>.", parse_mode="HTML", reply_markup=back_kb(cfg))
        if u.id != ADMIN_ID:
            add_pts(u.id, -cost, cfg)
        cfg["total_lookups"] += 1; save_json(CONFIG_FILE, cfg)
        body = (
            f"<b>🔥 Number Info Result</b>\n\n"
            f"📱 <b>Number:</b> <code>{r.get('number', clean)}</code>\n"
            f"✅ <b>Valid:</b> <code>{r.get('valid', 'N/A')}</code>\n"
            f"🌍 <b>Country:</b> <code>{r.get('country_name', 'N/A')}</code>\n"
            f"📍 <b>Location:</b> <code>{r.get('location', 'N/A')}</code>\n"
            f"📡 <b>Carrier:</b> <code>{r.get('carrier', 'N/A')}</code>\n"
            f"📞 <b>Line Type:</b> <code>{r.get('line_type', 'N/A')}</code>\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🧑‍💻 <b>Developer:</b> {cfg['support_user']}"
        )
        await msg.edit_text(body[:3900], parse_mode="HTML", reply_markup=back_kb(cfg))
    except Exception as e:
        await msg.edit_text(f"❌ Error: <code>{e}</code>", parse_mode="HTML", reply_markup=back_kb(cfg))

async def info_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    if not ctx.args:
        return await update.message.reply_text("🔍 Usage: <code>/info 9876543210</code>", parse_mode="HTML", reply_markup=back_kb(load_json(CONFIG_FILE, DEFAULT_CONFIG)))
    await lookup(update, ctx, ctx.args[0])

async def txt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    u, t = update.effective_user, update.message.text.strip()
    track_user(u)
    act = ctx.user_data.get("act")
    if u.id == ADMIN_ID and act:
        ctx.user_data.pop("act", None)
        cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
        ab = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴀᴅᴍɪɴ", callback_data="a_ref")]])
        if act == "rpts":
            try:
                cfg["referral_reward"] = float(t); save_json(CONFIG_FILE, cfg)
                await update.message.reply_text(f"✅ <b>Referral reward set to:</b> <code>{fmt_pts(cfg['referral_reward'])}</code> points", parse_mode="HTML", reply_markup=ab)
            except ValueError:
                await update.message.reply_text("⚠️ Please send a valid number (e.g. <code>2.5</code>).", parse_mode="HTML", reply_markup=ab)
        elif act == "lcost":
            try:
                cfg["lookup_cost"] = float(t); save_json(CONFIG_FILE, cfg)
                await update.message.reply_text(f"✅ <b>Lookup cost set to:</b> <code>{fmt_pts(cfg['lookup_cost'])}</code> points", parse_mode="HTML", reply_markup=ab)
            except ValueError:
                await update.message.reply_text("⚠️ Please send a valid number (e.g. <code>5</code>).", parse_mode="HTML", reply_markup=ab)
        elif act == "api":
            cfg["api_url"] = "" if t.lower() == "clear" else t; save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>API URL:</b> <code>{cfg['api_url'] or 'Cleared'}</code>", parse_mode="HTML", reply_markup=ab)
        elif act == "ban":
            cfg["banner_url"] = "" if t.lower() == "clear" else t; save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>Banner URL:</b> <code>{cfg['banner_url'] or 'Cleared'}</code>", parse_mode="HTML", reply_markup=ab)
        elif act == "ch_chk":
            if t.lower() == "clear":
                cfg["force_channels"] = []; cfg["force_channel"] = ""
            else:
                chs = [c.strip() if c.strip().startswith("@") else f"@{c.strip()}" for c in t.split(",") if c.strip()]
                cfg["force_channels"] = chs; cfg["force_channel"] = chs[0] if chs else ""
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>Check Join channels saved:</b> {', '.join(cfg['force_channels']) or 'None'}", parse_mode="HTML", reply_markup=ab)
        elif act == "ch_unc":
            if t.lower() == "clear":
                cfg["uncheck_channels"] = []
            else:
                chs = [c.strip() if (c.strip().startswith("@") or c.strip().startswith("http")) else f"@{c.strip()}" for c in t.split(",") if c.strip()]
                cfg["uncheck_channels"] = chs
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"🔓 <b>Uncheck Join channels saved:</b> {', '.join(cfg['uncheck_channels']) or 'None'}", parse_mode="HTML", reply_markup=ab)
        elif act == "fld":
            cfg["folder_url"] = "" if t.lower() == "clear" else t; save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"📂 <b>Chat Folder saved:</b> <code>{cfg['folder_url'] or 'Cleared'}</code>", parse_mode="HTML", reply_markup=ab)
        elif act == "sup":
            cfg["support_user"] = t if t.startswith("@") else f"@{t}"; save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>Support:</b> {cfg['support_user']}", parse_mode="HTML", reply_markup=ab)
        elif act == "wel":
            cfg["welcome_text"] = t; save_json(CONFIG_FILE, cfg)
            await update.message.reply_text("✅ <b>Welcome message updated!</b>", parse_mode="HTML", reply_markup=ab)
        elif act == "bc":
            users = load_json(USERS_FILE, [])
            m = await update.message.reply_text(f"📣 Broadcasting to {len(users)} users...")
            ok = fail = 0
            for x in users:
                try: await ctx.bot.send_message(x, t, parse_mode="HTML"); ok += 1; await asyncio.sleep(0.05)
                except Exception: fail += 1
            await m.edit_text(f"<blockquote><b>📊 BROADCAST DONE</b></blockquote>\n╭─ ✅ Sent: {ok}\n╰─ ❌ Failed: {fail}", parse_mode="HTML", reply_markup=ab)
        return
    if t.lstrip("+").replace(" ", "").replace("-", "").isdigit():
        await lookup(update, ctx, t)
async def addpts_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    if update.effective_user.id != ADMIN_ID:
        return await update.message.reply_text("⛔ Owner only.", reply_markup=back_kb(cfg))
    if len(ctx.args) < 2:
        return await update.message.reply_text("💎 Usage: <code>/addpts &lt;user_id&gt; &lt;points&gt;</code>\nExample: <code>/addpts 123456789 5</code>", parse_mode="HTML")
    try:
        target_id = int(ctx.args[0])
        amount = float(ctx.args[1])
    except ValueError:
        return await update.message.reply_text("⚠️ Invalid ID or points. Example: <code>/addpts 123456789 5</code>", parse_mode="HTML")
    add_pts(target_id, amount, cfg)
    total = get_pts(target_id, cfg)
    await update.message.reply_text(
        f"✅ <b>Points Added!</b>\n╭─ 🆔 User: <code>{target_id}</code>\n├─ ➕ Added: <code>+{fmt_pts(amount)}</code> pts\n╰─ 💎 New Total: <code>{fmt_pts(total)}</code> pts",
        parse_mode="HTML",
    )
    try:
        await ctx.bot.send_message(
            target_id,
            f"🎁 <b>Points Received!</b>\nAdmin added <b>+{fmt_pts(amount)} points</b> to your account.\n💎 Total Points: <code>{fmt_pts(total)}</code>",
            parse_mode="HTML",
        )
    except Exception:
        pass

async def addnum_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    if update.effective_user.id != ADMIN_ID:
        return await update.message.reply_text("⛔ Owner only.", reply_markup=back_kb(cfg))
    if not ctx.args:
        nums = ", ".join(cfg.get("protected_nums", list(PROTECTED_NUMS))) or "None"
        return await update.message.reply_text(
            f"🛡 Usage: <code>/addnum &lt;number&gt;</code>\nCurrent protected numbers: <code>{nums}</code>",
            parse_mode="HTML",
        )
    clean = ctx.args[0].strip().replace(" ", "").replace("-", "").lstrip("+")
    if not clean.isdigit() or len(clean) < 7:
        return await update.message.reply_text("⚠️ Invalid phone number.", parse_mode="HTML")
    pnums = cfg.setdefault("protected_nums", list(PROTECTED_NUMS))
    if clean not in pnums:
        pnums.append(clean)
        save_json(CONFIG_FILE, cfg)
        await update.message.reply_text(f"✅ <b>Protected number added:</b> <code>{clean}</code>", parse_mode="HTML")
    else:
        await update.message.reply_text(f"ℹ️ <code>{clean}</code> is already protected.", parse_mode="HTML")

async def rmch_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    if update.effective_user.id != ADMIN_ID:
        return await update.message.reply_text("⛔ Owner only.", reply_markup=back_kb(cfg))
    if not ctx.args:
        return await update.message.reply_text(
            "🗑 Usage: <code>/rmch @channel</code>\n"
            f"Check: <code>{', '.join(cfg.get('force_channels', [])) or 'None'}</code>\n"
            f"Uncheck: <code>{', '.join(cfg.get('uncheck_channels', [])) or 'None'}</code>",
            parse_mode="HTML",
        )
    target = ctx.args[0].strip()
    if not target.startswith(("http", "@")):
        target = f"@{target}"
    removed = False
    for key in ("force_channels", "uncheck_channels"):
        lst = cfg.get(key, [])
        if target in lst:
            lst.remove(target)
            cfg[key] = lst
            removed = True
    if removed:
        cfg["force_channel"] = cfg["force_channels"][0] if cfg.get("force_channels") else ""
        save_json(CONFIG_FILE, cfg)
        await update.message.reply_text(f"✅ Removed: <code>{target}</code>", parse_mode="HTML")
    else:
        await update.message.reply_text(f"ℹ️ <code>{target}</code> not found in your channel lists.", parse_mode="HTML")

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()
    for cmd, fn in [("start", start_cmd), ("info", info_cmd), ("refer", refer_cmd), ("build", build_cmd), ("about", about_cmd), ("help", help_cmd), ("admin", admin_cmd), ("addpts", addpts_cmd), ("addnum", addnum_cmd), ("rmch", rmch_cmd), ("cancel", cancel_cmd)]:
        app.add_handler(CommandHandler(cmd, fn))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, txt))
    print("Number to Info bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
