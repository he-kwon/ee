"""Daily sync for the ee app.

Pulls English headlines from Google News RSS for each sector, asks Gemini for a short
briefing grounded in those headlines, and writes data.json.

Design rules:
- Times are US Eastern (ET), matching the app.
- Never invent filler headlines or filler analysis. If something fails, keep the previous
  value for that sector. If nothing could be fetched at all, exit with an error so the
  workflow stops and yesterday's data.json stays live.
- macroEvents are NOT handled here. The release calendar lives in macro_events.json, which the app reads directly.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    NY_TZ = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover - fallback if tz database is missing
    NY_TZ = timezone(timedelta(hours=-5))

# 6 micro sectors and their Google News search queries
SECTOR_CONFIGS = [
    {"id": "ai-chips", "title": "AI & Chips", "query": "AI semiconductors NVIDIA HBM foundry"},
    {"id": "rates-bonds", "title": "Rates & Bonds", "query": "Federal Reserve Treasury yields bond market"},
    {"id": "power-grid", "title": "Power & Grid", "query": "data center power grid electricity transformer utility"},
    {"id": "biotech", "title": "Biotech", "query": "biotech pharma FDA clinical trial M&A"},
    {"id": "quantum", "title": "Quantum", "query": "quantum computing qubit cryptography"},
    {"id": "defense", "title": "Defense", "query": "defense aerospace military drone Pentagon contracts"},
]

# Headlines from these outlets are tried first; other outlets only fill the gaps.
PREFERRED_SOURCES = [
    "reuters.com",
    "bloomberg.com",
    "cnbc.com",
    "ft.com",
    "wsj.com",
    "marketwatch.com",
    "barrons.com",
]
NEWS_PER_SECTOR = 4
NEWS_WINDOW = "2d"  # how far back to look (Google News syntax: 12h, 2d, 7d ...)
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def build_rss_url(query, preferred_only):
    q = f"({query})"
    if preferred_only:
        sites = " OR ".join(f"site:{d}" for d in PREFERRED_SOURCES)
        q += f" ({sites})"
    q += f" when:{NEWS_WINDOW}"
    return "https://news.google.com/rss/search?q=" + urllib.parse.quote(q) + "&hl=en-US&gl=US&ceid=US:en"


def fetch_rss(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ElementTree.fromstring(xml_data)
        for item in root.findall("./channel/item")[:limit]:
            raw_title = item.findtext("title") or ""
            link = item.findtext("link") or ""
            source_el = item.find("source")
            source = (source_el.text if source_el is not None else "") or "Google News"
            # Google News titles end with " - Source Name"
            title = raw_title.rsplit(" - ", 1)[0].strip()
            if title and link.startswith("http"):
                items.append({"title": title, "url": link, "source": source})
    except Exception as e:
        print(f"[WARN] RSS fetch failed: {e}")
    return items


def norm(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def fetch_news(query, limit=NEWS_PER_SECTOR):
    """Preferred outlets first, then any outlet to fill the gaps. No duplicates, no fake items."""
    results, seen = [], set()
    for preferred_only in (True, False):
        if len(results) >= limit:
            break
        for item in fetch_rss(build_rss_url(query, preferred_only), limit * 3):
            key = norm(item["title"])
            if key and key not in seen:
                seen.add(key)
                results.append(item)
            if len(results) >= limit:
                break
    return results[:limit]


def generate_ai_thesis(sector_title, headlines, api_key):
    """3-sentence briefing grounded only in the given headlines. Returns None on any failure."""
    if not api_key or not headlines:
        return None

    bullets = "\n".join(f"- {h['title']}" for h in headlines)
    prompt = (
        f"You are a macro-equity strategist. Write a briefing of exactly 3 sentences for the '{sector_title}' sector "
        f"using ONLY the headlines below.\n\n"
        f"Rules:\n"
        f"- Use only facts stated in the headlines. Do not add numbers, company results, dates or events that are not in them.\n"
        f"- If the headlines do not support a point, say it is unclear instead of guessing.\n"
        f"- Sentence 1: the main bottleneck or driver. Sentence 2: the capital-flow or positioning trend. "
        f"Sentence 3: sensitivity to interest rates or liquidity.\n"
        f"- Plain text only. No bullets, no markdown, no investment advice, no buy/sell language.\n\n"
        f"Headlines:\n{bullets}"
    )

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 400,
                "thinkingConfig": {"thinkingBudget": 0},  # keep the token budget for the answer itself
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"[*#`_]", "", text)
        text = " ".join(text.split())
        return text or None
    except Exception as e:
        print(f"[WARN] Gemini call failed for '{sector_title}' (model {GEMINI_MODEL}): {e}")
        return None


def load_existing():
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] Could not read existing data.json: {e}")
    return {}


def titles_of(news):
    out = set()
    for n in news or []:
        out.add(n.get("title") if isinstance(n, dict) else n)
    return out


def main():
    now_et = datetime.now(NY_TZ)
    updated_at = now_et.strftime("%b %d · %H:%M") + " ET"
    month_label = now_et.strftime("%b %Y").upper() + " · ET"

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[WARN] GEMINI_API_KEY is empty - previous briefings will be kept.")

    existing = load_existing()
    old_sectors = {s.get("id"): s for s in existing.get("sectors", []) if isinstance(s, dict)}

    fetched_any = False
    updated_sectors = []
    for cfg in SECTOR_CONFIGS:
        print(f"Syncing sector: {cfg['title']}...")
        old = old_sectors.get(cfg["id"], {})

        news = fetch_news(cfg["query"])
        if news:
            fetched_any = True
        else:
            print(f"[WARN] No headlines for {cfg['title']} - keeping previous headlines.")
            news = old.get("news", []) or []

        is_fresh = bool(news) and titles_of(news) != titles_of(old.get("news"))

        thesis = generate_ai_thesis(cfg["title"], news, api_key) if is_fresh or not old.get("thesis") else None
        if not thesis:
            thesis = old.get("thesis") or "Briefing unavailable. It will refresh with the next update."

        updated_sectors.append(
            {
                "id": cfg["id"],
                "title": cfg["title"],
                "active": True,
                "isFresh": is_fresh,
                "news": news,
                "thesis": thesis,
            }
        )

    if not fetched_any:
        # Do not stamp stale data with a new "Updated" time. Fail so the workflow keeps yesterday's file.
        sys.exit("[ERROR] Could not fetch any headlines. Keeping the previous data.json.")

    output = {
        "monthLabel": month_label,
        "updatedAt": updated_at,
        "macroEvents": [],  # calendar is in macro_events.json
        "sectors": updated_sectors,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[OK] data.json updated at {updated_at}")


if __name__ == "__main__":
    main()
