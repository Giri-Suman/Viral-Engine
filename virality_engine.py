"""
╔══════════════════════════════════════════════════════════════════════════╗
║          CODING CONTENT VIRALITY INTELLIGENCE ENGINE  v3               ║
║   Fetches → Scores → Predicts → Ranks → Tells you EXACTLY what to make ║
╚══════════════════════════════════════════════════════════════════════════╝

HOW THE SMART SCORING WORKS:
  Every piece of content gets a "Creator Opportunity Score" (0–100).
  This is NOT just raw viral numbers. It measures:

  1. TREND VELOCITY    — Is it rising RIGHT NOW or already peaked?
  2. COMPETITION GAP   — High demand, low supply of content = your opportunity
  3. CROSS-PLATFORM    — Appearing on multiple platforms = confirmed trend
  4. TIMING WINDOW     — How many days left before it gets oversaturated?
  5. FORMAT FIT        — Can YOU make this as a video/reel/post/blog?
  6. ENGAGEMENT DEPTH  — Comments & saves > likes (saves = "I want to make this")
  7. KEYWORD MOMENTUM  — Google Trends-style velocity from title pattern matching

  Final output tells you:
    ✅ MAKE IT NOW   — high score, early stage, good fit
    ⚡ MAKE TODAY    — score dropping, act fast
    ⏳ WAIT & STUDY  — trending but saturated, watch first
    ❌ SKIP          — peaked, too much competition

SOURCES (all free, no paid API needed except YouTube):
  YouTube · Reddit · GitHub · Dev.to · Hacker News · X/Twitter

OUTPUT FORMATS:
  📹 REEL/SHORT    — 15–90s animation, UI demo, before/after
  📝 BLOG/THREAD   — explainer, tutorial, opinion, Twitter thread
  🖼️  POST/CAROUSEL — snippet card, infographic, comparison, tip

USAGE:
  python virality_engine.py                         # full run, smart mode
  python virality_engine.py --top 10                # show top 10 only
  python virality_engine.py --category reel         # filter by format
  python virality_engine.py --min-score 70          # only HIGH opportunity
  python virality_engine.py --schedule 6            # auto-run every N hours
  python virality_engine.py --brief                 # compact output
  python virality_engine.py --export dashboard.html # beautiful HTML report

SETUP:
  pip install requests beautifulsoup4 colorama schedule
  Optional: add YOUTUBE_API_KEY=... to .env for YouTube data
  Get free key → https://console.cloud.google.com → YouTube Data API v3
"""

# ═══════════════════════════════════════════════════════════
import os, re, sys, json, time, math, hashlib, argparse
import textwrap, datetime, threading
from pathlib import Path
from collections import defaultdict, Counter
from urllib.parse import quote_plus

# ── Graceful imports ─────────────────────────────────────
try:
    import requests
    from requests.adapters import HTTPAdapter, Retry
except ImportError:
    sys.exit("❌  pip install requests")

try:
    from bs4 import BeautifulSoup
    BS4 = True
except ImportError:
    BS4 = False

try:
    from colorama import Fore, Style, Back, init as _ci
    _ci(autoreset=True)
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False
    class _S:
        def __getattr__(self, _): return ""
    Fore = Style = Back = _S()

# ── Load .env ────────────────────────────────────────────
def _load_env():
    for p in [Path(".env"), Path(__file__).parent / ".env"]:
        if p.exists():
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                try:
                    text = p.read_text(encoding="utf-8-sig")  # BOM variant
                except UnicodeDecodeError:
                    text = p.read_text(encoding="cp1252", errors="ignore")
            for line in text.splitlines():
                line = line.strip()
                if line and "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))
_load_env()

YT_KEY = os.environ.get("YOUTUBE_API_KEY", "")


# ═════════════════════════════════════════════════════════════════════════════
#  CONSTANTS & KEYWORD TAXONOMY
# ═════════════════════════════════════════════════════════════════════════════

# Tiered keyword list — higher tier = hotter topic right now
TOPIC_TIERS = {
    "🔥 HOT NOW": [
        "CSS animation 2025", "glassmorphism UI", "neumorphism 2025",
        "JavaScript visual effects", "HTML CSS JS project",
        "coding reel", "ui design css", "frontend magic",
        "scroll animation css", "3d css card", "parallax css",
        "dark mode toggle", "loading animation css", "neon glow css",
        "morphing animation", "split text animation gsap",
        "framer motion tutorial", "tailwind ui component",
        "shadcn component", "react server components",
    ],
    "📈 RISING": [
        "Python automation script", "web scraping python 2025",
        "fastapi tutorial", "next.js 15", "bun javascript",
        "htmx tutorial", "astro framework", "sqlite web app",
        "claude api tutorial", "openai api project",
        "llm coding assistant", "cursor ide tips",
        "github copilot tricks", "ai coding tools 2025",
        "vibe coding", "websocket real time",
    ],
    "💡 EVERGREEN HIGH-VALUE": [
        "CSS flexbox tricks", "CSS grid layout",
        "javascript one liner", "python one liner",
        "regex tutorial", "git commands cheat sheet",
        "terminal productivity", "vim tips", "vs code tips",
        "clean code principles", "design patterns javascript",
        "REST API design", "docker tutorial beginner",
        "linux commands", "bash scripting",
    ],
}

ALL_KEYWORDS = [kw for kws in TOPIC_TIERS.values() for kw in kws]

CODING_SUBREDDITS = [
    ("webdev",          "hot"),
    ("javascript",      "hot"),
    ("css",             "top"),
    ("reactjs",         "hot"),
    ("Python",          "hot"),
    ("programming",     "top"),
    ("Frontend",        "top"),
    ("coolgithubprojects", "hot"),
    ("web_design",      "top"),
    ("learnprogramming","hot"),
    ("coding",          "hot"),
]

GITHUB_LANGS = ["", "python", "javascript", "typescript", "css", "html", "rust"]

# Format classification signals
FORMAT_SIGNALS = {
    "reel": {
        "strong": ["animation","ui demo","css effect","transform","keyframe","canvas",
                   "build this","from scratch","in 60","in 30","seconds","gsap",
                   "three.js","particle","neon","glow","morph","split","reveal"],
        "weak":   ["tutorial","visual","design","css","html","js","effect","interactive"],
    },
    "blog": {
        "strong": ["how i","deep dive","explained","guide to","understanding",
                   "why i switched","lessons learned","complete","best practices",
                   "opinion","thoughts on","mistakes i made","beginners guide",
                   "introduction to","vs ","compared","pros and cons"],
        "weak":   ["how to","what is","tips","learn","start"],
    },
    "post": {
        "strong": ["snippet","cheat sheet","one-liner","tip","trick","quick","did you know",
                   "comparison","difference between","top 5","top 10","infographic",
                   "template","boilerplate","resource","every developer","must know",
                   "you should know","stop doing","start doing","reminder"],
        "weak":   ["list","tools","useful","simple","easy","fast"],
    },
}

