import asyncio, json, os, requests
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonCommands, Update
from telegram.ext import Application, ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8711420029"))
CONFIG_FILE, USERS_FILE = "config.json", "users.json"

DEFAULT_CONFIG = {
    "api_url": os.environ.get("API_URL", ""),
    "banner_url": os.environ.get("BANNER_URL", ""),
    "force_channel": "@DarkXgiveawayy",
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

def track_user(uid):
    u = load_json(USERS_FILE, [])
    if uid not in u:
        u.append(uid)
        save_json(USERS_FILE, u)

def is_verified(uid, cfg):
    if uid == ADMIN_ID or not cfg["force_channel"].strip():
        return True
    return uid in cfg.get("verified_users", [])

def mark_verified(uid, cfg):
    v = cfg.setdefault("verified_users", [])
    if uid not in v:
        v.append(uid)
        save_json(CONFIG_FILE, cfg)

async def send_home(msg, user, cfg, edit=False):
    text = cfg["welcome_text"].replace("{name}", user.first_name)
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
        BotCommand("build", "👨‍💻 About Our Builder"),
        BotCommand("about", "ℹ️ About This Bot"),
        BotCommand("help", "📖 Show Help & Commands"),
        BotCommand("admin", "⚙️ Admin Panel (Owner)"),
        BotCommand("cancel", "❌ Cancel Action"),
    ])
    await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())

def main_kb(cfg, is_adm=False):
    ch, sup = cfg["force_channel"].lstrip("@"), cfg["support_user"].lstrip("@")
    rows = [
        [InlineKeyboardButton("🔍 ʟᴏᴏᴋᴜᴘ ɴᴜᴍʙᴇʀ", callback_data="m_lookup"), InlineKeyboardButton("ℹ️ ᴀʙᴏᴜᴛ ʙᴏᴛ", callback_data="m_about")],
        [InlineKeyboardButton("👨‍💻 ʙᴜɪʟᴅᴇʀ", callback_data="m_build"), InlineKeyboardButton("📖 ʜᴇʟᴘ", callback_data="m_help")],
        [InlineKeyboardButton("📢 ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ", url=f"https://t.me/{ch}"), InlineKeyboardButton("💬 sᴜᴘᴘᴏʀᴛ", url=f"https://t.me/{sup}")],
    ]
    if is_adm: rows.append([InlineKeyboardButton("⚙️ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ", callback_data="a_ref")])
    return InlineKeyboardMarkup(rows)

def back_kb(cfg, extra=None):
    rows = [extra] if extra else []
    rows.append([InlineKeyboardButton("🔍 ʟᴏᴏᴋᴜᴘ ᴀɢᴀɪɴ", callback_data="m_lookup"), InlineKeyboardButton("📢 ᴄʜᴀɴɴᴇʟ", url=f"https://t.me/{cfg['force_channel'].lstrip('@')}")])
    rows.append([InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data="m_home")])
    return InlineKeyboardMarkup(rows)

def fj_kb(cfg):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ", url=f"https://t.me/{cfg['force_channel'].lstrip('@')}")],
        [InlineKeyboardButton("✅ ɪ ᴊᴏɪɴᴇᴅ — ᴠᴇʀɪꜰʏ", callback_data="check_join")],
    ])

def adm_kb(cfg):
    m = "🔴 ᴍᴀɪɴᴛ: ᴏɴ" if cfg["maintenance"] else "🟢 ᴍᴀɪɴᴛ: ᴏꜰꜰ"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 sᴛᴀᴛs", callback_data="a_stats"), InlineKeyboardButton(m, callback_data="a_maint")],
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
        f"├─ 📢 <b>Channel:</b> {cfg['force_channel']} | 👨‍💻 {cfg['support_user']}\n"
        f"├─ 🛠 <b>Maintenance:</b> {'🔴 ON' if cfg['maintenance'] else '🟢 OFF'}\n"
        f"╰─ 🔌 <b>API:</b> {api}"
    )

async def start_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    track_user(u.id)
    if cfg["maintenance"] and u.id != ADMIN_ID:
        return await update.message.reply_text("<blockquote><b>🛠 MAINTENANCE</b></blockquote>\nBot is temporarily paused. Back soon!", parse_mode="HTML", reply_markup=back_kb(cfg))
    if not is_verified(u.id, cfg):
        return await update.message.reply_text(f"<blockquote><b>🔒 ACCESS LOCKED</b></blockquote>\n╭─ Join <b>{cfg['force_channel']}</b> first\n╰─ Then tap <b>Verify</b> to unlock!", parse_mode="HTML", reply_markup=fj_kb(cfg))
    await send_home(update.message, u, cfg)

async def build_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    sup = cfg["support_user"].lstrip("@")
    await update.message.reply_text(f"<blockquote><b>⚡ ABOUT OUR BUILDER</b></blockquote>\n╭─ 🛠 Built by: <b>{cfg['support_user']}</b>\n╰─ Need a custom bot? Tap below!", parse_mode="HTML", reply_markup=back_kb(cfg, [InlineKeyboardButton(f"👨‍💻 Contact {cfg['support_user']}", url=f"https://t.me/{sup}")]))

async def about_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text(f"<blockquote><b>ℹ️ ABOUT BOT</b></blockquote>\n╭─ ⚡ Fast number lookup\n├─ 👨‍💻 Builder: <b>{cfg['support_user']}</b>\n╰─ 📢 Channel: {cfg['force_channel']}", parse_mode="HTML", reply_markup=back_kb(cfg))

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text("<blockquote><b>📖 HELP & COMMANDS</b></blockquote>\n╭─ 🚀 <code>/start</code> — Main Menu\n├─ 🔍 <code>/info &lt;num&gt;</code> — Lookup\n├─ 👨‍💻 <code>/build</code> — Developer\n╰─ ℹ️ <code>/about</code> — Bot Info", parse_mode="HTML", reply_markup=main_kb(cfg, update.effective_user.id == ADMIN_ID))

async def cancel_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("act", None)
    await update.message.reply_text("❌ Action cancelled.", reply_markup=main_kb(load_json(CONFIG_FILE, DEFAULT_CONFIG), update.effective_user.id == ADMIN_ID))

async def admin_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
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
            await edit_msg(q, f"<blockquote><b>📊 BOT STATS</b></blockquote>\n╭─ 👥 Users: <b>{len(users)}</b>\n├─ ✅ Verified: <b>{len(cfg.get('verified_users', []))}</b>\n╰─ 🔍 Lookups: <b>{cfg['total_lookups']}</b>", InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ʙᴀᴄᴋ ᴛᴏ ᴀᴅᴍɪɴ", callback_data="a_ref")]]))
        elif d == "a_maint":
            cfg["maintenance"] = not cfg["maintenance"]; save_json(CONFIG_FILE, cfg)
            await q.answer(f"Maintenance {'ON' if cfg['maintenance'] else 'OFF'}")
            await edit_msg(q, adm_text
