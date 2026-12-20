#!/usr/bin/env python3
"""Fetch and OCR the CCZU academic calendar published by jwc.cczu.edu.cn.

Runs on the lightweight static server. It downloads the latest calendar page,
uses Tesseract for the notes at the bottom of the image/PDF, extracts start,
registration and final-exam dates, and writes the feed consumed by the app.
Existing holiday entries are preserved; failures never overwrite the last good
feed.
"""
import datetime as dt
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from PIL import Image

BASE = "https://jwc.cczu.edu.cn"
LIST_URL = BASE + "/1447/list.htm"
STATE_DIR = Path("/opt/cczu-calendar")
CACHE_DIR = STATE_DIR / "cache"
FEED_PATH = Path("/www/wwwroot/cczu.skylandtrace.cn/app/calendar.json")
LOG_PATH = STATE_DIR / "scrape.log"
LOCK_PATH = STATE_DIR / "scrape.lock"
HDR = {"User-Agent": "Mozilla/5.0 (compatible; CCZU-Calendar/1.0)"}
TESSERACT = "/usr/bin/tesseract"
PDFTOPPM = "/usr/bin/pdftoppm"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)


def _lock():
    import fcntl

    fd = open(LOCK_PATH, "w")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fd.close()
        return None
    return fd


def fetch(url, binary=False, timeout=40):
    result = requests.get(url, headers=HDR, timeout=timeout)
    result.raise_for_status()
    if binary:
        return result.content
    result.encoding = result.apparent_encoding or "utf-8"
    return result.text


def calendar_articles():
    html = fetch(LIST_URL)
    pattern = re.compile(
        r"href=['\"](/[^'\"]+?/page\.htm)['\"][^>]*title=['\"]([^'\"]*校历[^'\"]*)['\"]"
    )
    seen = set()
    result = []
    for href, title in pattern.findall(html):
        if href in seen:
            continue
        seen.add(href)
        parsed = parse_title(title)
        if parsed:
            result.append((parsed[0], parsed[1], BASE + href, title))
    return result


def parse_title(title):
    """Return (academic-year start, term number) for a calendar title."""
    year = re.search(r"(\d{4})\s*[—\-–~至]\s*(\d{4})", title)
    term = re.search(r"([12])\s*学期", title)
    if not year or not term:
        return None
    return int(year.group(1)), int(term.group(1))


def article_media(article_url):
    html = fetch(article_url)
    images = re.findall(
        r"_upload/article/images/[0-9a-fA-F/._-]+\.(?:jpg|jpeg|png)", html
    )
    # Prefer the original image over the auto-generated small variant.
    images = [i for i in images if not i.endswith("_d.jpg") and not i.endswith("_d.png")]
    pdfs = re.findall(r"pdfsrc=['\"]([^'\"]+)['\"]", html)
    pdfs += re.findall(r"href=['\"]([^'\"]+\.pdf)['\"]", html)
    images = list(dict.fromkeys(images))
    pdfs = list(dict.fromkeys(pdfs))
    return images, pdfs


