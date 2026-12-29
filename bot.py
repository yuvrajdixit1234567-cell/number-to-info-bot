import asyncio, json, os, requests
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonCommands, Update
from telegram.ext import Application, ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8711420029"))
CONFIG_FILE, USERS_FILE = "config.json", "users.json"

DEFAULT_CONFIG = {
    "api_url": os.environ.get("API_URL", ""),
    "force_channel": "@DarkXgiveawayy",
    "support_user": "@toji07777",
    "welcome_text": "✨ <b>Welcome, {name}!</b>\n━━━━━━━━━━━━━━━━━━━━\n📲 <b>Number To Info Bot</b> is online & ready!\n\nTap a button below or send any phone number:",
    "maintenance": False,
    "total_lookups": 0,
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

async def is_joined(uid, ctx, cfg):
    ch = cfg["force_channel"].strip()
    if not ch: return True
    try:
        return (await ctx.bot.get_chat_member(ch, uid)).status in ("member", "administrator", "creator")
    except Exception:
        return True

def main_kb(cfg, is_adm=False):
    ch, sup = cfg["force_channel"].lstrip("@"), cfg["support_user"].lstrip("@")
    rows = [
        [InlineKeyboardButton("🔍 Lookup Number", callback_data="m_lookup"), InlineKeyboardButton("ℹ️ About Bot", callback_data="m_about")],
        [InlineKeyboardButton("👨‍💻 Builder", callback_data="m_build"), InlineKeyboardButton("📖 Help", callback_data="m_help")],
        [InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{ch}"), InlineKeyboardButton("💬 Support", url=f"https://t.me/{sup}")],
    ]
    if is_adm: rows.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="a_ref")])
    return InlineKeyboardMarkup(rows)

def back_kb(cfg, extra=None):
    rows = [extra] if extra else []
    rows.append([InlineKeyboardButton("🔍 Lookup Again", callback_data="m_lookup"), InlineKeyboardButton("📢 Channel", url=f"https://t.me/{cfg['force_channel'].lstrip('@')}")])
    rows.append([InlineKeyboardButton("🔙 Back to Menu", callback_data="m_home")])
    return InlineKeyboardMarkup(rows)

def fj_kb(cfg):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/{cfg['force_channel'].lstrip('@')}")],
        [InlineKeyboardButton("✅ I Joined — Verify", callback_data="check_join")],
    ])

def adm_kb(cfg):
    m = "🔴 Maintenance: ON" if cfg["maintenance"] else "🟢 Maintenance: OFF"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Stats", callback_data="a_stats"), InlineKeyboardButton(m, callback_data="a_maint")],
        [InlineKeyboardButton("🔌 Set API URL", callback_data="a_api"), InlineKeyboardButton("📢 Set Channel", callback_data="a_ch")],
        [InlineKeyboardButton("👨‍💻 Set Support", callback_data="a_sup"), InlineKeyboardButton("📝 Set Welcome", callback_data="a_wel")],
        [InlineKeyboardButton("📣 Broadcast", callback_data="a_bc")],
        [InlineKeyboardButton("🔄 Refresh", callback_data="a_ref"), InlineKeyboardButton("🔙 Main Menu", callback_data="m_home")],
    ])

def adm_text(cfg, cnt):
    api = f"<code>{cfg['api_url']}</code>" if cfg["api_url"] else "🔴 <i>Not set</i>"
    return (
        f"⚙️ <b>Admin Control Panel</b>\n━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 <b>Users:</b> {cnt} | 🔍 <b>Lookups:</b> {cfg['total_lookups']}\n"
        f"📢 <b>Channel:</b> {cfg['force_channel']} | 👨‍💻 <b>Dev:</b> {cfg['support_user']}\n"
        f"🛠 <b>Maintenance:</b> {'🔴 ON' if cfg['maintenance'] else '🟢 OFF'}\n"
        f"🔌 <b>API URL:</b> {api}\n\nTap a button below to edit live:"
    )

