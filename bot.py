#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram video downloader bot - أرشيف الجنون
Send a public video link, get the file back at the best available quality.

Config: reads the bot token from env BOT_TOKEN, or from token.txt next to this file.
"""

import asyncio
import logging
import os
import re
import shutil
import tempfile
import time

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import yt_dlp
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

MAX_BYTES = 48 * 1024 * 1024  # stay safely under Telegram's 50 MB bot upload limit

MSG_START = (
    "هلا! أرسل رابط فيديو عام (يوتيوب، تك توك، انستگرام، إكس، فيسبوك...) "
    "وأرجعه لك كملف بأعلى دقة متوفرة 🎬"
)
MSG_NO_URL = "أرسل رابط الفيديو وأنزّله لك بأعلى دقة 🎬"
MSG_WORKING = "⏳ أنزّل الفيديو بأعلى دقة..."
MSG_UNSUPPORTED = (
    "ماگدرت أنزّل من هذا الرابط. تأكد أن الفيديو عام (مو خاص) "
    "ومن منصة مدعومة."
)
MSG_TOO_BIG = (
    "الفيديو أكبر من 50 ميگابايت، وهذا حد تلگرام للبوتات. "
    "جرب فيديو أقصر، أو رابط بجودة أقل."
)
MSG_FAILED = "صار خطأ بالتحميل. جرب مرة ثانية بعد شوي."

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
log = logging.getLogger("videobot")
# keep library HTTP logs (which contain the token in URLs) out of the logs
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_token() -> str:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if token:
        return token
    token_file = os.environ.get("BOT_TOKEN_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "token.txt"
    )
    with open(token_file, encoding="utf-8") as f:
        return f.read().strip()


def find_url(text: str):
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(").,،!؟?") if m else None


def download(url: str, workdir: str, max_bytes=None):
    """Download url at best quality into workdir. Returns (path, title) or raises."""
    out_tmpl = os.path.join(workdir, "%(title).80s.%(ext)s")
    if max_bytes:
        limit_mb = int(max_bytes / (1024 * 1024))
        fmt = (
            f"bv*[filesize<{limit_mb}M]+ba[filesize<{limit_mb}M]/"
            f"bv*+ba/b[filesize<{limit_mb}M]/b"
        )
    else:
        fmt = "bv*+ba/b"
    opts = {
        "format": fmt,
        "outtmpl": out_tmpl,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 3,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title") or "video"
    files = [
        os.path.join(workdir, f)
        for f in os.listdir(workdir)
        if os.path.isfile(os.path.join(workdir, f))
    ]
    if not files:
        raise RuntimeError("download produced no file")
    path = max(files, key=os.path.getsize)
    return path, title


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or update.message.caption or ""
    url = find_url(text)
    if not url:
        await update.message.reply_text(MSG_NO_URL)
        return

    status = await update.message.reply_text(MSG_WORKING)
    await update.message.chat.send_action(ChatAction.UPLOAD_DOCUMENT)

    workdir = tempfile.mkdtemp(prefix="dl_")
    try:
        loop = asyncio.get_running_loop()
        try:
            path, title = await loop.run_in_executor(None, download, url, workdir, None)
        except Exception as e:
            log.info("download failed for %s: %s", url, e)
            await status.edit_text(MSG_UNSUPPORTED)
            return

        if os.path.getsize(path) > MAX_BYTES:
            # retry with a size-constrained format
            shutil.rmtree(workdir)
            workdir = tempfile.mkdtemp(prefix="dl_")
            try:
                path, title = await loop.run_in_executor(
                    None, download, url, workdir, MAX_BYTES
                )
            except Exception as e:
                log.info("constrained download failed for %s: %s", url, e)
                await status.edit_text(MSG_TOO_BIG)
                return
            if os.path.getsize(path) > MAX_BYTES:
                await status.edit_text(MSG_TOO_BIG)
                return

        await status.edit_text("📤 أرسل الملف...")
        await update.message.chat.send_action(ChatAction.UPLOAD_DOCUMENT)
        with open(path, "rb") as fh:
            await update.message.reply_document(
                document=fh,
                filename=os.path.basename(path),
                caption=f"🎬 {title}",
                read_timeout=600,
                write_timeout=600,
                connect_timeout=60,
            )
        await status.delete()
    except Exception:
        log.exception("handler error")
        try:
            await status.edit_text(MSG_FAILED)
        except Exception:
            pass
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(MSG_START)


def start_health_server():
    """Tiny HTTP server so the bot can run as a free Render web service.
    Render (and keep-alive pings) hit PORT; the bot itself uses long polling."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        def log_message(self, *args):
            pass
    port = int(os.environ.get("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log.info("health server listening on :%s", port)


def main():
    app = (
        Application.builder()
        .token(get_token())
        .read_timeout(600)
        .write_timeout(600)
        .connect_timeout(60)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, handle_message))
    start_health_server()
    log.info("bot starting (long polling)")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