# Saturation signals — if these appear alongside a topic, it's oversaturated
SATURATION_SIGNALS = [
    "everyone is talking about", "is dead", "killed by ai",
    "overrated", "you should stop", "unpopular opinion about",
]


# ═════════════════════════════════════════════════════════════════════════════
#  HTTP SESSION  (retry + rate-limit aware)
# ═════════════════════════════════════════════════════════════════════════════

def _make_session():
    s = requests.Session()
    r = Retry(total=3, backoff_factor=1.2, status_forcelist=[429,500,502,503,504])
    s.mount("https://", HTTPAdapter(max_retries=r))
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/html, */*",
        "Accept-Language": "en-US,en;q=0.9",
    })
    return s

SESSION = _make_session()


# ═════════════════════════════════════════════════════════════════════════════
#  VIRALITY SCORING ENGINE
# ═════════════════════════════════════════════════════════════════════════════

class ViralityEngine:
    """
    Computes a Creator Opportunity Score for any content item.

    Score components (weights sum to 100):
      velocity_score    25  — how fast engagement is growing vs age
      gap_score         20  — demand signal vs estimated content supply
      cross_platform    15  — confirmed on multiple sources
      timing_score      15  — how early in the trend lifecycle
      engagement_depth  15  — saves/comments weighted > likes/views
      format_fit        10  — how naturally it converts to video/post/blog
    """

    def __init__(self):
        self._cross_platform_titles: Counter = Counter()

    def register_titles(self, all_items: list):
        """Call once with ALL items before scoring, to detect cross-platform trends."""
        for item in all_items:
            key = self._normalize(item.get("title", ""))
            self._cross_platform_titles[key] += 1

    def score(self, item: dict) -> dict:
        """Returns enriched item with full scoring breakdown."""
        title   = item.get("title", "")
        desc    = item.get("description", "")
        source  = item.get("source", "")
        text    = (title + " " + desc).lower()
        pub     = item.get("published", "")
        age_h   = self._age_hours(pub)

        # ── 1. Velocity (25pts) ─────────────────────────────────────────
        velocity = self._velocity(item, age_h)

        # ── 2. Competition gap (20pts) ─────────────────────────────────
        gap = self._competition_gap(title, text)

        # ── 3. Cross-platform confirmation (15pts) ─────────────────────
        cross = self._cross_platform(title, item)

        # ── 4. Timing window (15pts) ───────────────────────────────────
        timing = self._timing(item, age_h, text)

        # ── 5. Engagement depth (15pts) ────────────────────────────────
        depth = self._engagement_depth(item)

        # ── 6. Format fit (10pts) ──────────────────────────────────────
        fmt, fmt_scores = self._format_fit(title, desc)

        # ── Weighted total ─────────────────────────────────────────────
        total = (
            velocity * 0.25 +
            gap      * 0.20 +
            cross    * 0.15 +
            timing   * 0.15 +
            depth    * 0.15 +
            max(fmt_scores.values()) * 0.10
        )
        total = round(min(total, 100), 1)

        # ── Saturation penalty ─────────────────────────────────────────
        if any(s in text for s in SATURATION_SIGNALS):
            total = max(0, total - 15)

        # ── Tier bonus from our keyword taxonomy ──────────────────────
        tier_bonus = self._tier_bonus(text)
        total = min(100, total + tier_bonus)

        # ── Verdict & timing window ────────────────────────────────────
        verdict, window, urgency_color = self._verdict(total, age_h, timing)

        item["_score"]          = total
        item["_breakdown"]      = {
            "velocity":         round(velocity, 1),
            "competition_gap":  round(gap, 1),
            "cross_platform":   round(cross, 1),
            "timing_window":    round(timing, 1),
            "engagement_depth": round(depth, 1),
            "format_fit":       round(max(fmt_scores.values()), 1),
        }
        item["best_format"]     = fmt
        item["format_scores"]   = {k: round(v, 1) for k, v in fmt_scores.items()}
        item["verdict"]         = verdict
        item["days_window"]     = window
        item["urgency_color"]   = urgency_color
        item["tier"]            = self._get_tier(text)
        item["content_angles"]  = self._content_angles(title, fmt, item)
        item["why_itll_work"]   = self._why_itll_work(item, total, gap, cross, velocity)

        return item

    # ── Velocity ───────────────────────────────────────────────────────────
    def _velocity(self, item: dict, age_h: float) -> float:
        """Engagement per hour — normalized 0-100."""
        age_h = max(age_h, 1)
        src   = item.get("source", "")

        if src == "youtube":
            views  = item.get("views", 0)
            likes  = item.get("likes", 0)
            engage = views / age_h
            score  = math.log10(max(engage, 1)) * 12 + (likes / max(views, 1)) * 200
        elif src == "reddit":
            score_val = item.get("score", 0)
            comments  = item.get("comments", 0)
            engage    = (score_val + comments * 3) / age_h
            score     = math.log10(max(engage, 1)) * 18
        elif src == "github":
            gained = item.get("stars_gained_week", 0)
            score  = math.log10(max(gained, 1)) * 20
        elif src == "devto":
            reacts = item.get("reactions", 0)
            cmts   = item.get("comments", 0)
            score  = math.log10(max(reacts + cmts * 2, 1)) * 16
        elif src == "hackernews":
            pts  = item.get("points", 0)
            cmts = item.get("comments", 0)
            score = math.log10(max(pts + cmts * 2, 1)) * 16
        else:
            score = 40  # twitter trends — assume high velocity

        return min(score, 100)

    # ── Competition gap ────────────────────────────────────────────────────
    def _competition_gap(self, title: str, text: str) -> float:
        """
        Estimate demand vs supply of creator content.
        High demand keywords with FEW tutorial videos = big gap = opportunity.
        Proxied by keyword tier + recency + novelty of phrasing.
        """
        score = 50  # baseline

        # Hot-tier keyword = higher demand signal
        for kw in TOPIC_TIERS["🔥 HOT NOW"]:
            if any(w in text for w in kw.lower().split()):
                score += 20
                break

        for kw in TOPIC_TIERS["📈 RISING"]:
            if any(w in text for w in kw.lower().split()):
                score += 12
                break

        # Niche specificity = less competition (specific > generic)
        words = len(title.split())
        if words >= 8:
            score += 8   # specific title = niche
        elif words <= 4:
            score -= 5   # too generic

        # Has a version number / year = timely, less competition for that version
        if re.search(r'\b(2024|2025|2026|v\d+|next\s*\d+)\b', text):
            score += 10

        # New framework/tool  = low competition
        new_tools = ["bun","htmx","astro","drizzle","hono","elysia","vite",
                     "turbopack","shadcn","radix","zustand","jotai","tanstack"]
        if any(t in text for t in new_tools):
            score += 15

        # Saturation penalty
        oversaturated = ["chatgpt","blockchain","nft","metaverse","web3",
                         "jquery","bootstrap","wordpress","php basic"]
        if any(o in text for o in oversaturated):
            score -= 20

        return min(max(score, 0), 100)

    # ── Cross-platform ─────────────────────────────────────────────────────
    def _cross_platform(self, title: str, item: dict) -> float:
        """If same topic appears on multiple platforms = confirmed trend."""
        key = self._normalize(title)
        count = self._cross_platform_titles.get(key, 1)

        # Also check if the keywords appear across multiple tiers
        text = title.lower()
        tier_hits = sum(
            1 for kws in TOPIC_TIERS.values()
            for kw in kws
            if any(w in text for w in kw.lower().split()[:2])
        )

        score = min(count * 25, 75) + min(tier_hits * 8, 25)
        return min(score, 100)

    # ── Timing ─────────────────────────────────────────────────────────────
    def _timing(self, item: dict, age_h: float, text: str) -> float:
        """
        Sweet spot: 12h–72h old = early but proven.
        <12h = too early (unproven), >7 days = may be saturated.
        """
        if age_h <= 0:
            return 50  # unknown age

        if age_h < 6:
            score = 30    # too fresh, unproven
        elif age_h < 24:
            score = 85    # 🔥 sweet spot early
        elif age_h < 72:
            score = 95    # 🔥 sweet spot — proven + still early
        elif age_h < 168:
            score = 75    # still good — week window
        elif age_h < 336:
            score = 45    # 2 weeks old — getting late
        elif age_h < 720:
            score = 25    # month old — fading
        else:
            score = 10    # old

        # Evergreen content overrides timing
        if any(e in text for e in ["cheat sheet","every developer","complete guide","vs "]):
            score = max(score, 70)

        return score

    # ── Engagement depth ───────────────────────────────────────────────────
    def _engagement_depth(self, item: dict) -> float:
        """
        Comments and saves signal intent (people want to learn or make this).
        Likes alone are passive. Weight accordingly.
        """
        src = item.get("source", "")

        if src == "youtube":
            views    = max(item.get("views", 1), 1)
            likes    = item.get("likes", 0)
            comments = item.get("comments", 0)
            # Engagement rate — comments are 3× more valuable than likes
            rate = (likes + comments * 3) / views * 100
            score = min(rate * 15, 100)

        elif src == "reddit":
            score_v  = item.get("score", 0)
            comments = item.get("comments", 0)
            upvote   = item.get("upvote_pct", 85)
            # Comments/score ratio — high ratio = controversial or deep discussion
            ratio = comments / max(score_v, 1)
            score = min(upvote * 0.6 + ratio * 30 + math.log10(max(score_v, 1)) * 8, 100)

        elif src == "github":
            stars  = item.get("stars", 0)
            gained = item.get("stars_gained_week", 0)
            # Stars gained this week as % of total = momentum
            momentum = gained / max(stars, 1) * 100
            score = min(math.log10(max(stars, 1)) * 10 + momentum * 2, 100)

        elif src == "devto":
            reacts   = item.get("reactions", 0)
            comments = item.get("comments", 0)
            score = min(math.log10(max(reacts + comments * 3, 1)) * 22, 100)

        elif src == "hackernews":
            pts  = item.get("points", 0)
            cmts = item.get("comments", 0)
            # HN: comments = very deep engagement (technical discussion)
            score = min(math.log10(max(pts, 1)) * 12 + math.log10(max(cmts, 1)) * 18, 100)

        else:
            score = 60

        return score

    # ── Format fit ─────────────────────────────────────────────────────────
    def _format_fit(self, title: str, desc: str) -> tuple[str, dict]:
        """Score each format (reel, blog, post) and return best + all scores."""
        text = (title + " " + desc).lower()
        scores = {}
        for fmt, signals in FORMAT_SIGNALS.items():
            strong = sum(2 for s in signals["strong"] if s in text)
            weak   = sum(1 for s in signals["weak"]   if s in text)
            scores[fmt] = min((strong * 12 + weak * 5) + 30, 100)

        best = max(scores, key=scores.get)
        return best, scores

    # ── Verdict ────────────────────────────────────────────────────────────
    def _verdict(self, score: float, age_h: float, timing: float) -> tuple[str, int, str]:
        if score >= 78 and timing >= 70:
            return "✅ MAKE IT NOW",    3,  Fore.GREEN
        elif score >= 65 and timing >= 50:
            return "⚡ MAKE TODAY",     7,  Fore.YELLOW
        elif score >= 50:
            return "⏳ WATCH & STUDY", 14,  Fore.CYAN
        else:
            return "❌ SKIP",           0,  Fore.RED

    # ── Helpers ────────────────────────────────────────────────────────────
    def _normalize(self, title: str) -> str:
        return re.sub(r'[^\w]', '', title.lower())[:50]

    def _age_hours(self, pub: str) -> float:
        if not pub:
            return 72
        now = datetime.datetime.utcnow()
        for fmt in ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"]:
            try:
                dt = datetime.datetime.strptime(pub[:19], fmt[:len(pub[:19])])
                return max((now - dt).total_seconds() / 3600, 0)
            except Exception:
                pass
        return 72

    def _tier_bonus(self, text: str) -> float:
        for kw in TOPIC_TIERS["🔥 HOT NOW"]:
            if sum(1 for w in kw.lower().split() if w in text) >= 2:
                return 8
        for kw in TOPIC_TIERS["📈 RISING"]:
            if sum(1 for w in kw.lower().split() if w in text) >= 2:
                return 4
        return 0

    def _get_tier(self, text: str) -> str:
        for tier, kws in TOPIC_TIERS.items():
            if any(any(w in text for w in kw.lower().split()[:2]) for kw in kws):
                return tier
        return "💡 EVERGREEN"

    def _content_angles(self, title: str, fmt: str, item: dict) -> list[str]:
        """Generate specific, actionable content ideas for THIS item."""
        ideas = []
        t = title.strip()
        src = item.get("source", "")

        if fmt == "reel":
            ideas = [
                f"🎬 Reel: Recreate '{t}' live — show typing the code + animated result",
                f"🎬 Before/After split-screen: plain HTML vs '{t}' effect (30 seconds)",
                f"🎬 '3 CSS tricks from this {t} project you never knew existed'",
                f"🎬 Speed-code it in 60s with lofi music + syntax highlighting overlay",
            ]
        elif fmt == "blog":
            ideas = [
                f"📝 'How I built {t} — and the 3 things that surprised me'",
                f"📝 5-tweet thread: break down the key concept in '{t}' step by step",
                f"📝 Carousel: '{t} explained in 7 slides' with code + visuals",
                f"📝 'The wrong way vs right way to implement {t}'",
            ]
        else:  # post
            ideas = [
                f"🖼️  Code snippet card: the key 10-line trick from '{t}' (styled dark card)",
                f"🖼️  Carousel: '{t}' — one slide per concept, 5-8 slides",
                f"🖼️  'Did you know? {t}' — single infographic with visual breakdown",
                f"🖼️  Comparison: '{t}' vs the old way — side-by-side code diff card",
            ]

        # Add source-specific angle
        if src == "github":
            stars = item.get("stars_gained_week", 0)
            if stars > 500:
                ideas.insert(0, f"🔥 Trending: '{t}' gained {stars:,} GitHub stars this week — review it")
        elif src == "reddit":
            score = item.get("score", 0)
            if score > 2000:
                ideas.insert(0, f"🔥 Reddit-approved: '{t}' has {score:,} upvotes — this IS what devs want to see")

        return ideas[:4]

    def _why_itll_work(self, item: dict, total: float, gap: float, cross: float, vel: float) -> str:
        """One-line explanation of WHY this specific item should get views."""
        reasons = []
        if vel > 70:
            reasons.append("growing fast right now")
        if gap > 70:
            reasons.append("low competition for this topic")
        if cross > 60:
            reasons.append("trending on multiple platforms simultaneously")
        if item.get("source") == "github" and item.get("stars_gained_week", 0) > 300:
            reasons.append(f"viral GitHub repo (+{item['stars_gained_week']:,} stars/week)")
        if item.get("source") == "reddit" and item.get("score", 0) > 5000:
            reasons.append("devs are actively discussing this right now")
        if item.get("tier") == "🔥 HOT NOW":
            reasons.append("matches a HOT topic in our keyword taxonomy")

        if not reasons:
            reasons = ["solid engagement metrics across the board"]

        return "Works because: " + ", + ".join(reasons[:3])


# ═════════════════════════════════════════════════════════════════════════════
#  SOURCE FETCHERS
# ═════════════════════════════════════════════════════════════════════════════

def _parse_iso(s: str) -> int:
    m = re.search(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', s or "")
    if not m: return 0
    h, mi, sec = (int(x or 0) for x in m.groups())
    return h*3600 + mi*60 + sec

def _num(s: str) -> int:
    s = str(s).strip().replace(",","").lower()
    if s.endswith("k"): return int(float(s[:-1])*1000)
    if s.endswith("m"): return int(float(s[:-1])*1_000_000)
    try: return int(float(s))
    except: return 0


# ── YouTube ───────────────────────────────────────────────────────────────
def fetch_youtube(limit=20) -> list[dict]:
    if not YT_KEY:
        print(f"  {Fore.YELLOW}⚠  No YOUTUBE_API_KEY — add to .env for YouTube data{Style.RESET_ALL}")
        return []

    results, seen = [], set()
    base = "https://www.googleapis.com/youtube/v3"
    # Use hot keywords for YouTube
    kws = TOPIC_TIERS["🔥 HOT NOW"][:8] + TOPIC_TIERS["📈 RISING"][:4]

    for kw in kws:
        try:
            r = SESSION.get(f"{base}/search", params={
                "part": "snippet", "q": kw, "type": "video",
                "order": "viewCount",
                "publishedAfter": (datetime.datetime.utcnow() -
                    datetime.timedelta(days=45)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "maxResults": 8, "relevanceLanguage": "en", "key": YT_KEY,
            }, timeout=10)
            data = r.json()
            if "error" in data:
                print(f"  {Fore.RED}YouTube API: {data['error']['message']}{Style.RESET_ALL}")
                break

            ids = [x["id"]["videoId"] for x in data.get("items",[]) if "videoId" in x.get("id",{})]
            if not ids: continue

            sr = SESSION.get(f"{base}/videos", params={
                "part": "statistics,contentDetails,snippet", "id": ",".join(ids), "key": YT_KEY,
            }, timeout=10).json()

            for item in sr.get("items", []):
                vid = item["id"]
                if vid in seen: continue
                seen.add(vid)
                sn = item.get("snippet", {})
                st = item.get("statistics", {})
                results.append({
                    "source": "youtube", "keyword": kw,
                    "title": sn.get("title",""),
                    "description": sn.get("description","")[:180],
                    "url": f"https://youtube.com/watch?v={vid}",
                    "channel": sn.get("channelTitle",""),
                    "views": int(st.get("viewCount",0)),
                    "likes": int(st.get("likeCount",0)),
                    "comments": int(st.get("commentCount",0)),
                    "duration_sec": _parse_iso(item.get("contentDetails",{}).get("duration","")),
                    "published": sn.get("publishedAt","")[:19],
                    "thumbnail": sn.get("thumbnails",{}).get("high",{}).get("url",""),
                })
        except Exception as e:
            print(f"  {Fore.RED}YouTube ({kw}): {e}{Style.RESET_ALL}")
        time.sleep(0.25)

    return results[:limit]


# ── Reddit ────────────────────────────────────────────────────────────────
def fetch_reddit(limit=30) -> list[dict]:
    results, seen = [], set()
    for sub, sort in CODING_SUBREDDITS:
        url = f"https://www.reddit.com/r/{sub}/{sort}.json"
        try:
            r = SESSION.get(url, params={"limit": 25, "t": "week"}, timeout=10)
            if r.status_code == 429:
                time.sleep(6)
                r = SESSION.get(url, params={"limit": 25, "t": "week"}, timeout=10)
            data = r.json()
            for post in data.get("data",{}).get("children",[]):
                p = post.get("data",{})
                pid = p.get("id")
                if pid in seen: continue
                seen.add(pid)

                title    = p.get("title","")
                score    = p.get("score",0)
                comments = p.get("num_comments",0)
                upvote   = round(p.get("upvote_ratio",0)*100)
                selftext = (p.get("selftext","") or "")[:180]
                is_video = p.get("is_video",False) or "v.redd.it" in (p.get("url",""))

                results.append({
                    "source":     "reddit",
                    "subreddit":  sub,
                    "title":      title,
                    "description":selftext,
                    "url":        f"https://reddit.com{p.get('permalink','')}",
                    "score":      score,
                    "comments":   comments,
                    "upvote_pct": upvote,
                    "is_video":   is_video,
                    "has_code":   bool(re.search(r'```|`\w', selftext+title)),
                    "published":  datetime.datetime.fromtimestamp(
                                      p.get("created_utc",0)).strftime("%Y-%m-%dT%H:%M:%S"),
                })
        except Exception as e:
            print(f"  {Fore.RED}Reddit r/{sub}: {e}{Style.RESET_ALL}")
        time.sleep(0.6)
    results.sort(key=lambda x: x.get("score",0)+x.get("comments",0)*3, reverse=True)
    return results[:limit]


# ── GitHub Trending ────────────────────────────────────────────────────────
def fetch_github(limit=20) -> list[dict]:
    if not BS4: return []
    results, seen = [], set()
    for lang in GITHUB_LANGS:
        url = f"https://github.com/trending/{lang}?since=weekly" if lang else "https://github.com/trending?since=weekly"
        try:
            r = SESSION.get(url, timeout=12)
            soup = BeautifulSoup(r.text, "html.parser")
            for repo in soup.select("article.Box-row")[:7]:
                h2 = repo.find("h2")
                if not h2: continue
                name = h2.get_text(strip=True).replace("\n","").replace(" ","")
                if name in seen: continue
                seen.add(name)

                desc_tag = repo.find("p")
                desc = desc_tag.get_text(strip=True) if desc_tag else ""
                stars_tag = repo.find("a", href=lambda h: h and "/stargazers" in h)
                stars = _num(stars_tag.get_text(strip=True)) if stars_tag else 0
                gained_tag = repo.find("span", class_=lambda c: c and "float-sm-right" in (c if isinstance(c,str) else " ".join(c)))
                gained = _num(re.sub(r'[^\d,km]','', (gained_tag.get_text(strip=True) if gained_tag else "0").lower()))
                lang_tag = repo.find("span", itemprop="programmingLanguage")
                repo_lang = lang_tag.get_text(strip=True) if lang_tag else lang

                results.append({
                    "source":            "github",
                    "title":             name,
                    "description":       desc,
                    "url":               f"https://github.com/{name}",
                    "stars":             stars,
                    "stars_gained_week": gained,
                    "language":          repo_lang,
                    "published":         (datetime.datetime.utcnow() -
                                         datetime.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S"),
                })
        except Exception as e:
            print(f"  {Fore.RED}GitHub ({lang}): {e}{Style.RESET_ALL}")
        time.sleep(0.9)
    results.sort(key=lambda x: x.get("stars_gained_week",0), reverse=True)
    return results[:limit]


# ── Dev.to ─────────────────────────────────────────────────────────────────
def fetch_devto(limit=20) -> list[dict]:
    results = []
    try:
        r = SESSION.get("https://dev.to/api/articles", params={"top":7,"per_page":limit}, timeout=10)
        for a in r.json():
            results.append({
                "source":       "devto",
                "title":        a.get("title",""),
                "description":  (a.get("description","") or "")[:180],
                "url":          a.get("url",""),
                "author":       a.get("user",{}).get("name",""),
                "reactions":    a.get("public_reactions_count",0),
                "comments":     a.get("comments_count",0),
                "reading_mins": a.get("reading_time_minutes",0),
                "tags":         a.get("tag_list",[]),
                "cover_image":  a.get("cover_image","") or "",
                "published":    (a.get("published_at","") or "")[:19],
            })
    except Exception as e:
        print(f"  {Fore.RED}Dev.to: {e}{Style.RESET_ALL}")
    return results[:limit]


# ── Hacker News ────────────────────────────────────────────────────────────
def fetch_hackernews(limit=20) -> list[dict]:
    results, seen_urls = [], set()
    queries = ["css animation","javascript trick","python tool","web development",
               "frontend trick","ui design","open source tool","react","typescript"]
    for q in queries[:6]:
        try:
            r = SESSION.get("https://hn.algolia.com/api/v1/search", params={
                "query": q, "tags": "story",
                "numericFilters": "points>40", "hitsPerPage": 8,
            }, timeout=10)
            for hit in r.json().get("hits",[]):
                url = hit.get("url","") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
                if url in seen_urls: continue
                seen_urls.add(url)
                created = hit.get("created_at","") or ""
                results.append({
                    "source":    "hackernews",
                    "title":     hit.get("title",""),
                    "url":       url,
                    "hn_url":    f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                    "points":    hit.get("points",0),
                    "comments":  hit.get("num_comments",0),
                    "author":    hit.get("author",""),
                    "published": created[:19],
                    "description": "",
                })
        except Exception as e:
            print(f"  {Fore.RED}HackerNews ({q}): {e}{Style.RESET_ALL}")
        time.sleep(0.3)
    results.sort(key=lambda x: x.get("points",0)+x.get("comments",0)*2, reverse=True)
    return results[:limit]


# ── X / Twitter (trends24.in) ─────────────────────────────────────────────
def fetch_xtrends(limit=15) -> list[dict]:
    if not BS4: return []
    coding_kw = {"css","js","javascript","python","html","code","dev","web","api","react",
                 "node","ai","ml","llm","typescript","github","git","programmer","developer",
                 "coding","tech","software","ui","ux","tailwind","gpt","cursor","copilot"}
    results = []
    try:
        r = SESSION.get("https://trends24.in/united-states/", timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        rank = 1
        for a in soup.select("ol.trend-card__list li a"):
            text = a.get_text(strip=True)
            tag  = text.lstrip("#").lower()
            if not any(kw in tag for kw in coding_kw): continue
            results.append({
                "source":      "twitter_x",
                "title":       text,
                "description": f"Trending on X — rank #{rank}",
                "url":         f"https://x.com/search?q={quote_plus(text)}&f=live",
                "rank":        rank,
                "points":      max(0, 200 - rank * 5),
                "published":   datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S"),
            })
            rank += 1
            if len(results) >= limit: break
    except Exception as e:
        print(f"  {Fore.RED}X/Twitter: {e}{Style.RESET_ALL}")
    return results


# ═════════════════════════════════════════════════════════════════════════════
#  PIPELINE — FETCH → SCORE → RANK → DEDUPE
# ═════════════════════════════════════════════════════════════════════════════

def run_pipeline(args) -> dict:
    print(f"\n{Fore.CYAN}{'═'*65}")
    print(f"  🧠  VIRALITY INTELLIGENCE ENGINE  —  {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'═'*65}{Style.RESET_ALL}\n")

    # ── PHASE 1: Fetch all sources in parallel ───────────────────────────
    all_items = []
    sources = []

    if not getattr(args, "no_youtube",   False): sources.append(("YouTube",     fetch_youtube,     20))
    if not getattr(args, "no_reddit",    False): sources.append(("Reddit",      fetch_reddit,      30))
    if not getattr(args, "no_github",    False): sources.append(("GitHub",      fetch_github,      20))
    if not getattr(args, "no_devto",     False): sources.append(("Dev.to",      fetch_devto,       20))
    if not getattr(args, "no_hn",        False): sources.append(("Hacker News", fetch_hackernews,  20))
    if not getattr(args, "no_twitter",   False): sources.append(("X/Twitter",   fetch_xtrends,     15))

    results_map = {}
    threads = []

    def _fetch(name, fn, lim):
        print(f"  ⬇  Fetching {name}…")
        try:
            items = fn(lim)
            results_map[name] = items
            print(f"  ✅  {name}: {len(items)} items")
        except Exception as e:
            print(f"  {Fore.RED}❌  {name}: {e}{Style.RESET_ALL}")
            results_map[name] = []

    # Sequential fetch (parallel can trigger rate limits)
    for name, fn, lim in sources:
        _fetch(name, fn, lim)

    for items in results_map.values():
        all_items.extend(items)

    print(f"\n  📦  Raw items: {len(all_items)}")

    # ── PHASE 2: Deduplicate ─────────────────────────────────────────────
    seen_keys = set()
    deduped   = []
    for item in all_items:
        key = re.sub(r'[^\w]','', item.get("title","").lower())[:55]
        if key and key not in seen_keys:
            seen_keys.add(key)
            deduped.append(item)

    print(f"  🔄  After dedup: {len(deduped)}")

    # ── PHASE 3: Score with virality engine ──────────────────────────────
    engine = ViralityEngine()
    engine.register_titles(deduped)

    print(f"  🧠  Scoring {len(deduped)} items…")
    scored = [engine.score(item) for item in deduped]

    # ── PHASE 4: Filter by min score & category ──────────────────────────
    min_score = getattr(args, "min_score", 0) or 0
    cat_filter = getattr(args, "category", "all") or "all"

    if min_score:
        scored = [i for i in scored if i.get("_score", 0) >= min_score]

    if cat_filter != "all":
        scored = [i for i in scored if i.get("best_format") == cat_filter]

    # ── PHASE 5: Sort by Creator Opportunity Score ────────────────────────
    scored.sort(key=lambda x: x.get("_score", 0), reverse=True)

    # Separate by verdict tier
    make_now   = [i for i in scored if "MAKE IT NOW" in i.get("verdict","")]
    make_today = [i for i in scored if "MAKE TODAY"  in i.get("verdict","")]
    watch      = [i for i in scored if "WATCH"       in i.get("verdict","")]
    skip       = [i for i in scored if "SKIP"        in i.get("verdict","")]

    result = {
        "meta": {
            "generated_at":  datetime.datetime.utcnow().isoformat()+"Z",
            "total_scored":  len(scored),
            "make_now":      len(make_now),
            "make_today":    len(make_today),
            "watch":         len(watch),
            "skip":          len(skip),
            "by_source":     dict(Counter(i.get("source") for i in scored)),
            "by_format":     dict(Counter(i.get("best_format") for i in scored)),
            "by_tier":       dict(Counter(i.get("tier") for i in scored)),
        },
        "make_now":   make_now,
        "make_today": make_today,
        "watch":      watch,
        "skip":       skip,
        "all":        scored,
    }

    return result


# ═════════════════════════════════════════════════════════════════════════════
#  DISPLAY — TERMINAL
# ═════════════════════════════════════════════════════════════════════════════

SOURCE_COLORS = {
    "youtube":    Fore.RED,
    "reddit":     Fore.YELLOW,
    "github":     Fore.WHITE,
    "devto":      Fore.MAGENTA,
    "hackernews": Fore.CYAN,
    "twitter_x":  Fore.BLUE,
}
FORMAT_ICONS = {"reel":"📹","blog":"📝","post":"🖼️ "}
SCORE_BAR_LEN = 20

def _score_bar(score: float) -> str:
    filled = int(score / 100 * SCORE_BAR_LEN)
    if score >= 78:   color = Fore.GREEN
    elif score >= 65: color = Fore.YELLOW
    elif score >= 50: color = Fore.CYAN
    else:             color = Fore.RED
    bar = "█" * filled + "░" * (SCORE_BAR_LEN - filled)
    return f"{color}{bar}{Style.RESET_ALL} {score:.0f}/100"


def display(result: dict, top: int = 30, brief: bool = False):
    meta = result["meta"]
    print(f"\n{Fore.CYAN}{'═'*65}{Style.RESET_ALL}")
    print(f"  📊  RESULTS SUMMARY")
    print(f"  Total scored: {meta['total_scored']}  |  "
          f"{Fore.GREEN}✅ Make Now: {meta['make_now']}{Style.RESET_ALL}  |  "
          f"{Fore.YELLOW}⚡ Today: {meta['make_today']}{Style.RESET_ALL}  |  "
          f"{Fore.CYAN}⏳ Watch: {meta['watch']}{Style.RESET_ALL}")
    print(f"  Formats → {meta['by_format']}   "
          f"Sources → {meta['by_source']}")
    print(f"{Fore.CYAN}{'═'*65}{Style.RESET_ALL}")

    tiers = [
        (f"{Fore.GREEN}{'█'*65}\n  ✅  MAKE IT NOW  —  Highest opportunity, act within 3 days\n{'█'*65}{Style.RESET_ALL}",
         result["make_now"]),
        (f"{Fore.YELLOW}{'─'*65}\n  ⚡  MAKE TODAY  —  Good opportunity, window is 7 days\n{'─'*65}{Style.RESET_ALL}",
         result["make_today"]),
        (f"{Fore.CYAN}{'─'*65}\n  ⏳  WATCH & STUDY  —  Decent but saturating, learn the format\n{'─'*65}{Style.RESET_ALL}",
         result["watch"]),
    ]

    shown = 0
    for header, items in tiers:
        if not items or shown >= top: break
        print(f"\n{header}\n")
        for item in items:
            if shown >= top: break
            _print_item(item, shown + 1, brief)
            shown += 1

    print(f"\n{Fore.CYAN}{'═'*65}{Style.RESET_ALL}\n")


def _print_item(item: dict, rank: int, brief: bool):
    score    = item.get("_score", 0)
    verdict  = item.get("verdict", "")
    fmt      = item.get("best_format", "post")
    src      = item.get("source", "")
    title    = item.get("title", "")[:65]
    tier     = item.get("tier", "")
    window   = item.get("days_window", 0)
    uc       = item.get("urgency_color", Fore.WHITE)
    bd       = item.get("_breakdown", {})

    src_col  = SOURCE_COLORS.get(src, Fore.WHITE)
    fmt_icon = FORMAT_ICONS.get(fmt, "📌")

    print(f"  {Style.BRIGHT}{rank:>2}. {title}{Style.RESET_ALL}")
    print(f"      {_score_bar(score)}  {fmt_icon} {fmt.upper()}  {uc}{verdict}{Style.RESET_ALL}")
    print(f"      {src_col}[{src.upper()}]{Style.RESET_ALL}  {tier}  "
          f"{'⏰ '+str(window)+'d window' if window else ''}")

    if not brief:
        # Score breakdown mini-bars
        bd_parts = []
        for label, val in bd.items():
            short = label.replace("_"," ").replace("competition gap","gap").replace("engagement depth","engage")[:7]
            col = Fore.GREEN if val >= 70 else Fore.YELLOW if val >= 45 else Fore.RED
            bd_parts.append(f"{col}{short}:{val:.0f}{Style.RESET_ALL}")
        print(f"      📊 {' | '.join(bd_parts)}")

        # Why it'll work
        print(f"      💡 {Fore.CYAN}{item.get('why_itll_work','')}{Style.RESET_ALL}")

        # Metrics
        metrics = []
        if item.get("views"):    metrics.append(f"👁 {item['views']:,}")
        if item.get("score"):    metrics.append(f"⬆ {item['score']:,}")
        if item.get("stars"):    metrics.append(f"⭐ {item['stars']:,}")
        if item.get("reactions"):metrics.append(f"❤ {item['reactions']:,}")
        if item.get("points"):   metrics.append(f"🔥 {item['points']:,}pts")
        if item.get("comments"): metrics.append(f"💬 {item['comments']:,}")
        if item.get("stars_gained_week") and item["stars_gained_week"] > 0:
            metrics.append(f"📈 +{item['stars_gained_week']:,}/wk")
        if metrics:
            print(f"      {' · '.join(metrics[:5])}")

        # URL
        print(f"      🔗 {item.get('url','')[:70]}")

        # Top content idea
        ideas = item.get("content_angles", [])
        if ideas:
            print(f"      {Style.BRIGHT}→ {ideas[0]}{Style.RESET_ALL}")
            if len(ideas) > 1:
                print(f"        {ideas[1]}")

    print()


# ═════════════════════════════════════════════════════════════════════════════
#  HTML DASHBOARD EXPORT
# ═════════════════════════════════════════════════════════════════════════════

def export_html(result: dict, path: str):
    meta  = result["meta"]
    items = result["all"][:60]
    now   = meta["generated_at"][:16].replace("T"," ")

    def score_color(s):
        if s >= 78: return "#22c55e"
        if s >= 65: return "#eab308"
        if s >= 50: return "#06b6d4"
        return "#ef4444"

    def verdict_bg(v):
        if "NOW"   in v: return "#052e16"
        if "TODAY" in v: return "#1c1917"
        if "WATCH" in v: return "#0c1a2e"
        return "#1a0a0a"

    cards = ""
    for item in items:
        score   = item.get("_score", 0)
        sc      = score_color(score)
        vbg     = verdict_bg(item.get("verdict",""))
        bd      = item.get("_breakdown", {})
        ideas   = item.get("content_angles", [])[:3]
        fmt     = item.get("best_format","post")
        src     = item.get("source","")
        tier    = item.get("tier","")
        ficon   = {"reel":"📹","blog":"📝","post":"🖼️"}.get(fmt,"📌")
        verdict = item.get("verdict","")
        win     = item.get("days_window",0)
        metrics = []
        if item.get("views"):   metrics.append(f"👁 {item['views']:,}")
        if item.get("score"):   metrics.append(f"⬆ {item['score']:,}")
        if item.get("stars"):   metrics.append(f"⭐ {item['stars']:,}")
        if item.get("reactions"):metrics.append(f"❤ {item['reactions']:,}")
        if item.get("points"):  metrics.append(f"🔥 {item['points']:,}")
        if item.get("comments"):metrics.append(f"💬 {item['comments']:,}")
        if item.get("stars_gained_week","") and item.get("stars_gained_week",0)>0:
            metrics.append(f"📈 +{item['stars_gained_week']:,}/wk")

        bd_html = "".join(
            f'<div class="bd-row"><span>{k.replace("_"," ")}</span>'
            f'<div class="bd-bar"><div style="width:{v}%;background:{score_color(v)}"></div></div>'
            f'<span>{v:.0f}</span></div>'
            for k, v in bd.items()
        )
        ideas_html = "".join(f'<div class="idea">{i}</div>' for i in ideas)
        metrics_html = "  ".join(f'<span class="metric">{m}</span>' for m in metrics[:5])

        cards += f"""
        <div class="card" style="border-color:{sc};background:{vbg};">
          <div class="card-header">
            <div class="score-circle" style="border-color:{sc};color:{sc};">{score:.0f}</div>
            <div class="card-meta">
              <div class="card-title">{item.get('title','')[:70]}</div>
              <div class="card-sub">
                <span class="badge src-{src}">{src.upper()}</span>
                <span class="badge fmt">{ficon} {fmt.upper()}</span>
                <span class="badge tier">{tier}</span>
                {f'<span class="badge window">⏰ {win}d window</span>' if win else ''}
              </div>
              <div class="verdict" style="color:{sc};">{verdict}</div>
            </div>
          </div>
          <div class="metrics">{metrics_html}</div>
          <div class="why">{item.get('why_itll_work','')}</div>
          <div class="breakdown">{bd_html}</div>
          <div class="ideas">{ideas_html}</div>
          <a class="card-link" href="{item.get('url','')}" target="_blank">🔗 View source →</a>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Virality Dashboard — {now}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#030712;color:#e2e8f0;font-family:'JetBrains Mono',monospace,system-ui;padding:24px}}
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&display=swap');
h1{{font-size:28px;font-weight:700;background:linear-gradient(90deg,#22c55e,#06b6d4,#f59e0b);
   -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:4px}}
.subtitle{{color:#64748b;font-size:13px;margin-bottom:24px}}
.stats{{display:flex;gap:16px;margin-bottom:32px;flex-wrap:wrap}}
.stat{{background:#0f172a;border:1px solid #1e293b;border-radius:12px;padding:16px 24px;min-width:140px}}
.stat-num{{font-size:32px;font-weight:700;margin-bottom:4px}}
.stat-label{{color:#64748b;font-size:12px;text-transform:uppercase;letter-spacing:1px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:20px}}
.card{{border:1px solid;border-radius:16px;padding:24px;transition:transform 0.2s}}
.card:hover{{transform:translateY(-2px)}}
.card-header{{display:flex;gap:16px;align-items:flex-start;margin-bottom:16px}}
.score-circle{{width:64px;height:64px;border-radius:50%;border:3px solid;display:flex;
              align-items:center;justify-content:center;font-size:22px;font-weight:700;flex-shrink:0}}
.card-meta{{flex:1;min-width:0}}
.card-title{{font-size:15px;font-weight:600;margin-bottom:8px;line-height:1.4;color:#f1f5f9}}
.card-sub{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}}
.badge{{padding:3px 10px;border-radius:20px;font-size:11px;font-weight:600}}
.src-youtube{{background:#7f1d1d;color:#fca5a5}}
.src-reddit{{background:#431407;color:#fdba74}}
.src-github{{background:#1e293b;color:#94a3b8}}
.src-devto{{background:#2e1065;color:#c4b5fd}}
.src-hackernews{{background:#0c1a2e;color:#7dd3fc}}
.src-twitter_x{{background:#0a0a1a;color:#93c5fd}}
.fmt{{background:#1e293b;color:#94a3b8}}
.tier{{background:#1e293b;color:#fbbf24}}
.window{{background:#1a0a0a;color:#f87171}}
.verdict{{font-size:13px;font-weight:700;margin-top:4px}}
.metrics{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px}}
.metric{{background:#0f172a;padding:4px 12px;border-radius:20px;font-size:12px;color:#94a3b8}}
.why{{font-size:12px;color:#6ee7b7;margin-bottom:12px;font-style:italic}}
.breakdown{{margin-bottom:12px}}
.bd-row{{display:flex;align-items:center;gap:8px;margin-bottom:4px;font-size:11px;color:#64748b}}
.bd-row span:first-child{{width:110px;flex-shrink:0;text-transform:uppercase;letter-spacing:0.5px}}
.bd-bar{{flex:1;height:6px;background:#1e293b;border-radius:3px;overflow:hidden}}
.bd-bar div{{height:100%;border-radius:3px;transition:width 0.3s}}
.bd-row span:last-child{{width:28px;text-align:right;flex-shrink:0}}
.ideas{{display:flex;flex-direction:column;gap:6px;margin-bottom:12px}}
.idea{{background:#0f172a;border-left:3px solid #22c55e;padding:8px 12px;border-radius:4px;
       font-size:12px;color:#d1fae5;line-height:1.5}}
.card-link{{display:inline-block;color:#38bdf8;font-size:12px;text-decoration:none}}
.card-link:hover{{text-decoration:underline}}
</style>
</head>
<body>
<h1>🧠 Virality Intelligence Dashboard</h1>
<div class="subtitle">Generated: {now} UTC  ·  {meta['total_scored']} items scored  ·  {meta['by_source']}</div>
<div class="stats">
  <div class="stat"><div class="stat-num" style="color:#22c55e">{meta['make_now']}</div><div class="stat-label">✅ Make Now</div></div>
  <div class="stat"><div class="stat-num" style="color:#eab308">{meta['make_today']}</div><div class="stat-label">⚡ Make Today</div></div>
  <div class="stat"><div class="stat-num" style="color:#06b6d4">{meta['watch']}</div><div class="stat-label">⏳ Watch</div></div>
  <div class="stat"><div class="stat-num" style="color:#f8fafc">{meta['total_scored']}</div><div class="stat-label">Total Scored</div></div>
</div>
<div class="grid">{cards}</div>
</body></html>"""

    Path(path).write_text(html, encoding="utf-8")
    print(f"🌐  HTML dashboard → {path}  ({Path(path).stat().st_size//1024} KB)")


# ═════════════════════════════════════════════════════════════════════════════
#  SAVE JSON + MARKDOWN
# ═════════════════════════════════════════════════════════════════════════════

def save_json(result: dict, path: str):
    out = {k: v for k, v in result.items()}
    Path(path).write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"💾  JSON → {path}")

def save_markdown(result: dict, path: str):
    meta  = result["meta"]
    lines = [f"# 🧠 Virality Intelligence Report\n*{meta['generated_at'][:16]}*\n"]
    lines += [f"- ✅ Make Now: {meta['make_now']}  |  ⚡ Make Today: {meta['make_today']}  |  "
              f"⏳ Watch: {meta['watch']}\n"]

    for tier_key, header in [("make_now","✅ MAKE IT NOW"),("make_today","⚡ MAKE TODAY"),("watch","⏳ WATCH & STUDY")]:
        items = result.get(tier_key, [])
        if not items: continue
        lines += [f"\n## {header}\n"]
        for i, item in enumerate(items[:15], 1):
            lines += [
                f"### {i}. {item.get('title','')}",
                f"**Score:** {item.get('_score',0):.0f}/100  |  "
                f"**Format:** {item.get('best_format','')}  |  "
                f"**Source:** {item.get('source','').upper()}  |  "
                f"**Verdict:** {item.get('verdict','')}",
                f"**Why it'll work:** {item.get('why_itll_work','')}",
                f"**URL:** {item.get('url','')}",
                f"**Content angles:**",
            ]
            for idea in item.get("content_angles",[])[:3]:
                lines.append(f"- {idea}")
            lines.append("")

    Path(path).write_text("\n".join(lines), encoding="utf-8")
    print(f"📄  Markdown → {path}")


# ═════════════════════════════════════════════════════════════════════════════
#  SCHEDULER
# ═════════════════════════════════════════════════════════════════════════════

def run_scheduled(args, interval_h: int):
    try:
        import schedule as sched
    except ImportError:
        sys.exit("❌  pip install schedule")

    def _job():
        result = run_pipeline(args)
        display(result, top=args.top, brief=args.brief)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        save_json(result,     f"virality_{ts}.json")
        save_markdown(result, f"virality_{ts}.md")
        export_html(result,   f"virality_{ts}.html")

    print(f"⏰  Scheduler: running every {interval_h}h. First run now…")
    _job()
    sched.every(interval_h).hours.do(_job)
    while True:
        sched.run_pending()
        time.sleep(60)


# ═════════════════════════════════════════════════════════════════════════════
#  CLI
# ═════════════════════════════════════════════════════════════════════════════

def main():
    p = argparse.ArgumentParser(
        description="Coding Content Virality Intelligence Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        Examples:
          python virality_engine.py
          python virality_engine.py --top 10 --min-score 70
          python virality_engine.py --category reel
          python virality_engine.py --brief
          python virality_engine.py --export dashboard.html
          python virality_engine.py --schedule 6
          python virality_engine.py --no-youtube --no-twitter
        """)
    )
    p.add_argument("--top",         type=int,   default=30,    help="Show top N results")
    p.add_argument("--min-score",   type=float, default=0,     help="Min opportunity score 0-100")
    p.add_argument("--category",    default="all", choices=["all","reel","blog","post"])
    p.add_argument("--brief",       action="store_true",       help="Compact display (no breakdown)")
    p.add_argument("--export",      default="",                help="Export HTML dashboard path")
    p.add_argument("--output",      default="",                help="Save JSON results path")
    p.add_argument("--schedule",    type=int,   default=0,     help="Auto-run every N hours")
    p.add_argument("--no-youtube",  action="store_true")
    p.add_argument("--no-reddit",   action="store_true")
    p.add_argument("--no-github",   action="store_true")
    p.add_argument("--no-devto",    action="store_true")
    p.add_argument("--no-hn",       action="store_true")
    p.add_argument("--no-twitter",  action="store_true")
    args = p.parse_args()

    if args.schedule:
        run_scheduled(args, args.schedule)
        return

    result = run_pipeline(args)
    display(result, top=args.top, brief=args.brief)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    out_json = args.output or f"virality_{ts}.json"
    save_json(result,     out_json)
    save_markdown(result, out_json.replace(".json",".md"))

    export_path = args.export or f"virality_{ts}.html"
    export_html(result, export_path)


if __name__ == "__main__":
    main()
