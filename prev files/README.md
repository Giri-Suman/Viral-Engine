# 🧠 Virality Intelligence Engine
### *Fetch → Score → Rank → Know exactly what to create*

> Scans Reddit, GitHub, YouTube, Dev.to, Hacker News and X/Twitter for trending coding content — then scores every item with a **Creator Opportunity Score** so you know *exactly* what to make and *when* to post it for maximum views.

---

## ⚡ Quick Start

```bash
# 1. Install dependencies
pip install requests beautifulsoup4 colorama schedule

# 2. Set up API key (YouTube only — everything else is keyless)
cp .env.example .env
# Edit .env → paste your YouTube key (or skip for keyless mode)

# 3. Run
python virality_engine.py
```

---

## 🔑 API Keys

| Source | Key Required | Cost |
|---|---|---|
| YouTube | ✅ One key | **Free** — 10,000 units/day |
| Reddit | ❌ None | Free |
| GitHub Trending | ❌ None | Free |
| Dev.to | ❌ None | Free |
| Hacker News | ❌ None | Free |
| X / Twitter | ❌ None | Free |

### Get the YouTube key (3 minutes)

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create project → **Enable APIs** → search `YouTube Data API v3` → Enable
3. **Credentials** → Create API Key → copy it
4. Paste into `.env`:

```
YOUTUBE_API_KEY=AIzaSy...your_key_here
```

> No YouTube key? Run with `--no-youtube` — you still get 5 powerful sources.

---

## 🧮 How the Scoring Works

Every item gets a **Creator Opportunity Score (0–100)**. This is NOT just raw view counts — it measures *your* likelihood of getting views if you create this content right now.

### 6 Scoring Signals

| Signal | Weight | What it Measures |
|---|---|---|
| **Velocity** | 25% | Engagement per hour — rising right now or already peaked? |
| **Competition Gap** | 20% | High demand + low creator supply = your window to act |
| **Cross-Platform** | 15% | Same topic on Reddit + GitHub + HN = confirmed real trend |
| **Timing Window** | 15% | 24–72h old = sweet spot (proven but not yet saturated) |
| **Engagement Depth** | 15% | Comments count 3× more than likes — signals real learning intent |
| **Format Fit** | 10% | How naturally the topic converts to reel / post / blog |

### Verdict Labels

| Verdict | Score | Action |
|---|---|---|
| ✅ **MAKE IT NOW** | 78–100 | High opportunity — act within 3 days |
| ⚡ **MAKE TODAY** | 65–77 | Good opportunity — 7-day window |
| ⏳ **WATCH & STUDY** | 50–64 | Decent signal — study the format first |
| ❌ **SKIP** | 0–49 | Already peaked or too saturated |

---

## 🚀 Usage

```bash
# Full smart run — all sources, all formats
python virality_engine.py

# Top 10 highest-opportunity items only
python virality_engine.py --top 10

# Only items with score above 70
python virality_engine.py --min-score 70

# Filter by content format
python virality_engine.py --category reel
python virality_engine.py --category blog
python virality_engine.py --category post

# Compact display (no breakdown bars)
python virality_engine.py --brief

# Export HTML dashboard
python virality_engine.py --export dashboard.html

# Skip YouTube (no key needed)
python virality_engine.py --no-youtube

# Auto-run every 6 hours
python virality_engine.py --schedule 6

# Combine flags
python virality_engine.py --top 15 --min-score 65 --category reel --export reels.html
```

---

## 📊 Output Files

Every run auto-saves 3 files:

| File | Contents |
|---|---|
| `virality_TIMESTAMP.json` | Full scored data — all items, scores, metadata |
| `virality_TIMESTAMP.md` | Clean Markdown — paste into Notion or Obsidian |
| `virality_TIMESTAMP.html` | Dark-mode dashboard — open in browser |

---

## 📁 What Each Item Contains