async def start_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    track_user(u.id)
    if cfg["maintenance"] and u.id != ADMIN_ID:
        return await update.message.reply_text("🛠 <b>Bot is under maintenance.</b> Back soon!", parse_mode="HTML", reply_markup=back_kb(cfg))
    if not await is_joined(u.id, ctx, cfg):
        return await update.message.reply_text(f"🔒 <b>Access Locked!</b>\nJoin {cfg['force_channel']} to unlock, then tap <b>Verify</b>.", parse_mode="HTML", reply_markup=fj_kb(cfg))
    await update.message.reply_text(cfg["welcome_text"].replace("{name}", u.first_name), parse_mode="HTML", reply_markup=main_kb(cfg, u.id == ADMIN_ID))

async def build_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    sup = cfg["support_user"].lstrip("@")
    await update.message.reply_text(f"⚡ <b>About Our Builder</b>\n━━━━━━━━━━━━━━━━━━━━\n🛠 Made by <b>{cfg['support_user']}</b>.\nNeed a custom bot? Tap below!", parse_mode="HTML", reply_markup=back_kb(cfg, [InlineKeyboardButton(f"👨‍💻 Contact {cfg['support_user']}", url=f"https://t.me/{sup}")]))

async def about_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text(f"ℹ️ <b>About Number To Info Bot</b>\n━━━━━━━━━━━━━━━━━━━━\n• ⚡ Fast lookup\n• 👨‍💻 Builder: <b>{cfg['support_user']}</b>\n• 📢 Channel: {cfg['force_channel']}", parse_mode="HTML", reply_markup=back_kb(cfg))

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    await update.message.reply_text("📖 <b>Help & Commands</b>\n━━━━━━━━━━━━━━━━━━━━\n🚀 <code>/start</code> — Main Menu\n🔍 <code>/info &lt;num&gt;</code> — Lookup Number\n👨‍💻 <code>/build</code> — Developer Credit\nℹ️ <code>/about</code> — Bot Info\n\nTap any button below:", parse_mode="HTML", reply_markup=main_kb(cfg, update.effective_user.id == ADMIN_ID))

async def cancel_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("act", None)
    await update.message.reply_text("❌ Action cancelled.", reply_markup=main_kb(load_json(CONFIG_FILE, DEFAULT_CONFIG), update.effective_user.id == ADMIN_ID))

async def admin_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    if update.effective_user.id != ADMIN_ID:
        return await update.message.reply_text("⛔ Owner only.", reply_markup=back_kb(cfg))
    await update.message.reply_text(adm_text(cfg, len(load_json(USERS_FILE, []))), parse_mode="HTML", reply_markup=adm_kb(cfg))

