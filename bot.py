import os, logging, hashlib, json
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from telegram.constants import ParseMode

BOT_TOKEN    = os.environ.get("BOT_TOKEN", "")
BASE_URL     = os.environ.get("BASE_URL", "").rstrip("/")
STORAGE_FILE = "files_db.json"
PASSWORD     = "1619"
EXPIRE_DAYS  = 7

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

def load_db():
    try:
        with open(STORAGE_FILE) as f: return json.load(f)
    except: return {}

def save_db(db):
    with open(STORAGE_FILE, "w") as f: json.dump(db, f, ensure_ascii=False, indent=2)

def gen_id(file_id):
    return hashlib.sha256(file_id.encode()).hexdigest()[:16]

def size_str(b):
    mb = b / 1024 / 1024
    return f"{mb/1024:.1f} GB" if mb >= 1024 else f"{mb:.1f} MB"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎬 *ربات لینک‌ساز فایل*\n\n"
        "فایل بفرست ← لینک بگیر!\n\n"
        "🔐 رمز همه لینک‌ها: `1619`\n"
        "⏰ لینک‌ها بعد از ۷ روز منقضی می‌شن\n\n"
        "دستورات:\n"
        "/files — لیست فایل‌های من\n"
        "/help — راهنما",
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message

    if msg.video:
        m, ftype = msg.video, "video"
    elif msg.document:
        m, ftype = msg.document, "document"
    elif msg.audio:
        m, ftype = msg.audio, "audio"
    elif msg.photo:
        m, ftype = msg.photo[-1], "photo"
    elif msg.animation:
        m, ftype = msg.animation, "animation"
    elif msg.voice:
        m, ftype = msg.voice, "voice"
    elif msg.video_note:
        m, ftype = msg.video_note, "video_note"
    else:
        await msg.reply_text("❌ فایل شناسایی نشد."); return

    ext_map = {"video":".mp4","audio":".mp3","photo":".jpg","voice":".ogg","video_note":".mp4","animation":".mp4"}
    fname = getattr(m, "file_name", None) or f"{ftype}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{ext_map.get(ftype,'')}"
    fsize = getattr(m, "file_size", 0) or 0

    wait = await msg.reply_text("⏳ در حال ذخیره‌سازی...")
    try:
        uid = gen_id(m.file_id)
        expires = (datetime.now() + timedelta(days=EXPIRE_DAYS)).isoformat()
        db = load_db()
        db[uid] = {
            "file_id": m.file_id,
            "file_unique_id": m.file_unique_id,
            "file_name": fname,
            "file_type": ftype,
            "file_size": fsize,
            "uploaded_by": msg.from_user.id,
            "uploaded_at": datetime.now().isoformat(),
            "expires_at": expires,
            "download_count": 0
        }
        save_db(db)

        link = f"{BASE_URL}/stream/{uid}"
        exp_date = datetime.fromisoformat(expires).strftime("%Y/%m/%d")

        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("▶️ پخش / دانلود", url=link)],
            [InlineKeyboardButton("🗑 حذف فایل", callback_data=f"del_{uid}")]
        ])
        await wait.edit_text(
            f"✅ *فایل آماده شد!*\n\n"
            f"📄 `{fname}`\n"
            f"💾 {size_str(fsize)}\n\n"
            f"🔗 *لینک:*\n`{link}`\n\n"
            f"🔐 *رمز:* `1619`\n\n"
            f"⏰ انقضا: {exp_date}",
            parse_mode=ParseMode.MARKDOWN, reply_markup=kb
        )
    except Exception as e:
        logger.error(e); await wait.edit_text(f"❌ خطا: {e}")

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data.startswith("del_"):
        uid = q.data[4:]; db = load_db()
        if uid not in db:
            await q.message.reply_text("❌ فایل پیدا نشد!"); return
        if db[uid].get("uploaded_by") != q.from_user.id:
            await q.message.reply_text("❌ این فایل مال تو نیست!"); return
        del db[uid]; save_db(db)
        await q.message.reply_text("✅ فایل و لینکش حذف شدن!")

async def list_files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    uid_me = update.message.from_user.id
    mine = {k: v for k, v in db.items() if v.get("uploaded_by") == uid_me}
    if not mine:
        await update.message.reply_text("📂 هنوز فایلی آپلود نکردی!"); return
    txt = f"📂 *{len(mine)} فایل:*\n\n"
    for uid, i in list(mine.items())[-15:]:
        exp = datetime.fromisoformat(i["expires_at"])
        rem = (exp - datetime.now()).days
        status = f"✅ {rem} روز مانده" if rem > 0 else "❌ منقضی"
        txt += (f"📄 `{i['file_name'][:35]}`\n"
                f"💾 {size_str(i.get('file_size',0))} | ⬇️ {i.get('download_count',0)}x | {status}\n"
                f"🔗 `{BASE_URL}/stream/{uid}`\n\n")
    await update.message.reply_text(txt, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *راهنما*\n\n"
        "۱. فایل رو به ربات بفرست\n"
        "۲. لینک می‌گیری\n"
        "۳. لینک رو share کن\n"
        "۴. گیرنده رمز `1619` رو وارد کنه\n\n"
        "⏰ لینک‌ها بعد از ۷ روز حذف می‌شن\n"
        "🗑 با دکمه حذف می‌تونی زودتر لینک رو ببری",
        parse_mode=ParseMode.MARKDOWN
    )

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("files", list_files))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(
        filters.VIDEO | filters.Document.ALL | filters.AUDIO |
        filters.PHOTO | filters.ANIMATION | filters.VOICE | filters.VIDEO_NOTE,
        handle_file
    ))
    logger.info("Bot running...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__": main()