```
title            — Content title
source           — youtube / reddit / github / devto / hackernews / twitter_x
best_format      — reel / blog / post  (auto-classified)
verdict          — ✅ MAKE IT NOW / ⚡ MAKE TODAY / ⏳ WATCH / ❌ SKIP
_score           — Creator Opportunity Score (0–100)
days_window      — Days left before topic saturates
tier             — 🔥 HOT NOW / 📈 RISING / 💡 EVERGREEN HIGH-VALUE
why_itll_work    — One-line reason why this should get views
content_angles   — 4 specific, actionable content ideas
_breakdown       — Score per signal (velocity, gap, cross_platform, timing…)
url              — Direct link to source
metrics          — views / stars / upvotes / reactions (by source)
```

---

## 🎯 Content Angles

For every item the engine generates 4 ready-to-use ideas:

**Reels:**
```
🎬 Recreate '{topic}' live — show typing code + animated result
🎬 Before/After split-screen: plain HTML vs the effect (30 seconds)
🎬 Speed-code in 60s with lofi music + syntax highlighting overlay
🎬 '3 CSS tricks from this project you never knew existed'
```

**Blog / Thread:**
```
📝 'How I built {topic} — and the 3 things that surprised me'
📝 5-tweet thread: break down the key concept step by step
📝 'The wrong way vs right way to implement {topic}'
📝 Carousel: '{topic} explained in 7 slides' with code + visuals
```

**Post / Carousel:**
```
🖼️  Code snippet card: the key 10-line trick (styled dark card)
🖼️  Carousel: one slide per concept, 5–8 slides
🖼️  'Did you know? {topic}' — single infographic with visual breakdown
🖼️  Comparison: new way vs old way — side-by-side code diff card
```

---

## ⏰ Scheduler Mode

```bash
python virality_engine.py --schedule 6    # every 6 hours
python virality_engine.py --schedule 12   # twice a day
python virality_engine.py --schedule 24   # daily morning digest
```

Each run saves a new timestamped report. Pipe results into Notion, a Discord webhook, or just check the HTML dashboard each morning.

---

## 🔧 All CLI Flags

| Flag | Default | Description |
|---|---|---|
| `--top N` | 30 | Show top N results |
| `--min-score N` | 0 | Minimum opportunity score |
| `--category` | all | `all` / `reel` / `blog` / `post` |
| `--brief` | off | Compact display, no score breakdown |
| `--export path` | auto | Export HTML dashboard |
| `--output path` | auto | Custom JSON output path |
| `--schedule N` | off | Auto-run every N hours |
| `--no-youtube` | off | Skip YouTube |
| `--no-reddit` | off | Skip Reddit |
| `--no-github` | off | Skip GitHub |
| `--no-devto` | off | Skip Dev.to |
| `--no-hn` | off | Skip Hacker News |
| `--no-twitter` | off | Skip X/Twitter |

---

## 🏗️ File Structure

```
project/
├── virality_engine.py        ← main script
├── .env                      ← your keys  (never commit this)
├── .env.example              ← template   (safe to commit)
├── README.md                 ← this file
└── output/
    ├── virality_20250319_0900.json
    ├── virality_20250319_0900.md
    └── virality_20250319_0900.html
```

---

## 💡 Pro Tips

**Best time to run:** Every morning at 9am — Reddit and HN overnight content is proven but still fresh (sweet spot 24–72h).

**Best format ROI:** Reels with score ≥ 78 = highest views per hour of work. A 60s reel on a trending CSS effect consistently outperforms long tutorials.

**GitHub trending is underrated:** A repo gaining 500+ stars/week already has a massive interested audience — they just need someone to *explain* it visually. That's your content.

**Cross-platform = guaranteed:** If the same topic appears on Reddit AND HN AND GitHub in the same week, that's a confirmed viral window with low creator saturation.

**Comments beat likes:** The engine weights comments 3× heavier because a comment means someone cared enough to engage. High comment-to-like ratio = deeply curious audience = your future subscribers.

---

## 📦 Dependencies

```bash
pip install requests beautifulsoup4 colorama schedule
```

| Package | Purpose |
|---|---|
| `requests` | HTTP client with auto-retry |
| `beautifulsoup4` | HTML parsing for GitHub & X scraping |
| `colorama` | Colored terminal output |
| `schedule` | Auto-run scheduler |

No ML models, no heavy dependencies, no Docker needed.
