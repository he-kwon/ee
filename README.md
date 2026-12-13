# ee — Macro × Micro Economics

A mobile-first daily briefing app that connects **macro events** (Fed, CPI, jobs, GDP) with **micro sectors** (AI chips, power, biotech, banks, energy and more) in one place.

I built it to fill the gaps in my own economics and market knowledge, and to practice reading the news the way analysts do: what happens in the economy, and which sectors it touches.

**Live app:** https://he-kwon.github.io/ee/  (open on a phone and use *Add to Home Screen*)

<!-- Add 2-3 phone screenshots here, e.g.
<p align="center">
  <img src="screenshots/calendar.png" width="260">
  <img src="screenshots/sectors.png" width="260">
  <img src="screenshots/detail.png" width="260">
</p>
-->

## What it does

- **Page 1 — Macro calendar.** A scrolling timeline of upcoming and past US macro releases (FOMC, CPI, payrolls, GDP, PCE, ISM, retail sales) and the ECB. The current day is anchored as **TODAY**, in US Eastern time.
- **Page 2 — Micro sectors.** Eight sectors: AI & Chips, Rates & Bonds, Power & Grid, Biotech, Quantum, Defense, Banks & Lending, Energy & Commodities. Each shows the day's top headlines and a short AI-written briefing.
- **Your own selection.** Choose which sectors to follow and in what order. Choices are saved on the device.
- **Installable.** Works as a PWA, so it opens full screen from the home screen.

## How it works

```
GitHub Actions (daily cron)
   ├─ update_briefing.py
   │    1. Google News RSS: several searches per sector (preferred outlets first)
   │    2. Clean titles, drop low-quality sources and clickbait, keep on-topic headlines
   │    3. Rank: coverage (how many outlets report the story) + Gemini importance score
   │       + recency + source quality, with duplicates removed across sectors
   │    4. Gemini writes a 3-sentence briefing grounded only in the chosen headlines
   ├─ validate_data.py   (blocks bad data from being published)
   └─ commits data.json
macro_events.json  (hand-verified from official release calendars)
index.html         (single-page app, reads both JSON files)
```

Design decisions worth noting:

- **Two independent rankings.** Importance is calculated in code (coverage, recency, source) and scored by an LLM. If the LLM fails, the code ranking still works.
- **Fails safe.** If news fetching or validation fails, yesterday's `data.json` stays live instead of publishing something broken.
- **Grounded summaries.** The briefing prompt only sees the selected headlines and is told not to add facts, numbers or advice.
- **Calendar is not AI-generated.** Release dates come from official schedules and are kept in a separate file, so they can be checked and corrected by hand.
- **Resilient API use.** Retries with backoff for rate limits, automatic model fallback, and reduced request options if a model rejects them.

## Tech

- Frontend: one HTML file, vanilla JavaScript, Tailwind (CDN), custom touch-scroll engine with inertia and a 3D lens effect
- PWA: web manifest and a service worker (network-first for data, cached app shell)
- Automation: GitHub Actions, Python 3 (standard library only), Google News RSS, Gemini API
- Hosting: GitHub Pages

## Run it yourself

1. Fork this repo and enable **GitHub Pages** (deploy from the main branch).
2. Create a Gemini API key and add it under **Settings → Secrets and variables → Actions** as `GEMINI_API_KEY`.
3. Run the **Daily Macro & Micro Briefing Sync** workflow once from the Actions tab.

To test the script locally: `GEMINI_API_KEY=your_key python update_briefing.py`, then open `index.html` through a local web server (for example `python -m http.server`).

## Limitations

- Headlines come from public news search results, and their quality depends on what that search returns that day.
- Briefings are AI-generated summaries of those headlines. **They are not investment advice.**
- Macro calendar dates can change; the file is updated by hand and currently covers through January 2027.

## Roadmap

- Show a "data may be outdated" notice if automatic updates stop
- More sectors and a watchlist
- Native iOS build

## Author

Built by [he-kwon](https://github.com/he-kwon), an economics student.