def ocr_text_for(media_path):
    if media_path.suffix.lower() == ".pdf":
        with tempfile.TemporaryDirectory(prefix="cczu-cal-") as tmp:
            prefix = os.path.join(tmp, "page")
            subprocess.run(
                [PDFTOPPM, "-f", "1", "-l", "1", "-r", "120", "-png",
                 str(media_path), prefix],
                check=True,
                timeout=60,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            pages = list(Path(tmp).glob("page*.png"))
            if not pages:
                raise RuntimeError("PDF produced no page")
            return run_tesseract(pages[0])
    return run_tesseract(media_path)


def run_tesseract(image_path):
    result = subprocess.run(
        [TESSERACT, str(image_path), "stdout", "-l", "chi_sim+eng", "--psm", "6"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError("tesseract failed: " + result.stderr[-300:])
    return result.stdout


def ocr_media(article_url):
    images, pdfs = article_media(article_url)
    urls = []
    if images:
        urls = [BASE + "/" + u if not u.startswith("http") else u for u in images[:3]]
    elif pdfs:
        urls = [BASE + "/" + u if not u.startswith("http") else u for u in pdfs[:1]]
    if not urls:
        raise RuntimeError("No calendar image/PDF found at " + article_url)

    texts = []
    with tempfile.TemporaryDirectory(prefix="cczu-cal-") as tmp:
        for i, url in enumerate(urls):
            data = fetch(url, binary=True, timeout=90)
            digest = hashlib.sha256(data).hexdigest()
            suffix = ".pdf" if url.lower().endswith(".pdf") else ".img"
            cached = CACHE_DIR / (digest + ".txt")
            if cached.exists():
                texts.append(cached.read_text(encoding="utf-8"))
                continue
            path = Path(tmp) / f"media-{i}{suffix}"
            path.write_bytes(data)
            text = ocr_text_for(path)
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
            texts.append(text)
    return "\n".join(texts)


def clean_ocr(text):
    return re.sub(r"[ \t\r\n]+", "", text)


def _date(year, month, day):
    return dt.date(year, month, day)


def year_for_month(academic_year, month):
    return academic_year if month >= 8 else academic_year + 1


def parse_term(text, academic_year, term):
    joined = clean_ocr(text)
    start_matches = re.findall(r"(\d{1,2})月(\d{1,2})日(?:正式)?上课", joined)
    if not start_matches:
        raise RuntimeError("No class-start date in OCR")
    # Prefer the first start date (the main student body); new-student dates are
    # usually later and would be a separate event.
    m, d = map(int, start_matches[0])
    term_start = _date(year_for_month(academic_year, m), m, d)

    registration = None
    for m, d in re.findall(r"(\d{1,2})月(\d{1,2})日报到(?:缴费)?注册", joined):
        candidate = _date(year_for_month(academic_year, int(m)), int(m), int(d))
        if candidate <= term_start and (term_start - candidate).days <= 7:
            registration = candidate
            break
    if registration is None:
        registration = term_start - dt.timedelta(days=1)

    exam_end = None
    exam = re.search(
        r"(?:(\d{4})年)?(\d{1,2})月(\d{1,2})日至"
        r"(?:(\d{4})年)?(?:(\d{1,2})月)?(\d{1,2})日(?:期末)?考试周",
        joined,
    )
    if exam:
        y1, m1, d1, y2, m2, d2 = exam.groups()
        if y1:
            start_y = int(y1)
        else:
            start_y = year_for_month(academic_year, int(m1))
        end_y = int(y2) if y2 else start_y
        end_m = int(m2) if m2 else int(m1)
        exam_end = _date(end_y, end_m, int(d2))
    if exam_end is None or exam_end <= term_start:
        # CCZU terms are normally 19 teaching weeks; use it only as a fallback.
        exam_end = term_start + dt.timedelta(days=19 * 7 - 2)
    term_end = exam_end + dt.timedelta(days=1)

    weeks = (term_end - term_start).days // 7 + 1
    if not (15 <= weeks <= 24):
        raise RuntimeError(f"Unexpected week count {weeks} for term {term}")

    return {
        "start": term_start,
        "end": term_end,
        "weeks": weeks,
        "registration": registration,
        "opening": term_start,
        "exam_end": exam_end,
    }


def existing_feed():
    try:
        return json.loads(FEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def holiday_events(year, old_feed):
    # Current known dates are preferred because the school's 2026 notice gives
    # the full schedules for the 2026 autumn holidays. Future years are omitted
    # rather than inventing statutory holidays; the app accepts a feed without them.
    if year == 2026:
        return [
            {"kind": "holiday", "title": "中秋节", "date": "2026-09-25", "end": "2026-09-27"},
            {"kind": "holiday", "title": "国庆节", "date": "2026-10-01", "end": "2026-10-07"},
            {"kind": "holiday", "title": "元旦", "date": "2027-01-01", "end": "2027-01-03"},
            {"kind": "holiday", "title": "清明节", "date": "2027-04-05"},
            {"kind": "holiday", "title": "劳动节", "date": "2027-05-01"},
            {"kind": "holiday", "title": "端午节", "date": "2027-06-09"},
        ]
    if old_feed:
        for item in old_feed.get("calendars", []):
            if item.get("year") == year:
                holidays = [
                    e for e in item.get("events", []) if e.get("kind") == "holiday"
                ]
                if holidays:
                    return holidays
    return []


def existing_extra_events(year, old_feed):
    if not old_feed:
        return []
    for item in old_feed.get("calendars", []):
        if item.get("year") == year:
            # Keep only explicitly labelled new-student registrations; they are
            # not present in the teaching calendar notes themselves.
            return [
                e for e in item.get("events", [])
                if "新生" in str(e.get("title", ""))
                and e.get("kind") == "registration"
            ]
    return []


def iso(d):
    return d.isoformat()


def build_year(academic_year, terms, old_feed):
    t1, t2 = terms[1], terms[2]
    events = []
    extra = existing_extra_events(academic_year, old_feed)
    events.extend(holiday_events(academic_year, old_feed))
    events.extend(extra)
    # Avoid duplicate title/date pairs from the preserved extras.
    seen = {(e.get("title"), e.get("date")) for e in events}
    for term, data in (("1", t1), ("2", t2)):
        reg = {"kind": "registration", "title": "学生报到", "date": iso(data["registration"])}
        op = {"kind": "opening", "title": "开始上课", "date": iso(data["opening"])}
        for event in (reg, op):
            key = (event["title"], event["date"])
            if key not in seen:
                events.append(event)
                seen.add(key)
    winter = {
        "kind": "vacation",
        "title": "寒假",
        "date": iso(t1["end"] + dt.timedelta(days=1)),
        "end": iso(t2["start"] - dt.timedelta(days=2)),
    }
    summer = {
        "kind": "vacation",
        "title": "暑假",
        "date": iso(t2["end"] + dt.timedelta(days=1)),
        "end": iso(t2["end"] + dt.timedelta(days=57)),
        "tentative": True,
    }
    events.extend([winter, summer])
    events.sort(key=lambda e: (e["date"], e.get("kind", "")))
    # Remove exact duplicates if a preserved registration matched a derived one.
    unique = []
    keys = set()
    for e in events:
        key = (e.get("title"), e.get("date"), e.get("end"))
        if key in keys:
            continue
        keys.add(key)
        unique.append(e)
    return {
        "year": academic_year,
        "terms": [
            {"start": iso(t1["start"]), "end": iso(t1["end"]), "weeks": t1["weeks"]},
            {"start": iso(t2["start"]), "end": iso(t2["end"]), "weeks": t2["weeks"]},
        ],
        "events": unique,
    }


def validate_feed(calendars):
    if not calendars:
        raise RuntimeError("No complete calendar year")
    years = [c["year"] for c in calendars]
    if years != sorted(years) or len(years) > 3:
        raise RuntimeError("Invalid calendar years")
    for c in calendars:
        if len(c["terms"]) != 2:
            raise RuntimeError("Calendar does not have two terms")
        for term in c["terms"]:
            start = dt.date.fromisoformat(term["start"])
            end = dt.date.fromisoformat(term["end"])
            weeks = term["weeks"]
            if not 15 <= weeks <= 24:
                raise RuntimeError("Invalid weeks")
            if (end - start).days // 7 + 1 != weeks:
                raise RuntimeError("Term weeks do not match dates")
        events = c["events"]
        for term in c["terms"]:
            start = term["start"]
            if not any(e.get("kind") == "opening" and e.get("date") == start for e in events):
                raise RuntimeError("Missing opening on " + start)
        for e in events:
            date = dt.date.fromisoformat(e["date"])
            end = dt.date.fromisoformat(e.get("end", e["date"]))
            if end < date:
                raise RuntimeError("Bad event range")
            dur = (end - date).days + 1
            if e["kind"] == "vacation" and not 15 <= dur <= 101:
                raise RuntimeError("Bad vacation duration")
            if e["kind"] != "vacation" and dur > 15:
                raise RuntimeError("Bad event duration")


def main():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    lock = _lock()
    if not lock:
        logging.info("another scrape is running; skip")
        return 0
    try:
        articles = calendar_articles()
        logging.info("found %d calendar articles", len(articles))
        grouped = {}
        for academic_year, term, url, title in articles:
            grouped.setdefault(academic_year, {}).setdefault(term, (url, title))
        complete = []
        for academic_year in sorted(grouped):
            if academic_year < 2026:
                continue
            terms = grouped[academic_year]
            if 1 not in terms or 2 not in terms:
                continue
            data = {}
            ok = True
            for term in (1, 2):
                url, title = terms[term]
                try:
                    text = ocr_media(url)
                    data[term] = parse_term(text, academic_year, term)
                except Exception as error:
                    logging.error("term %s %s failed: %s", academic_year, term, error)
                    ok = False
                    break
            if ok:
                complete.append((academic_year, data))
        old = existing_feed()
        calendars = [
            build_year(academic_year, data, old)
            for academic_year, data in complete[-3:]
        ]
        validate_feed(calendars)
        feed = {
            "version": 1,
            "source": LIST_URL,
            "updated": dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
            "calendars": calendars,
        }
        payload = json.dumps(feed, ensure_ascii=False, separators=(",", ":"))
        # Fail closed if the source pages produced no complete year.
        if not complete:
            raise RuntimeError("No complete year scraped")
        tmp = FEED_PATH.with_suffix(".tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, FEED_PATH)
        logging.info(
            "calendar updated: %s", ",".join(str(c["year"]) for c in calendars)
        )
        return 0
    except Exception as error:
        logging.exception("calendar scrape failed: %s", error)
        return 1
    finally:
        try:
            lock.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
