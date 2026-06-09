import os, json, logging, httpx
from datetime import datetime
from fastapi import FastAPI, HTTPException, Form
from fastapi.responses import StreamingResponse, HTMLResponse
from telegram import Bot

BOT_TOKEN    = os.environ.get("BOT_TOKEN", "")
BASE_URL     = os.environ.get("BASE_URL", "").rstrip("/")
STORAGE_FILE = "files_db.json"
PASSWORD     = "1619"

app = FastAPI()
logger = logging.getLogger(__name__)

def load_db():
    try:
        with open(STORAGE_FILE) as f: return json.load(f)
    except: return {}

def save_db(db):
    with open(STORAGE_FILE, "w") as f: json.dump(db, f, ensure_ascii=False, indent=2)

async def get_file_url(file_id):
    async with Bot(token=BOT_TOKEN) as bot:
        f = await bot.get_file(file_id)
        return f.file_path

def size_str(b):
    mb = b / 1024 / 1024
    return f"{mb/1024:.1f} GB" if mb >= 1024 else f"{mb:.1f} MB"

def is_expired(info):
    exp = info.get("expires_at")
    return exp and datetime.now() > datetime.fromisoformat(exp)

EXPIRED_HTML = """<!DOCTYPE html><html lang="fa" dir="rtl">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>منقضی شده</title>
<style>*{margin:0;padding:0;box-sizing:border-box}
body{background:#0d0d14;color:#fff;font-family:Tahoma,sans-serif;
min-height:100vh;display:flex;align-items:center;justify-content:center}
.box{text-align:center;padding:40px}.icon{font-size:72px;margin-bottom:20px}
h2{font-size:22px;color:#ff5252;margin-bottom:10px}
p{color:#666;font-size:14px}</style></head>
<body><div class="box">
<div class="icon">⏰</div>
<h2>این لینک منقضی شده!</h2>
<p>لینک‌ها بعد از ۷ روز حذف می‌شن</p>
</div></body></html>"""

def password_page(info, error=False):
    fname = info.get("file_name", "فایل")
    sz = size_str(info.get("file_size", 0))
    exp = datetime.fromisoformat(info["expires_at"])
    rem = (exp - datetime.now()).days
    exp_txt = f"{rem} روز دیگه منقضی می‌شه" if rem > 0 else "امروز منقضی می‌شه"
    err_html = '<div class="err">❌ رمز اشتباهه!</div>' if error else ""
    return f"""<!DOCTYPE html><html lang="fa" dir="rtl">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ورود - {fname}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0d0d14;color:#fff;font-family:Tahoma,sans-serif;
  min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}}
.box{{background:#16161f;border:1px solid #2a2a3a;border-radius:20px;
  padding:40px 32px;width:100%;max-width:420px;text-align:center}}
.icon{{font-size:52px;margin-bottom:16px}}
h2{{font-size:18px;color:#e0e0e0;margin-bottom:6px;word-break:break-all}}
.meta{{color:#555;font-size:13px;margin-bottom:28px}}
.meta span{{margin:0 6px}}
input{{width:100%;padding:15px;background:#0d0d14;border:1px solid #333;
  border-radius:12px;color:#fff;font-size:20px;text-align:center;
  letter-spacing:6px;margin-bottom:14px;outline:none;transition:.2s}}
input:focus{{border-color:#2979ff}}
button{{width:100%;padding:15px;background:linear-gradient(135deg,#2979ff,#00b0ff);
  color:#fff;border:none;border-radius:12px;font-size:16px;
  font-weight:bold;cursor:pointer;transition:.2s}}
button:hover{{opacity:.85}}
.err{{color:#ff5252;font-size:13px;margin-top:12px;margin-bottom:-8px}}
.note{{color:#444;font-size:12px;margin-top:20px}}
</style></head>
<body><div class="box">
  <div class="icon">🔐</div>
  <h2>{fname}</h2>
  <div class="meta"><span>💾 {sz}</span><span>⏰ {exp_txt}</span></div>
  <form method="POST">
    <input type="password" name="password" placeholder="رمز را وارد کن" autofocus inputmode="numeric">
    {err_html}
    <br><button type="submit">ورود ←</button>
  </form>
  <div class="note">این فایل با رمز محافظت شده</div>
</div></body></html>"""