async def cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q, uid = update.callback_query, update.callback_query.from_user.id
    d, cfg, users = q.data, load_json(CONFIG_FILE, DEFAULT_CONFIG), load_json(USERS_FILE, [])
    ckb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="a_can")]])

    if d.startswith("a_"):
        if uid != ADMIN_ID: return await q.answer("⛔ Owner only!", show_alert=True)
        if d in ("a_can", "a_ref"):
            ctx.user_data.pop("act", None)
            await q.answer("Updated")
            try: await q.message.edit_text(adm_text(cfg, len(users)), parse_mode="HTML", reply_markup=adm_kb(cfg))
            except Exception: pass
        elif d == "a_stats":
            await q.answer()
            await q.message.edit_text(f"📊 <b>Bot Stats</b>\n━━━━━━━━━━━━━━━━━━━━\n👥 Users: <b>{len(users)}</b>\n🔍 Lookups: <b>{cfg['total_lookups']}</b>", parse_mode="HTML", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Admin", callback_data="a_ref")]]))
        elif d == "a_maint":
            cfg["maintenance"] = not cfg["maintenance"]
            save_json(CONFIG_FILE, cfg)
            await q.answer(f"Maintenance {'ON' if cfg['maintenance'] else 'OFF'}")
            await q.message.edit_text(adm_text(cfg, len(users)), parse_mode="HTML", reply_markup=adm_kb(cfg))
        elif d == "a_api":
            ctx.user_data["act"] = "api"; await q.answer()
            await q.message.reply_text("🔌 Send new <b>API_URL</b> (or <code>clear</code> to remove):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_ch":
            ctx.user_data["act"] = "ch"; await q.answer()
            await q.message.reply_text("📢 Send new <b>Channel username</b> (e.g. <code>@DarkXgiveawayy</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_sup":
            ctx.user_data["act"] = "sup"; await q.answer()
            await q.message.reply_text("👨‍💻 Send new <b>Support username</b> (e.g. <code>@toji07777</code>):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_wel":
            ctx.user_data["act"] = "wel"; await q.answer()
            await q.message.reply_text("📝 Send new <b>Welcome text</b> (use <code>{name}</code> for first name):", parse_mode="HTML", reply_markup=ckb)
        elif d == "a_bc":
            ctx.user_data["act"] = "bc"; await q.answer()
            await q.message.reply_text(f"📣 Send broadcast message for <b>{len(users)}</b> users:", parse_mode="HTML", reply_markup=ckb)
        return

    if d == "check_join":
        if await is_joined(uid, ctx, cfg):
            await q.answer("✅ Verified!")
            await q.message.edit_text("✅ <b>Verified!</b>\n\n" + cfg["welcome_text"].replace("{name}", q.from_user.first_name), parse_mode="HTML", reply_markup=main_kb(cfg, uid == ADMIN_ID))
        else:
            await q.answer("❌ Please join the channel first!", show_alert=True)
        return

    await q.answer()
    hb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Menu", callback_data="m_home")]])
    if d == "m_home":
        await q.message.edit_text(cfg["welcome_text"].replace("{name}", q.from_user.first_name), parse_mode="HTML", reply_markup=main_kb(cfg, uid == ADMIN_ID))
    elif d == "m_lookup":
        await q.message.edit_text("🔍 <b>Number Lookup</b>\n━━━━━━━━━━━━━━━━━━━━\nSend a phone number directly or use <code>/info 9876543210</code>.", parse_mode="HTML", reply_markup=hb)
    elif d == "m_build":
        sup = cfg["support_user"].lstrip("@")
        await q.message.edit_text(f"⚡ <b>About Our Builder</b>\n━━━━━━━━━━━━━━━━━━━━\n🛠 Made by <b>{cfg['support_user']}</b>.", parse_mode="HTML", reply_markup=back_kb(cfg, [InlineKeyboardButton(f"👨‍💻 Contact {cfg['support_user']}", url=f"https://t.me/{sup}")]))
    elif d == "m_about":
        await q.message.edit_text(f"ℹ️ <b>About Bot</b>\n━━━━━━━━━━━━━━━━━━━━\n• ⚡ Fast lookup\n• 👨‍💻 Builder: <b>{cfg['support_user']}</b>\n• 📢 Channel: {cfg['force_channel']}", parse_mode="HTML", reply_markup=back_kb(cfg))
    elif d == "m_help":
        await q.message.edit_text("📖 <b>Help & Commands</b>\n━━━━━━━━━━━━━━━━━━━━\n🚀 <code>/start</code> — Main Menu\n🔍 <code>/info &lt;num&gt;</code> — Lookup\n👨‍💻 <code>/build</code> — Developer\nℹ️ <code>/about</code> — Bot Info", parse_mode="HTML", reply_markup=hb)

async def lookup(update: Update, ctx: ContextTypes.DEFAULT_TYPE, num: str):
    u, cfg = update.effective_user, load_json(CONFIG_FILE, DEFAULT_CONFIG)
    track_user(u.id)
    if cfg["maintenance"] and u.id != ADMIN_ID:
        return await update.message.reply_text("🛠 <b>Under maintenance.</b>", parse_mode="HTML", reply_markup=back_kb(cfg))
    if not await is_joined(u.id, ctx, cfg):
        return await update.message.reply_text(f"🔒 Join {cfg['force_channel']} first.", reply_markup=fj_kb(cfg))
    clean = num.strip().replace(" ", "").replace("-", "")
    if not clean.lstrip("+").isdigit() or len(clean.lstrip("+")) < 7:
        return await update.message.reply_text("⚠️ Invalid number. Example: <code>/info 9876543210</code>", parse_mode="HTML", reply_markup=back_kb(cfg))
    api = cfg["api_url"].strip()
    if not api:
        return await update.message.reply_text(f"📲 <b>Number:</b> <code>{clean}</code>\n⚠️ API not set. Admin can set it via <code>/admin</code>.", parse_mode="HTML", reply_markup=back_kb(cfg))
    msg = await update.message.reply_text("⏳ <i>Checking number...</i>", parse_mode="HTML")
    try:
        r = requests.get(f"{api}{clean}" if api.endswith(("=", "/")) else f"{api}?number={clean}", timeout=15).json()
        cfg["total_lookups"] += 1; save_json(CONFIG_FILE, cfg)
        lines = [f"• <b>{k}:</b> <code>{v}</code>" for k, v in r.items()] if isinstance(r, dict) else [str(r)]
        await msg.edit_text(f"✅ <b>Info for</b> <code>{clean}</code>\n━━━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines)[:3700], parse_mode="HTML", reply_markup=back_kb(cfg))
    except Exception as e:
        await msg.edit_text(f"❌ Error: <code>{e}</code>", parse_mode="HTML", reply_markup=back_kb(cfg))

async def info_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("🔍 Usage: <code>/info 9876543210</code>", parse_mode="HTML", reply_markup=back_kb(load_json(CONFIG_FILE, DEFAULT_CONFIG)))
    await lookup(update, ctx, ctx.args[0])

async def txt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u, t = update.effective_user, update.message.text.strip()
    track_user(u.id)
    act = ctx.user_data.get("act")
    if u.id == ADMIN_ID and act:
        ctx.user_data.pop("act", None)
        cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
        ab = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Admin", callback_data="a_ref")]])
        if act == "api":
            cfg["api_url"] = "" if t.lower() == "clear" else t
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>API URL saved:</b> <code>{cfg['api_url'] or 'Cleared'}</code>", parse_mode="HTML", reply_markup=ab)
        elif act == "ch":
            cfg["force_channel"] = t if t.startswith("@") else f"@{t}"
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>Channel saved:</b> {cfg['force_channel']}", parse_mode="HTML", reply_markup=ab)
        elif act == "sup":
            cfg["support_user"] = t if t.startswith("@") else f"@{t}"
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text(f"✅ <b>Support saved:</b> {cfg['support_user']}", parse_mode="HTML", reply_markup=ab)
        elif act == "wel":
            cfg["welcome_text"] = t
            save_json(CONFIG_FILE, cfg)
            await update.message.reply_text("✅ <b>Welcome message updated!</b>", parse_mode="HTML", reply_markup=ab)
        elif act == "bc":
            users = load_json(USERS_FILE, [])
            m = await update.message.reply_text(f"📣 Broadcasting to {len(users)} users...")
            ok = fail = 0
            for x in users:
                try: await ctx.bot.send_message(x, t, parse_mode="HTML"); ok += 1; await asyncio.sleep(0.05)
                except Exception: fail += 1
            await m.edit_text(f"📊 <b>BROADCAST DONE</b>\n✅ Sent: {ok} | ❌ Failed: {fail}", parse_mode="HTML", reply_markup=ab)
        return
    if t.lstrip("+").replace(" ", "").replace("-", "").isdigit():
        await lookup(update, ctx, t)

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()
    for cmd, fn in [("start", start_cmd), ("info", info_cmd), ("build", build_cmd), ("about", about_cmd), ("help", help_cmd), ("admin", admin_cmd), ("cancel", cancel_cmd)]:
        app.add_handler(CommandHandler(cmd, fn))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, txt))
    print("Number to Info bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
