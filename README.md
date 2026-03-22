# 🧠 Coding Content Virality Intelligence System
### *Fetch → Score → AI Analyze → Get Views & Subscribers*

A two-script system that finds trending coding topics, scores them by your actual
chance of getting views, then uses AI to write you exact hooks, scripts, thumbnails,
captions and hashtags — ready to record.

---

## How It Works

```
STEP 1 — virality_engine.py
  Fetches from 6 sources:
    Reddit · GitHub · Dev.to · Hacker News · YouTube · X/Twitter
  Scores every item with math:
    velocity + competition gap + timing + engagement depth + cross-platform fit
  Outputs: top trending items ranked by Creator Opportunity Score

        ↓  feeds directly into  ↓

STEP 2 — ai_analyzer.py
  Takes top 20 items from the engine
  Sends them to Gemini AI (free) for deep analysis
  AI understands context, not just keywords:
    "CSS is dead" = controversy post, not a tutorial opportunity
  Returns per item:
    Hook · 15s/30s/60s scripts · Thumbnail text · Caption · Hashtags
    Why it will get YOU views · Subscriber growth potential · Verdict
  Saves: HTML dashboard + JSON + Markdown report
```

---

## File Structure

```
your_folder/
├── virality_engine.py     ← math fetcher + scorer
├── ai_analyzer.py         ← AI analysis layer
├── .env                   ← your API keys (rename from .env.example)
├── .env.example           ← key template
└── README.md              ← this file
```

Both scripts must be in the **same folder** — `ai_analyzer.py` imports
`virality_engine.py` directly.

---

## Quick Start (5 minutes)

### Step 1 — Install dependencies

```bash
pip install requests beautifulsoup4 colorama schedule google-generativeai
```

### Step 2 — Get your free Gemini API key

```
1. Go to  aistudio.google.com
2. Click  "Get API Key"
3. Sign in with your Google account
4. Click  "Create API key"  — done in 60 seconds, no credit card
```

### Step 3 — Set up your .env file

```bash
# Rename the template
cp .env.example .env

# Open .env and add your key:
GEMINI_API_KEY=AIza...your_key_here
```

### Step 4 — Run

```bash
# Full pipeline — fetches everything + AI analyzes top 20
python ai_analyzer.py

# Tell it your niche for better results
python ai_analyzer.py --niche "CSS animations and UI effects" --size small
```

That's it. You'll get a full HTML report + Markdown file saved automatically.

---

## API Keys — What You Need

### AI Provider (pick ONE — all free options available)

| Provider | Cost | Limit | Get Key At |
|---|---|---|---|
| **Gemini 2.5 Flash** | FREE forever | 250 req/day | aistudio.google.com |
| **Groq (Llama 3.3)** | FREE forever | 14,400 req/day | console.groq.com |
| **OpenRouter** | FREE models | varies | openrouter.ai |
| **Anthropic Claude** | ~$0.03/run | pay-per-use | console.anthropic.com |

**Recommended: Gemini** — free forever, no credit card, best quality for JSON output,
1 million token context window, just sign in with Google.

### Other Sources

| Source | Key Needed | Cost | Notes |
|---|---|---|---|
| YouTube | Optional | Free | 10,000 units/day — get at console.cloud.google.com |
| Reddit | None | Free | Public JSON API |
| GitHub | None | Free | Public HTML scrape |
| Dev.to | None | Free | Public REST API |
| Hacker News | None | Free | Algolia public API |
| X/Twitter | None | Free | trends24.in scrape |

---

## Running virality_engine.py Standalone

You can run the math engine alone — no AI key needed:

```bash
# Full run — all sources
python virality_engine.py

# Top 10 only
python virality_engine.py --top 10

# Filter by format
python virality_engine.py --category reel
python virality_engine.py --category blog
python virality_engine.py --category post

# Only high-opportunity items
python virality_engine.py --min-score 70

# Skip YouTube if no key
python virality_engine.py --no-youtube

# Export HTML dashboard
python virality_engine.py --export dashboard.html

# Auto-run every 6 hours
python virality_engine.py --schedule 6
```

Output per item includes:
- Creator Opportunity Score (0–100)
- Verdict: Make Now / Make Today / Watch / Skip
- Timing window in days
- Keyword tier: Hot Now / Rising / Evergreen
- Why it will work (math reasoning)
- Basic content angle ideas

---

## Running ai_analyzer.py (Full Pipeline)

