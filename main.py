import os, threading, uvicorn
from bot import main as bot_main
from server import app

PORT = int(os.environ.get("PORT", 8000))

def run_server():
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")

if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    print(f"✅ Web server on port {PORT}")
    print("✅ Telegram bot starting...")
    bot_main()
