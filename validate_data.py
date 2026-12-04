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
    fail("macroEvents must be a list (it may be empty - the app then uses its built-in events)")
if len(events) == 0:
    print("NOTE: macroEvents is empty, the app will show its built-in sample events.")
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