```bash
# Basic — auto-detects your key, uses Gemini by default
python ai_analyzer.py

# Set your niche (highly recommended — better AI output)
python ai_analyzer.py --niche "CSS animations and UI effects"

# Set your channel size
python ai_analyzer.py --size small    # nano / small / medium / large

# Set your platform
python ai_analyzer.py --platform "Instagram Reels"

# Analyze top 15 trends instead of 20
python ai_analyzer.py --top 15

# Force a specific AI provider
python ai_analyzer.py --provider gemini
python ai_analyzer.py --provider groq
python ai_analyzer.py --provider openrouter
python ai_analyzer.py --provider anthropic

# Skip fetching — analyze from saved virality_engine results
python ai_analyzer.py --from-file virality_20250319_0900.json

# Hide reel scripts in terminal (still saved to files)
python ai_analyzer.py --brief

# Custom output paths
python ai_analyzer.py --output my_report.json --export my_dashboard.html

# Auto-run every 24 hours (saves new timestamped file each run)
python ai_analyzer.py --schedule 24

# Combine flags
python ai_analyzer.py --niche "CSS animations" --size small --top 15 --provider gemini
```

---

## What AI Gives You Per Item

For every trending topic, the AI writes you a complete content brief:

```
VERDICT        MAKE NOW / MAKE THIS WEEK / EVERGREEN / SKIP
AI SCORE       0-100 opportunity score for YOUR specific channel
SUB GROWTH     HIGH / MEDIUM / LOW — will this attract subscribers?
WINDOW         How many days before topic peaks

WHY MAKE IT    Specific reason this will get views for your niche
EMOTIONAL ANGLE What frustration/excitement this taps into
COMPETITION    Honest: is YouTube already flooded with this?

HOOK           First 3-5 words that stop the scroll
HOOK ALTS      2 alternative hooks

THUMBNAIL      Bold text overlay (max 4 words, ALL CAPS)
               Visual concept — what to show on screen

15s SCRIPT     Complete word-for-word 15 second reel script
30s SCRIPT     Complete word-for-word 30 second reel script
60s SCRIPT     Complete word-for-word 60 second reel script

STRUCTURE      4-step content breakdown: hook → demo → reveal → CTA
CODE TO SHOW   Exact CSS property or JS snippet to demonstrate
VISUAL CONCEPT What to show on screen during the video

CAPTION        Full ready-to-post Instagram/YouTube caption
HASHTAGS       Up to 15 relevant hashtags

REPURPOSE
  Thread hook  Opening tweet for a Twitter/X thread version
  Carousel     Title for a carousel post version
  Blog         SEO headline if writing an article
```

---

## Understanding the Math Scores (virality_engine.py)

The math engine scores every item on 6 signals:

| Signal | Weight | What It Measures |
|---|---|---|
| Velocity | 25% | Engagement per hour — rising right now or peaked? |
| Competition Gap | 20% | High demand + low creator supply = your opportunity |
| Cross-Platform | 15% | Same topic on Reddit + GitHub + HN = confirmed trend |
| Timing Window | 15% | 24–72h old = sweet spot (proven but not saturated yet) |
| Engagement Depth | 15% | Comments count 3x more than likes — signals real intent |
| Format Fit | 10% | How naturally it becomes a reel / post / blog |

### Verdict Labels

| Verdict | Score | What To Do |
|---|---|---|
| ✅ Make Now | 78–100 | Act within 3 days |
| ⚡ Make Today | 65–77 | 7-day window |
| ⏳ Watch | 50–64 | Study the format first |
| ❌ Skip | 0–49 | Peaked or too saturated |

---

## Understanding the AI Scores (ai_analyzer.py)

The AI re-scores everything with context intelligence:

- Reads the full title and description — not just keywords
- Checks if it matches YOUR specific niche and audience
- Evaluates if viewers will want to subscribe after watching
- Assesses whether YouTube/Instagram is already saturated
- Detects emotional triggers that drive comments and saves
- Considers effort vs reward for a creator at your channel size

The AI score overrides the math score where they differ. A topic can
score 90 in math (huge viral numbers) but 40 in AI (wrong audience for you,
or topic is controversial/clickbait with no tutorial opportunity).

---

## Output Files

Every run saves 3 files with timestamp `YYYYMMDD_HHMM`:

| File | Contents |
|---|---|
| `ai_strategy_TIMESTAMP.json` | Full data — all scores, all scripts, all metadata |
| `ai_strategy_TIMESTAMP.md` | Clean Markdown — paste into Notion or Obsidian |
| `ai_strategy_TIMESTAMP.html` | Dark-mode dashboard — open in browser |

For virality_engine.py standalone runs:

