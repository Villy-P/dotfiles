import json
import logging
import os
import queue
import threading
import uuid
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import caldav
import pytesseract
import requests
from fastapi import FastAPI, UploadFile
from icalendar import Calendar, Event
from PIL import Image

# --- config (not secret) ---
TZ = ZoneInfo("America/Chicago")
OLLAMA_URL = "https://pavilionlab.tailc8658b.ts.net:8463"
OLLAMA_MODEL = "qwen3:4b"
SAVE_DIR = Path("received")

NC_URL = "https://pavilionlab.tailc8658b.ts.net:8447/remote.php/dav"
NC_USER = "valeriuspetrini@gmail.com"
NC_CALENDAR = "Personal"

# --- secret ---
DISCORD_WEBHOOK_URL = os.environ.get("CAL_SNAP_DISCORD_WEBHOOK_URL")
NC_APP_PASSWORD = os.environ.get("CAL_SNAP_NEXTCLOUD_PASSWORD")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("cal-snap")
SAVE_DIR.mkdir(exist_ok=True)

app = FastAPI()
jobs: queue.Queue[bytes] = queue.Queue()


def notify(msg: str):
    log.info("notify: %s", msg)
    if not DISCORD_WEBHOOK_URL:
        log.warning("DISCORD_WEBHOOK_URL is not set, skipping discord")
        return
    try:
        r = requests.post(DISCORD_WEBHOOK_URL, json={"content": msg[:1900]}, timeout=10)
        r.raise_for_status()
    except requests.RequestException as e:
        log.warning("discord failed: %s", e)


def ocr(img_bytes: bytes) -> str:
    img = Image.open(BytesIO(img_bytes)).convert("RGB")
    if img.width < 1000:
        scale = 1000 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    text = pytesseract.image_to_string(img)
    return "\n".join(l.strip() for l in text.splitlines() if l.strip())


def extract_event(text: str) -> dict:
    now = datetime.now(TZ)
    prompt = f"""/no_think
Today is {now:%A, %Y-%m-%d}. Timezone: {TZ.key}.
Extract ONE calendar event from the text below (it is OCR output and may be noisy).
Resolve relative dates ("Friday", "tomorrow") against today. If the year is missing, use the next future occurrence.
"start" and "end" must each be a FULL datetime including the date, in the form YYYY-MM-DDTHH:MM:SS, for example
"2026-12-06T17:40:00". Never output a time on its own. If the text gives a time range like 2-5:40 PM, use the range's end for "end".
Respond with ONLY a JSON object with these keys:
"title" (short string), "start" (local ISO 8601 like 2026-12-12T19:00:00),
"end" (same format, or null if unknown), "location" (string, may be empty),
"description" (string, brief, may be empty), "all_day" (true only if no time is given).

Text:
{text}"""
    r = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"num_ctx": 4096, "num_predict": 300, "temperature": 0},
        },
        timeout=900,
    )
    r.raise_for_status()
    return json.loads(r.json()["response"])


def parse_dt(s: str) -> datetime:
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.replace(tzinfo=TZ)


def parse_end(s, start: datetime) -> datetime:
    end = None
    if s:
        try:
            end = parse_dt(s)
        except ValueError:
            log.warning("bad end time %r, defaulting to start + 1h", s)
    if end is None or end <= start:
        end = start + timedelta(hours=1)
    return end


def build_ics(d: dict) -> str:
    ev = Event()
    ev.add("summary", d["title"])
    start = parse_dt(d["start"])

    if d.get("all_day"):
        ev.add("dtstart", start.date())
        ev.add("dtend", start.date() + timedelta(days=1))
    else:
        end = parse_end(d.get("end"), start)
        ev.add("dtstart", start)
        ev.add("dtend", end)

    if d.get("location"):
        ev.add("location", d["location"])
    if d.get("description"):
        ev.add("description", d["description"])
    ev.add("uid", str(uuid.uuid4()))
    ev.add("dtstamp", datetime.now(TZ))

    cal = Calendar()
    cal.add("prodid", "-//cal-snap//EN")
    cal.add("version", "2.0")
    cal.add_component(ev)
    return cal.to_ical().decode()


def save_to_nextcloud(ics: str):
    client = caldav.DAVClient(url=NC_URL, username=NC_USER, password=NC_APP_PASSWORD)
    client.principal().calendar(name=NC_CALENDAR).save_event(ics)


def process(img_bytes: bytes):
    try:
        path = SAVE_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.png"
        path.write_bytes(img_bytes)

        text = ocr(img_bytes)
        log.info("OCR text:\n%s", text)
        if len(text) < 5:
            notify("cal-snap: OCR found no text")
            return

        d = extract_event(text)
        log.info("Model output: %s", d)
        ics = build_ics(d)
        ics_path = path.with_suffix(".ics")
        ics_path.write_text(ics)
        log.info("wrote %s", ics_path)

        save_to_nextcloud(ics)
        log.info("saved to nextcloud")

        start = parse_dt(d["start"])
        warn = (
            "\n⚠️ This is in the past, check it"
            if start < datetime.now(TZ) - timedelta(days=1)
            else ""
        )
        notify(f"Added: **{d['title']}**\n{start:%a %b %d, %I:%M %p}{warn}")
    except Exception as e:
        log.exception("processing failed")
        notify(f"cal-snap failed: {e}")


def worker():
    while True:
        process(jobs.get())
        jobs.task_done()


threading.Thread(target=worker, daemon=True).start()


@app.post("/event", status_code=202)
async def create_event(file: UploadFile):
    jobs.put(await file.read())
    return {"status": "queued", "pending": jobs.qsize()}