def stream_page(uid, info):
    ftype = info.get("file_type", "document")
    fname = info.get("file_name", "file")
    sz    = size_str(info.get("file_size", 0))
    dls   = info.get("download_count", 0)
    dl    = f"{BASE_URL}/file/{uid}"
    exp   = datetime.fromisoformat(info["expires_at"])
    rem   = (exp - datetime.now()).days
    exp_txt = f"⏰ {rem} روز دیگه منقضی می‌شه" if rem > 0 else "⏰ امروز منقضی می‌شه"

    if ftype in ("video", "animation", "video_note"):
        media = f'<video controls autoplay playsinline style="width:100%;max-height:65vh;border-radius:10px"><source src="{dl}" type="video/mp4">مرورگرت پشتیبانی نمی‌کنه</video>'
    elif ftype in ("audio", "voice"):
        media = f'<div style="padding:40px 0"><div style="font-size:64px;margin-bottom:16px">🎵</div><audio controls style="width:100%"><source src="{dl}"></audio></div>'
    elif ftype == "photo":
        media = f'<img src="{dl}" alt="{fname}" style="max-width:100%;max-height:65vh;border-radius:10px;object-fit:contain">'
    else:
        media = f'<div style="padding:50px 0;text-align:center"><div style="font-size:64px">📄</div><p style="color:#555;margin-top:12px">پیش‌نمایش ندارد</p></div>'

    return f"""<!DOCTYPE html><html lang="fa" dir="rtl">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{fname}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0d0d14;color:#fff;font-family:Tahoma,sans-serif;
  min-height:100vh;display:flex;flex-direction:column;
  align-items:center;justify-content:center;padding:20px}}
.wrap{{width:100%;max-width:860px}}
h1{{font-size:clamp(14px,3vw,20px);color:#ddd;word-break:break-all;
  text-align:center;margin-bottom:12px}}
.badges{{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-bottom:20px}}
.badge{{background:#1e1e2a;border:1px solid #2a2a3a;border-radius:20px;
  padding:4px 14px;font-size:12px;color:#888}}
.media{{background:#16161f;border:1px solid #2a2a3a;border-radius:16px;
  padding:20px;margin-bottom:16px;text-align:center}}
.dl{{display:block;width:100%;padding:15px;
  background:linear-gradient(135deg,#2979ff,#00b0ff);
  color:#fff;text-decoration:none;border-radius:12px;
  font-size:16px;font-weight:bold;text-align:center;margin-bottom:10px}}
.dl:hover{{opacity:.85}}
.copy{{width:100%;padding:12px;background:#1e1e2a;color:#888;
  border:1px solid #2a2a3a;border-radius:12px;font-size:13px;
  cursor:pointer;transition:.2s}}
.copy:hover{{background:#2a2a3a;color:#fff}}
.exp{{color:#888;font-size:12px;text-align:center;margin-top:12px}}
</style></head>
<body><div class="wrap">
  <h1>📁 {fname}</h1>
  <div class="badges">
    <span class="badge">💾 {sz}</span>
    <span class="badge">⬇️ {dls} بار دانلود</span>
  </div>
  <div class="media">{media}</div>
  <a href="{dl}" class="dl" download="{fname}">⬇️ دانلود ({sz})</a>
  <button class="copy" onclick="navigator.clipboard.writeText('{dl}').then(()=>{{this.textContent='✅ کپی شد!';setTimeout(()=>this.textContent='📋 کپی لینک دانلود',2000)}})">📋 کپی لینک دانلود</button>
  <div class="exp">{exp_txt}</div>
</div></body></html>"""

@app.get("/")
async def root(): return {"status": "ok"}

@app.get("/health")
async def health(): return {"status": "healthy"}

@app.get("/stream/{uid}")
async def stream_get(uid: str):
    db = load_db()
    if uid not in db: raise HTTPException(404, "فایل پیدا نشد")
    if is_expired(db[uid]): return HTMLResponse(EXPIRED_HTML)
    return HTMLResponse(password_page(db[uid]))

@app.post("/stream/{uid}")
async def stream_post(uid: str, password: str = Form(...)):
    db = load_db()
    if uid not in db: raise HTTPException(404, "فایل پیدا نشد")
    if is_expired(db[uid]): return HTMLResponse(EXPIRED_HTML)
    if password != PASSWORD:
        return HTMLResponse(password_page(db[uid], error=True))
    return HTMLResponse(stream_page(uid, db[uid]))

@app.get("/file/{uid}")
async def download(uid: str):
    db = load_db()
    if uid not in db: raise HTTPException(404, "فایل پیدا نشد")
    if is_expired(db[uid]): raise HTTPException(410, "لینک منقضی شده")
    info = db[uid]
    try:
        file_url = await get_file_url(info["file_id"])
        info["download_count"] = info.get("download_count", 0) + 1
        db[uid] = info; save_db(db)

        ct_map = {"video":"video/mp4","audio":"audio/mpeg","photo":"image/jpeg",
                  "animation":"video/mp4","voice":"audio/ogg","video_note":"video/mp4",
                  "document":"application/octet-stream"}

        async def streamer():
            async with httpx.AsyncClient(timeout=600, follow_redirects=True) as client:
                async with client.stream("GET", file_url) as r:
                    async for chunk in r.aiter_bytes(65536): yield chunk

        return StreamingResponse(streamer(),
            media_type=ct_map.get(info.get("file_type","document"), "application/octet-stream"),
            headers={"Content-Disposition": f'attachment; filename="{info.get("file_name","file")}"',
                     "Accept-Ranges": "bytes"})
    except Exception as e:
        logger.error(e); raise HTTPException(500, str(e))