| File | Contents |
|---|---|
| `virality_TIMESTAMP.json` | Math scores + content ideas |
| `virality_TIMESTAMP.md` | Markdown report |
| `virality_TIMESTAMP.html` | HTML dashboard |

---

## Using Saved Results

If you already ran `virality_engine.py` and saved results, you can skip
re-fetching and just run AI analysis on the saved file:

```bash
python ai_analyzer.py --from-file virality_20250319_0900.json
```

Useful when you want to:
- Re-analyze with a different niche setting
- Try a different AI provider on the same data
- Save on API quota

---

## Auto-Scheduler

Run automatically every N hours — saves a new timestamped report each time:

```bash
python ai_analyzer.py --schedule 6     # every 6 hours
python ai_analyzer.py --schedule 12    # twice a day
python ai_analyzer.py --schedule 24    # daily morning digest
```

Good workflow: set a daily schedule, check the HTML report every morning,
pick the top "MAKE NOW" item and record it that day.

---

## All CLI Flags

### virality_engine.py

| Flag | Default | Description |
|---|---|---|
| `--top N` | 30 | Show top N results |
| `--min-score N` | 0 | Minimum math score filter |
| `--category` | all | all / reel / blog / post |
| `--brief` | off | Compact display |
| `--export path` | auto | HTML dashboard path |
| `--output path` | auto | JSON output path |
| `--schedule N` | off | Auto-run every N hours |
| `--no-youtube` | off | Skip YouTube |
| `--no-reddit` | off | Skip Reddit |
| `--no-github` | off | Skip GitHub |
| `--no-devto` | off | Skip Dev.to |
| `--no-hn` | off | Skip Hacker News |
| `--no-twitter` | off | Skip X/Twitter |

### ai_analyzer.py

| Flag | Default | Description |
|---|---|---|
| `--provider` | auto | gemini / groq / openrouter / anthropic |
| `--top N` | 20 | Number of items to AI-analyze |
| `--niche` | coding tutorials | Your content niche |
| `--size` | small | nano / small / medium / large |
| `--platform` | Instagram Reels | Your main platform |
| `--from-file path` | — | Load saved JSON instead of fetching |
| `--brief` | off | Hide scripts in terminal output |
| `--export path` | auto | HTML dashboard path |
| `--output path` | auto | JSON output path |
| `--schedule N` | off | Auto-run every N hours |
| `--no-youtube` | off | Skip YouTube source |
| `--no-reddit` | off | Skip Reddit source |
| `--no-github` | off | Skip GitHub source |
| `--no-devto` | off | Skip Dev.to source |
| `--no-hn` | off | Skip Hacker News source |
| `--no-twitter` | off | Skip X/Twitter source |

---

## Install Reference

```bash
# Required for both scripts
pip install requests beautifulsoup4 colorama schedule

# For Gemini (recommended free provider)
pip install google-generativeai

# For Groq
pip install groq

# For OpenRouter or Anthropic
pip install openai        # OpenRouter uses OpenAI SDK
pip install anthropic     # Anthropic

# Install everything at once
pip install requests beautifulsoup4 colorama schedule google-generativeai groq openai anthropic
```

---

## Pro Tips

**Set your niche every run** — the AI gives dramatically better hooks and scripts
when it knows you make CSS animation reels vs Python automation tutorials.

```bash
python ai_analyzer.py --niche "CSS animations and dark UI effects" --size small
```

**GitHub trending is the best signal** — a repo gaining 500+ stars this week
means thousands of developers are already interested. You just need to explain
it visually. That's your content.

**Cross-platform = guaranteed window** — when the same topic appears on Reddit,
HN, and GitHub in the same week, that's a confirmed trend with low creator
saturation. The math engine detects this automatically.

**Comments > likes** — the engine weights comments 3x more than likes because
a comment means someone was curious enough to type. That's your future subscriber.

**Use --from-file to re-analyze** — run the engine once, save the JSON, then
experiment with different niches or providers without re-fetching:

```bash
python virality_engine.py --output today.json
python ai_analyzer.py --from-file today.json --niche "CSS tricks"
python ai_analyzer.py --from-file today.json --niche "Python automation"
```

**Daily workflow:**
```
Morning  →  python ai_analyzer.py --schedule 24  (set once, runs forever)
           OR  python ai_analyzer.py  (run manually each morning)
           Open ai_strategy_TIMESTAMP.html in browser
           Pick top "MAKE NOW" item
           Copy the 30s script
           Record it
Evening  →  Post with the generated caption + hashtags
```
