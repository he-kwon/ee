"""Sanity-check data.json before it gets committed.

If anything looks wrong this script exits with code 1, the GitHub Actions job stops
before the commit step, and the previous (good) data.json stays live.
"""
import json
import re
import sys


def fail(msg):
    print(f"VALIDATION FAILED: {msg}")
    sys.exit(1)


try:
    with open("data.json", encoding="utf-8") as f:
        raw = f.read()
    data = json.loads(raw)
except Exception as e:  # missing file or broken JSON
    fail(f"data.json is missing or not valid JSON ({e})")

if not isinstance(data, dict):
    fail("top level of data.json must be an object")

# Markdown-style links like [https://x](https://x) break URLs (this happened before)
if re.search(r"\[https?://[^\]]*\]\(", raw):
    fail("markdown-style link found in data.json")

events = data.get("macroEvents")
sectors = data.get("sectors")

if not isinstance(events, list):
    fail("macroEvents must be a list (it may be empty)")
if len(events) == 0:
    print("NOTE: macroEvents in data.json is empty (expected; the calendar lives in macro_events.json).")
if not isinstance(sectors, list) or len(sectors) < 1:
    fail("sectors must be a list with at least 1 item")

# The app accepts "YYYY-MM-DD" (preferred) or "NOV 24"
date_ok = re.compile(r"^(\d{4}-\d{2}-\d{2}|[A-Za-z]{3}\s+\d{1,2})$")

for i, e in enumerate(events):
    if not isinstance(e, dict):
        fail(f"macroEvents[{i}] is not an object")
    if not date_ok.match(str(e.get("date", "")).strip()):
        fail(f"macroEvents[{i}] has a bad date: {e.get('date')!r}")
    if not str(e.get("headline", "")).strip():
        fail(f"macroEvents[{i}] has an empty headline")

for i, s in enumerate(sectors):
    if not isinstance(s, dict):
        fail(f"sectors[{i}] is not an object")
    if not s.get("id") or not s.get("title"):
        fail(f"sectors[{i}] needs an id and a title")
    for j, n in enumerate(s.get("news", []) or []):
        if isinstance(n, dict):
            url = str(n.get("url", "") or "")
            if url and not re.match(r"^https?://", url):
                fail(f"sectors[{i}].news[{j}] has a bad url: {url!r}")

print(f"data.json OK ({len(events)} events, {len(sectors)} sectors)")

# --- macro_events.json (the hand-verified release calendar), if present ---
import os

if os.path.exists("macro_events.json"):
    try:
        with open("macro_events.json", encoding="utf-8") as f:
            macro = json.load(f)
    except Exception as e:
        fail(f"macro_events.json is not valid JSON ({e})")
    items = macro.get("macroEvents")
    if not isinstance(items, list) or len(items) < 1:
        fail("macro_events.json needs a non-empty macroEvents list")
    iso = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    for i, e in enumerate(items):
        if not isinstance(e, dict):
            fail(f"macro_events.json[{i}] is not an object")
        if not iso.match(str(e.get("date", ""))):
            fail(f"macro_events.json[{i}] date must be YYYY-MM-DD, got {e.get('date')!r}")
        for k in ("headline", "delta", "cause", "impact", "transmission"):
            if not str(e.get(k, "")).strip():
                fail(f"macro_events.json[{i}] is missing {k}")
    print(f"macro_events.json OK ({len(items)} events)")
