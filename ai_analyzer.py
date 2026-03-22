"""
╔══════════════════════════════════════════════════════════════════════════╗
║         AI CONTENT STRATEGIST  v2  —  100% FREE with Gemini            ║
║   Fetches trends → AI analyzes → Gives you exact scripts & briefs      ║
╚══════════════════════════════════════════════════════════════════════════╝

DEFAULT PROVIDER: Gemini 2.5 Flash  (FREE, no credit card, 250 req/day)
FALLBACK 1:       Groq Llama 3.3    (FREE, no credit card, 14,400 req/day)
FALLBACK 2:       OpenRouter Free   (FREE, no credit card, multiple models)
PAID OPTION:      Anthropic Claude  (~$0.03/run, best quality)

GET FREE API KEYS (takes 2 minutes each):
  Gemini     →  aistudio.google.com          (just sign in with Google)
  Groq       →  console.groq.com             (instant signup)
  OpenRouter →  openrouter.ai                (instant signup)

SETUP:
  pip install requests beautifulsoup4 colorama schedule google-generativeai

  Add to .env:
    GEMINI_API_KEY=AIza...          ← FREE, get at aistudio.google.com
    GROQ_API_KEY=gsk_...            ← FREE, get at console.groq.com
    OPENROUTER_API_KEY=sk-or-...    ← FREE, get at openrouter.ai
    ANTHROPIC_API_KEY=sk-ant-...    ← PAID, get at console.anthropic.com
    YOUTUBE_API_KEY=AIza...         ← FREE, get at console.cloud.google.com

USAGE:
  python ai_analyzer.py                              # uses Gemini by default
  python ai_analyzer.py --provider groq              # use Groq instead
  python ai_analyzer.py --provider openrouter        # use OpenRouter
  python ai_analyzer.py --provider anthropic         # use Claude (paid)
  python ai_analyzer.py --top 15                     # analyze top 15 trends
  python ai_analyzer.py --niche "CSS animations"     # set your niche
  python ai_analyzer.py --size small                 # nano/small/medium/large
  python ai_analyzer.py --from-file results.json     # skip fetching, use saved
  python ai_analyzer.py --export report.html         # export HTML dashboard
  python ai_analyzer.py --schedule 24                # auto-run every 24 hours
"""

import os, re, sys, json, time, argparse, textwrap, datetime
from pathlib import Path

# ── Graceful imports ──────────────────────────────────────────────────────────
try:
    import requests
    from requests.adapters import HTTPAdapter, Retry
except ImportError:
    sys.exit("❌  pip install requests")

try:
    from colorama import Fore, Style, init as _ci
    _ci(autoreset=True)
except ImportError:
    class _S:
        def __getattr__(self, _): return ""
    Fore = Style = _S()

# ── Load .env (Windows-safe) ─────────────────────────────────────────────────
def _load_env():
    for p in [Path(".env"), Path(__file__).parent / ".env"]:
        if p.exists():
            for enc in ["utf-8", "utf-8-sig", "cp1252"]:
                try:
                    text = p.read_text(encoding=enc)
                    break
                except (UnicodeDecodeError, LookupError):
                    continue
            else:
                continue
            for line in text.splitlines():
                line = line.strip()
                if line and "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))

_load_env()

# ── Read all keys ─────────────────────────────────────────────────────────────
GEMINI_KEY      = os.environ.get("GEMINI_API_KEY", "")
GROQ_KEY        = os.environ.get("GROQ_API_KEY", "")
OPENROUTER_KEY  = os.environ.get("OPENROUTER_API_KEY", "")
ANTHROPIC_KEY   = os.environ.get("ANTHROPIC_API_KEY", "")
YT_KEY          = os.environ.get("YOUTUBE_API_KEY", "")

# ── Import virality engine ────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
try:
    import virality_engine as ve
    HAS_ENGINE = True
except ImportError:
    HAS_ENGINE = False
    print(f"{Fore.YELLOW}⚠️   virality_engine.py not found — place both files in same folder{Style.RESET_ALL}")


# ═════════════════════════════════════════════════════════════════════════════
#  PROVIDER DEFINITIONS
# ═════════════════════════════════════════════════════════════════════════════

PROVIDERS = {
    "gemini": {
        "name":     "Google Gemini 2.5 Flash",
        "key_env":  "GEMINI_API_KEY",
        "cost":     "FREE (250 req/day)",
        "get_key":  "aistudio.google.com",
        "install":  "pip install google-generativeai",
    },
    "groq": {
        "name":     "Groq — Llama 3.3 70B",
        "key_env":  "GROQ_API_KEY",
        "cost":     "FREE (14,400 req/day)",
        "get_key":  "console.groq.com",
        "install":  "pip install groq",
    },
    "openrouter": {
        "name":     "OpenRouter — DeepSeek / Llama 4",
        "key_env":  "OPENROUTER_API_KEY",
        "cost":     "FREE (multiple free models)",
        "get_key":  "openrouter.ai",
        "install":  "pip install openai",
    },
    "anthropic": {
        "name":     "Anthropic Claude Sonnet",
        "key_env":  "ANTHROPIC_API_KEY",
        "cost":     "~$0.03/run (best quality)",
        "get_key":  "console.anthropic.com",
        "install":  "pip install anthropic",
    },
}

CHANNEL_SIZES = {
    "nano":   "under 1,000 subscribers",
    "small":  "1,000-10,000 subscribers",
    "medium": "10,000-100,000 subscribers",
    "large":  "100,000+ subscribers",
}

DEFAULT_PROFILE = {
    "niche":    "coding tutorials — HTML, CSS, JavaScript animations and UI effects",
    "size":     "small",
    "style":    "short-form reels and carousels showing visual CSS/JS effects with source code",
    "audience": "beginner to intermediate web developers and coding students",
    "goal":     "grow subscribers and get views on coding content",
    "platform": "Instagram Reels and YouTube Shorts",
    "avoid":    "overly academic content, enterprise/backend heavy topics",
}


# ═════════════════════════════════════════════════════════════════════════════
#  AI PROVIDER CLIENTS
# ═════════════════════════════════════════════════════════════════════════════

class GeminiClient:
    """Google Gemini 2.5 Flash — FREE, best for this use case."""

    MODELS = [
        "gemini-2.0-flash",           # stable, widely available
        "gemini-2.0-flash-lite",      # lighter fallback
        "gemini-1.5-flash",           # very stable
        "gemini-1.5-flash-8b",        # smallest, most available
        "gemini-2.5-flash-preview-05-20",  # preview - may not be in all regions
        "gemini-pro",                 # classic fallback
    ]

    def __init__(self):
        # Read key at instantiation time — NOT at module import time.
        # This ensures app.py's runtime key injection is picked up correctly.
        key = os.environ.get("GEMINI_API_KEY", "") or GEMINI_KEY
        if not key:
            raise RuntimeError(
                "GEMINI_API_KEY not set.\n"
                "   Get free key at: aistudio.google.com\n"
                "   Sign in with Google → Get API Key → Create API key\n"
                "   Key starts with AIza..."
            )
        try:
            import google.generativeai as genai
        except ImportError:
            raise RuntimeError("pip install google-generativeai")

        genai.configure(api_key=key)
        self.genai       = genai
        self.key         = key
        self.tokens_used = 0
        self.provider    = "gemini"
        self.model_name  = None

        # Sanity check key format before any API call
        print("  Gemini key: " + key[:8] + "..." + key[-4:] + " (" + str(len(key)) + " chars)")
        if not key.startswith("AIza"):
            raise RuntimeError(
                "Gemini key format wrong. Got prefix: " + key[:12] +
                ".  Valid keys start with AIza and are ~39 chars."
                "  Get your key at aistudio.google.com"
            )
        if len(key) < 35:
            raise RuntimeError(
                "Gemini key too short (" + str(len(key)) + " chars). "
                "Valid keys are ~39 chars. Get key at aistudio.google.com"
            )
        print("  Gemini key format OK")

    def call(self, system: str, user: str) -> str:
        """Call Gemini. Tries each model in order until one works."""
        import google.generativeai as genai
        full_prompt = f"{system}\n\n{user}"

        models_to_try = [self.model_name] + self.MODELS if self.model_name else self.MODELS
        last_error    = None

        for model_name in models_to_try:
            if model_name is None:
                continue
            for attempt in range(3):
                try:
                    model = genai.GenerativeModel(
                        model_name        = model_name,
                        generation_config = {
                            "temperature":        0.4,
                            "response_mime_type": "application/json",
                            "max_output_tokens":  8192,
                        },
                    )
                    resp = model.generate_content(full_prompt)

                    if hasattr(resp, "usage_metadata"):
                        self.tokens_used += (
                            getattr(resp.usage_metadata, "prompt_token_count", 0) +
                            getattr(resp.usage_metadata, "candidates_token_count", 0)
                        )

                    self.model_name = model_name
                    return resp.text

                except Exception as e:
                    last_error = e
                    err        = str(e).lower()
                    full_err   = str(e)

                    # Always print the full error so it shows in the UI log terminal
                    print(f"  Gemini error [{model_name}] attempt {attempt+1}/3: {full_err}")

                    if "api_key" in err or "api key" in err or "invalid" in err or \
                       "credential" in err or "authentication" in err or \
                       "permission" in err or "403" in err or "401" in err:
                        # Key problem — no point retrying any model
                        raise RuntimeError(
                            f"Gemini API key error: {full_err}\n\n"
                            f"  Your key starts with: {self.key[:12]}...\n"
                            f"  Key length: {len(self.key)} chars\n\n"
                            f"  Fix: Go to aistudio.google.com → Get API Key\n"
                            f"  A valid Gemini key starts with 'AIza' and is ~39 chars long."
                        )
                    elif "not found" in err or "404" in err or \
                         "deprecated" in err or "does not exist" in err or \
                         "is not supported" in err or "not supported for" in err:
                        print("  Model " + model_name + " not available -- trying next...")
                        break   # skip to next model immediately
                    elif "quota" in err or "429" in err or "rate" in err or "resource" in err:
                        wait = 15 * (attempt + 1)
                        print("  Rate limited -- waiting " + str(wait) + "s...")
                        time.sleep(wait)
                    elif "response_mime_type" in err or "generation_config" in err:
                        # Some models don't support JSON mode — retry without it
                        print(f"  JSON mode not supported by {model_name} — retrying without it…")
                        try:
                            model2 = genai.GenerativeModel(model_name=model_name)
                            resp2  = model2.generate_content(full_prompt)
                            self.model_name = model_name
                            return resp2.text
                        except Exception as e2:
                            last_error = e2
                            print(f"  Retry without JSON mode also failed: {e2}")
                            break
                    else:
                        # Unknown error — log it fully and try next model
                        import traceback
                        print(f"  Unexpected Gemini error:\n{traceback.format_exc()}")
                        break

        raise RuntimeError(
            f"All Gemini models failed.\n"
            f"  Last error: {last_error}\n\n"
            f"  Things to check:\n"
            f"  1. Key is valid: aistudio.google.com → Get API Key (starts with AIza)\n"
            f"  2. Key has Gemini API enabled in Google Cloud Console\n"
            f"  3. No billing issues on your Google account\n"
            f"  4. Try a different provider: --provider groq (free, instant at console.groq.com)"
        )


class GroqClient:
    """Groq — Llama 3.3 70B — FREE, very fast."""

    def __init__(self):
        key = os.environ.get("GROQ_API_KEY", "") or GROQ_KEY
        if not key:
            raise RuntimeError(
                "GROQ_API_KEY not set.\n"
                "   Get free key at: console.groq.com — instant signup, no credit card"
            )
        try:
            from groq import Groq
            self.client = Groq(api_key=key)
        except ImportError:
            raise RuntimeError("pip install groq")

        self.tokens_used = 0
        self.provider    = "groq"

    def call(self, system: str, user: str) -> str:
        for attempt in range(3):
            try:
                resp = self.client.chat.completions.create(
                    model    = "llama-3.3-70b-versatile",
                    messages = [
                        {"role": "system", "content": system},
                        {"role": "user",   "content": user},
                    ],
                    temperature     = 0.4,
                    max_tokens      = 6000,
                    response_format = {"type": "json_object"},
                )
                self.tokens_used += resp.usage.total_tokens
                content = resp.choices[0].message.content

                # Groq returns JSON object — we need array, wrap if needed
                raw = content.strip()
                if raw.startswith("{") and '"items"' in raw:
                    parsed = json.loads(raw)
                    return json.dumps(parsed.get("items", [parsed]))
                return raw

            except Exception as e:
                err = str(e).lower()
                if "rate" in err or "429" in err:
                    wait = 20 * (attempt + 1)
                    print(f"\n  {Fore.YELLOW}⏳ Groq rate limit — waiting {wait}s…{Style.RESET_ALL}")
                    time.sleep(wait)
                else:
                    raise
        raise RuntimeError("Groq failed after 3 attempts")


class OpenRouterClient:
    """OpenRouter — access to DeepSeek V3, Llama 4, Qwen3 — FREE models."""

    FREE_MODELS = [
        "deepseek/deepseek-chat-v3-0324:free",
        "meta-llama/llama-4-maverick:free",
        "qwen/qwen3-235b-a22b:free",
        "deepseek/deepseek-r1:free",
    ]

    def __init__(self):
        if not OPENROUTER_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY not set in .env\n"
                "   Get free key at: openrouter.ai\n"
                "   Instant signup, no credit card"
            )
        try:
            from openai import OpenAI
            self.client = OpenAI(
                api_key  = OPENROUTER_KEY,
                base_url = "https://openrouter.ai/api/v1",
            )
        except ImportError:
            raise RuntimeError("pip install openai")

        self.tokens_used  = 0
        self.provider     = "openrouter"
        self.model_index  = 0

    def call(self, system: str, user: str) -> str:
        for attempt in range(len(self.FREE_MODELS)):
            model = self.FREE_MODELS[self.model_index % len(self.FREE_MODELS)]
            try:
                resp = self.client.chat.completions.create(
                    model    = model,
                    messages = [
                        {"role": "system", "content": system},
                        {"role": "user",   "content": user},
                    ],
                    temperature = 0.4,
                    max_tokens  = 6000,
                )
                if resp.usage:
                    self.tokens_used += resp.usage.total_tokens
                return resp.choices[0].message.content
            except Exception as e:
                err = str(e).lower()
                if "rate" in err or "quota" in err or "429" in err:
                    self.model_index += 1
                    print(f"\n  {Fore.YELLOW}⏳ Switching to next free model…{Style.RESET_ALL}")
                    time.sleep(5)
                else:
                    raise
        raise RuntimeError("All OpenRouter free models rate-limited")


class AnthropicClient:
    """Anthropic Claude Sonnet — best quality, ~$0.03/run."""

    def __init__(self):
        if not ANTHROPIC_KEY:
            raise RuntimeError(
                "ANTHROPIC_API_KEY not set in .env\n"
                "   Get key at: console.anthropic.com\n"
                "   New accounts get $5 free credits"
            )
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
        except ImportError:
            raise RuntimeError("pip install anthropic")

        self.tokens_used = 0
        self.provider    = "anthropic"

    def call(self, system: str, user: str) -> str:
        for attempt in range(3):
            try:
                resp = self.client.messages.create(
                    model      = "claude-sonnet-4-5",
                    max_tokens = 6000,
                    system     = system,
                    messages   = [{"role": "user", "content": user}],
                )
                self.tokens_used += resp.usage.input_tokens + resp.usage.output_tokens
                return resp.content[0].text
            except Exception as e:
                err = str(e).lower()
                if "rate" in err or "overload" in err:
                    wait = 30 * (attempt + 1)
                    print(f"\n  {Fore.YELLOW}⏳ Claude rate limit — waiting {wait}s…{Style.RESET_ALL}")
                    time.sleep(wait)
                else:
                    raise
        raise RuntimeError("Anthropic failed after 3 attempts")


def get_client(provider: str):
    """
    Return the right client. Auto-detects available keys if provider='auto'.
    Priority: gemini → groq → openrouter → anthropic
    """
    if provider == "auto":
        if GEMINI_KEY:     provider = "gemini"
        elif GROQ_KEY:     provider = "groq"
        elif OPENROUTER_KEY: provider = "openrouter"
        elif ANTHROPIC_KEY:  provider = "anthropic"
        else:
            _print_no_key_help()
            sys.exit(1)

    clients = {
        "gemini":     GeminiClient,
        "groq":       GroqClient,
        "openrouter": OpenRouterClient,
        "anthropic":  AnthropicClient,
    }

    if provider not in clients:
        sys.exit(f"❌  Unknown provider '{provider}'. Choose: gemini, groq, openrouter, anthropic")

    return clients[provider]()


def _print_no_key_help():
    print(f"\n{Fore.RED}{'='*62}")
    print(f"  ❌  No AI API key found in .env")
    print(f"{'='*62}{Style.RESET_ALL}")
    print(f"\n  Add ONE of these to your .env file:\n")
    print(f"  {Fore.GREEN}GEMINI_API_KEY=AIza...{Style.RESET_ALL}")
    print(f"    FREE — get at aistudio.google.com (sign in with Google)")
    print(f"\n  {Fore.YELLOW}GROQ_API_KEY=gsk_...{Style.RESET_ALL}")
    print(f"    FREE — get at console.groq.com (instant signup)")
    print(f"\n  {Fore.CYAN}OPENROUTER_API_KEY=sk-or-...{Style.RESET_ALL}")
    print(f"    FREE — get at openrouter.ai (instant signup)")
    print(f"\n  {Fore.MAGENTA}ANTHROPIC_API_KEY=sk-ant-...{Style.RESET_ALL}")
    print(f"    $0.03/run — get at console.anthropic.com ($5 free credits)")
    print(f"\n  Recommended: {Fore.GREEN}Gemini{Style.RESET_ALL} — free forever, no card, best quality\n")


# ═════════════════════════════════════════════════════════════════════════════
#  PROMPT BUILDER  (shared across all providers)
# ═════════════════════════════════════════════════════════════════════════════

def build_system_prompt(profile: dict) -> str:
    size_desc = CHANNEL_SIZES.get(profile.get("size", "small"), profile.get("size", ""))
    return f"""You are an expert social media content strategist specializing in coding and tech creators.

YOUR JOB: Analyze trending coding topics and tell a specific creator EXACTLY what to make to get maximum views and subscribers.

THE CREATOR'S PROFILE:
- Niche: {profile.get('niche', DEFAULT_PROFILE['niche'])}
- Channel size: {size_desc}
- Content style: {profile.get('style', DEFAULT_PROFILE['style'])}
- Target audience: {profile.get('audience', DEFAULT_PROFILE['audience'])}
- Goal: {profile.get('goal', DEFAULT_PROFILE['goal'])}
- Platform: {profile.get('platform', DEFAULT_PROFILE['platform'])}
- Avoid: {profile.get('avoid', DEFAULT_PROFILE['avoid'])}

YOUR ANALYSIS RULES:
1. CONTEXT OVER KEYWORDS — "CSS is dead" = controversy post, NOT a tutorial opportunity
2. EMOTIONAL ANGLE — What frustration, excitement, or curiosity does this tap into?
3. COMPETITION REALITY — Is YouTube/Instagram already flooded with this? Be brutally honest
4. AUDIENCE FIT — Will this attract the right viewers who want to subscribe for more?
5. SUBSCRIBER INTENT — Will viewers who watch this follow for more content like it?
6. TIMING URGENCY — Is this a 48-hour window or evergreen?
7. EFFORT vs REWARD — Is spending 1 hour on this reel worth it?

RESPOND ONLY WITH VALID JSON ARRAY — no markdown fences, no explanation text outside the array."""


def build_user_prompt(items: list[dict]) -> str:
    items_data = []
    for i, item in enumerate(items):
        items_data.append({
            "id":          i,
            "title":       item.get("title", ""),
            "description": (item.get("description", "") or "")[:180],
            "source":      item.get("source", ""),
            "math_score":  item.get("_score", 0),
            "math_verdict":item.get("verdict", ""),
            "tier":        item.get("tier", ""),
            "metrics": {
                "views":             item.get("views", 0),
                "likes":             item.get("likes", 0),
                "comments":          item.get("comments", 0),
                "upvotes":           item.get("score", 0),
                "stars":             item.get("stars", 0),
                "stars_this_week":   item.get("stars_gained_week", 0),
                "reactions":         item.get("reactions", 0),
                "points":            item.get("points", 0),
                "upvote_pct":        item.get("upvote_pct", 0),
            }
        })

    schema = """{
  "id": <int — same as input>,
  "ai_score": <int 0-100 — your opportunity score for THIS creator>,
  "verdict": "MAKE NOW" | "MAKE THIS WEEK" | "EVERGREEN ANYTIME" | "SKIP",
  "confidence": "HIGH" | "MEDIUM" | "LOW",
  "best_format": "reel" | "blog" | "post" | "thread",
  "duration": "15s" | "30s" | "60s" | "3min" | "long-form",
  "why_make_it": "<1-2 sentences: WHY this will get views for this specific creator>",
  "why_skip_it": "<only fill if verdict=SKIP: specific reason to avoid this>",
  "emotional_angle": "<the exact emotion/frustration/excitement this taps — be specific>",
  "competition_reality": "<honest: is YouTube/Instagram saturated with this? what's the gap?>",
  "subscriber_potential": "HIGH" | "MEDIUM" | "LOW",
  "subscriber_reason": "<will watchers want to subscribe for more? why?>",
  "posting_window": "<how many days before topic peaks, e.g. '3 days' or 'evergreen'>",
  "hook": "<first 3-5 words that stop the scroll — punchy, no fluff>",
  "hook_alternatives": ["<alt hook 1>", "<alt hook 2>"],
  "thumbnail_text": "<bold thumbnail overlay — MAX 4 WORDS, ALL CAPS>",
  "thumbnail_concept": "<what to show visually on the thumbnail — 1 line>",
  "reel_script": {
    "15s": "<complete word-for-word 15 second script>",
    "30s": "<complete word-for-word 30 second script>",
    "60s": "<complete word-for-word 60 second script>"
  },
  "content_structure": [
    "<step 1: opening hook — what to show/say>",
    "<step 2: main content>",
    "<step 3: key reveal or demo>",
    "<step 4: CTA — what to ask viewers to do>"
  ],
  "caption": "<full ready-to-post Instagram/YouTube caption with hook + value + CTA>",
  "hashtags": ["tag1", "tag2", "up to 15 tags"],
  "code_to_show": "<exact code snippet or CSS property to demonstrate — be specific>",
  "visual_concept": "<describe exactly what should appear on screen during the video>",
  "repurpose": {
    "twitter_thread": "<opening hook tweet for a thread version>",
    "carousel_title": "<title for carousel post version>",
    "blog_headline": "<SEO blog headline if writing an article>"
  },
  "ai_notes": "<any extra insight: best time to post, specific trend to watch, creative angle>"
}"""

    return f"""Analyze these {len(items)} trending coding topics for the creator in the system prompt.

TRENDING ITEMS:
{json.dumps(items_data, indent=2)}

Return a JSON ARRAY where each element follows this schema exactly:
{schema}

RETURN: A valid JSON array [ {{...}}, {{...}} ] — nothing else. No markdown. No explanation."""


# ═════════════════════════════════════════════════════════════════════════════
#  RESPONSE PARSER  (robust — handles all provider quirks)
# ═════════════════════════════════════════════════════════════════════════════

def parse_ai_response(raw: str, original_items: list[dict]) -> list[dict]:
    """Clean + parse AI response, merge with original items."""
    # Strip markdown fences
    text = raw.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*```\s*$', '', text, flags=re.MULTILINE)
    text = text.strip()

    # Try direct parse
    ai_results = None
    try:
        parsed = json.loads(text)
        # Handle { "items": [...] } wrapper some models return
        if isinstance(parsed, dict):
            for key in ["items", "results", "analysis", "data", "trends"]:
                if key in parsed and isinstance(parsed[key], list):
                    ai_results = parsed[key]
                    break
            if ai_results is None:
                ai_results = [parsed]  # single item wrapped in object
        elif isinstance(parsed, list):
            ai_results = parsed
    except json.JSONDecodeError:
        pass

    # Fallback: extract JSON array with regex
    if ai_results is None:
        m = re.search(r'\[\s*\{[\s\S]*\}\s*\]', text)
        if m:
            try:
                ai_results = json.loads(m.group(0))
            except Exception:
                pass

    if ai_results is None:
        print(f"  {Fore.RED}⚠️   Could not parse AI response — using math scores only{Style.RESET_ALL}")
        return original_items

    # Build id → ai_result map
    ai_map = {}
    for r in ai_results:
        if isinstance(r, dict):
            rid = r.get("id", r.get("item_id", r.get("index")))
            if rid is not None:
                ai_map[int(rid)] = r

    # Merge AI fields into original items
    enriched = []
    for i, item in enumerate(original_items):
        ai  = ai_map.get(i, {})
        out = dict(item)
        # Core scores
        out["ai_score"]            = ai.get("ai_score", item.get("_score", 0))
        out["ai_verdict"]          = ai.get("verdict", "")
        out["ai_confidence"]       = ai.get("confidence", "")
        out["ai_best_format"]      = ai.get("best_format", item.get("best_format", ""))
        out["ai_duration"]         = ai.get("duration", "")
        # Analysis
        out["why_make_it"]         = ai.get("why_make_it", "")
        out["why_skip_it"]         = ai.get("why_skip_it", "")
        out["emotional_angle"]     = ai.get("emotional_angle", "")
        out["competition_reality"] = ai.get("competition_reality", "")
        out["subscriber_potential"]= ai.get("subscriber_potential", "")
        out["subscriber_reason"]   = ai.get("subscriber_reason", "")
        out["posting_window"]      = ai.get("posting_window", "")
        # Creative brief
        out["hook"]                = ai.get("hook", "")
        out["hook_alternatives"]   = ai.get("hook_alternatives", [])
        out["thumbnail_text"]      = ai.get("thumbnail_text", "")
        out["thumbnail_concept"]   = ai.get("thumbnail_concept", "")
        out["reel_script"]         = ai.get("reel_script", {})
        out["content_structure"]   = ai.get("content_structure", [])
        out["caption"]             = ai.get("caption", "")
        out["hashtags"]            = ai.get("hashtags", [])
        out["code_to_show"]        = ai.get("code_to_show", "")
        out["visual_concept"]      = ai.get("visual_concept", "")
        out["repurpose"]           = ai.get("repurpose", {})
        out["ai_notes"]            = ai.get("ai_notes", "")
        enriched.append(out)

    return enriched


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN ANALYSIS LOOP
# ═════════════════════════════════════════════════════════════════════════════

def analyze_all(items: list[dict], client, profile: dict, batch_size: int = 6) -> list[dict]:
    system  = build_system_prompt(profile)
    total   = len(items)
    batches = [items[i:i+batch_size] for i in range(0, total, batch_size)]
    results = []

    provider_info = PROVIDERS.get(client.provider, {})
    print(f"\n  🤖  {provider_info.get('name', client.provider)} analyzing {total} trends…")
    print(f"  💰  Cost: {provider_info.get('cost', 'unknown')}\n")

    for bi, batch in enumerate(batches, 1):
        print(f"  📡  Batch {bi}/{len(batches)} ({len(batch)} items)…", end="", flush=True)
        try:
            user_prompt = build_user_prompt(batch)
            raw         = client.call(system, user_prompt)
            enriched    = parse_ai_response(raw, batch)
            results.extend(enriched)
            tokens = getattr(client, "tokens_used", 0)
            print(f" ✅  {f'({tokens:,} tokens)' if tokens else ''}")
        except Exception as e:
            print(f" {Fore.RED}❌ {e}{Style.RESET_ALL}")
            results.extend(batch)  # keep unmodified on error
        if bi < len(batches):
            time.sleep(1.5)  # gentle rate limiting

    # Sort by AI score
    results.sort(key=lambda x: x.get("ai_score", x.get("_score", 0)), reverse=True)
    return results


# ═════════════════════════════════════════════════════════════════════════════
#  TERMINAL DISPLAY
# ═════════════════════════════════════════════════════════════════════════════

def display(items: list[dict], top: int = 20, show_scripts: bool = True):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    make_now  = [i for i in items if "NOW"  in i.get("ai_verdict", "")]
    this_week = [i for i in items if "WEEK" in i.get("ai_verdict", "")]
    evergreen = [i for i in items if "EVER" in i.get("ai_verdict", "")]
    skips     = [i for i in items if "SKIP" in i.get("ai_verdict", "")]

    print(f"\n{Fore.CYAN}{'='*68}")
    print(f"  AI CONTENT STRATEGY REPORT  —  {now}")
    print(f"{'='*68}{Style.RESET_ALL}")
    print(f"  {Fore.GREEN}Make Now: {len(make_now)}{Style.RESET_ALL}   "
          f"{Fore.YELLOW}This Week: {len(this_week)}{Style.RESET_ALL}   "
          f"{Fore.CYAN}Evergreen: {len(evergreen)}{Style.RESET_ALL}   "
          f"{Fore.RED}Skip: {len(skips)}{Style.RESET_ALL}")
    print()

    shown = 0
    tiers = [
        (make_now,  f"{Fore.GREEN}{'#'*68}\n  MAKE NOW — record today or tomorrow\n{'#'*68}{Style.RESET_ALL}"),
        (this_week, f"{Fore.YELLOW}{'-'*68}\n  MAKE THIS WEEK — 7-day window\n{'-'*68}{Style.RESET_ALL}"),
        (evergreen, f"{Fore.CYAN}{'-'*68}\n  EVERGREEN — make anytime\n{'-'*68}{Style.RESET_ALL}"),
    ]

    for tier_items, header in tiers:
        if not tier_items or shown >= top:
            break
        print(f"\n{header}\n")
        for item in tier_items:
            if shown >= top:
                break
            _print_item(item, shown + 1, show_scripts)
            shown += 1

    print(f"\n{Fore.CYAN}{'='*68}{Style.RESET_ALL}\n")


def _print_item(item: dict, rank: int, show_scripts: bool):
    ai_s   = item.get("ai_score", 0)
    ms     = item.get("_score", 0)
    verdict= item.get("ai_verdict", "")
    fmt    = item.get("ai_best_format", item.get("best_format", ""))
    src    = item.get("source", "")
    title  = item.get("title", "")[:66]
    conf   = item.get("ai_confidence", "")
    sub_p  = item.get("subscriber_potential", "")
    dur    = item.get("ai_duration", "")
    window = item.get("posting_window", "")

    # Color mapping
    sc_col = Fore.GREEN if ai_s >= 78 else Fore.YELLOW if ai_s >= 60 else Fore.RED
    sub_col= Fore.GREEN if sub_p == "HIGH" else Fore.YELLOW if sub_p == "MEDIUM" else Fore.RED
    src_col= {"youtube":Fore.RED,"reddit":Fore.YELLOW,"github":Fore.WHITE,
               "devto":Fore.MAGENTA,"hackernews":Fore.CYAN,"twitter_x":Fore.BLUE}.get(src, Fore.WHITE)
    filled = int(ai_s / 100 * 20)
    bar    = f"{sc_col}{'|'*filled}{'.'*(20-filled)}{Style.RESET_ALL}"

    print(f"  {Style.BRIGHT}{rank:>2}. {title}{Style.RESET_ALL}")
    print(f"      AI [{bar}] {sc_col}{ai_s}{Style.RESET_ALL}  Math:{ms:.0f}  "
          f"{src_col}[{src.upper()}]{Style.RESET_ALL}  {fmt.upper()} {dur}  conf:{conf}")
    print(f"      Sub growth: {sub_col}{sub_p}{Style.RESET_ALL}  |  Window: {window}")

    if item.get("why_make_it"):
        print(f"      {Fore.GREEN}+  {item['why_make_it']}{Style.RESET_ALL}")
    if item.get("why_skip_it"):
        print(f"      {Fore.RED}-  {item['why_skip_it']}{Style.RESET_ALL}")
    if item.get("emotional_angle"):
        print(f"      {Fore.CYAN}~  {item['emotional_angle']}{Style.RESET_ALL}")
    if item.get("competition_reality"):
        print(f"      *  {item['competition_reality']}")

    if item.get("hook"):
        print(f"\n      {Style.BRIGHT}HOOK: \"{item['hook']}\"{Style.RESET_ALL}")
        if item.get("hook_alternatives"):
            alts = "  /  ".join(f"\"{h}\"" for h in item["hook_alternatives"][:2])
            print(f"            Alts: {alts}")

    if item.get("thumbnail_text"):
        print(f"      THUMB: [{item['thumbnail_text']}] — {item.get('thumbnail_concept','')}")

    if item.get("code_to_show"):
        print(f"      CODE:  {item['code_to_show']}")

    if item.get("content_structure"):
        print(f"      STRUCTURE:")
        for step in item["content_structure"][:4]:
            print(f"         > {step}")

    if show_scripts and item.get("reel_script"):
        scripts = item["reel_script"]
        for dur_key, label in [("30s", "30s SCRIPT"), ("15s", "15s SCRIPT")]:
            if scripts.get(dur_key):
                print(f"\n      {Style.BRIGHT}{label}:{Style.RESET_ALL}")
                for line in textwrap.wrap(scripts[dur_key], 64):
                    print(f"         {line}")
                break  # show only one script in terminal

    if item.get("caption"):
        cap = item["caption"][:130] + "..." if len(item.get("caption","")) > 130 else item.get("caption","")
        print(f"\n      CAPTION: {cap}")

    if item.get("hashtags"):
        print(f"      TAGS: {' '.join(('#'+t if not t.startswith('#') else t) for t in item['hashtags'][:10])}")

    rp = item.get("repurpose") or {}
    if rp.get("twitter_thread"):
        print(f"      THREAD: \"{rp['twitter_thread'][:80]}\"")

    print(f"      URL: {item.get('url','')[:68]}")
    print()


# ═════════════════════════════════════════════════════════════════════════════
#  HTML DASHBOARD
# ═════════════════════════════════════════════════════════════════════════════

def export_html(items: list[dict], path: str, profile: dict, provider: str):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    def sc(s):
        if s >= 78: return "#22c55e"
        if s >= 60: return "#eab308"
        return "#ef4444"

    def vbg(v):
        if "NOW"  in v: return "#031a0e"
        if "WEEK" in v: return "#181208"
        if "EVER" in v: return "#071628"
        return "#180808"

    provider_name = PROVIDERS.get(provider, {}).get("name", provider)

    cards = ""
    for item in items[:50]:
        ai_s   = item.get("ai_score", 0)
        v      = item.get("ai_verdict","")
        src    = item.get("source","")
        fmt    = item.get("ai_best_format", item.get("best_format",""))
        dur    = item.get("ai_duration","")
        conf   = item.get("ai_confidence","")
        sub_p  = item.get("subscriber_potential","")
        hook   = item.get("hook","")
        thumb  = item.get("thumbnail_text","")
        thumb_c= item.get("thumbnail_concept","")
        code   = item.get("code_to_show","")
        cap    = (item.get("caption") or "")[:220]
        tags   = " ".join(("#"+t if not t.startswith("#") else t) for t in (item.get("hashtags") or [])[:12])
        struct = "".join(f"<li>{s}</li>" for s in (item.get("content_structure") or [])[:4])
        scripts= item.get("reel_script") or {}
        rp     = item.get("repurpose") or {}
        sub_col= "#22c55e" if sub_p=="HIGH" else "#eab308" if sub_p=="MEDIUM" else "#ef4444"

        metrics = []
        for k,lbl in [("views","views"),("score","upvotes"),("stars","stars"),
                       ("reactions","reactions"),("points","pts"),("comments","comments")]:
            if item.get(k): metrics.append(f'<span class="metric">{lbl}: {item[k]:,}</span>')
        if item.get("stars_gained_week",0) > 0:
            metrics.append(f'<span class="metric">+{item["stars_gained_week"]:,} stars/wk</span>')

        hooks_html = ""
        if hook:
            alts = item.get("hook_alternatives",[])
            alt_html = "".join(f'<div class="hook-alt">Alt: "{a}"</div>' for a in alts[:2])
            hooks_html = f'<div class="hook-box"><span class="hook-icon">HOOK</span><span class="hook-text">"{hook}"</span>{alt_html}</div>'

        scripts_html = ""
        for dur_key, label in [("15s","15s"), ("30s","30s"), ("60s","60s")]:
            if scripts.get(dur_key):
                scripts_html += f'<div class="script-block"><div class="script-hdr">{label} Script</div><div class="script-body">{scripts[dur_key]}</div></div>'

        cards += f"""<div class="card" style="border-color:{sc(ai_s)};background:{vbg(v)}">
  <div class="card-top">
    <div class="score-ring" style="border-color:{sc(ai_s)};color:{sc(ai_s)}">
      <div class="score-num">{ai_s}</div><div class="score-lbl">AI</div>
    </div>
    <div class="card-body">
      <div class="card-title">{item.get('title','')[:72]}</div>
      <div class="badges">
        <span class="badge src-{src}">{src.upper()}</span>
        <span class="badge b-fmt">{fmt.upper()} {dur}</span>
        <span class="badge b-conf">conf:{conf}</span>
      </div>
      <div class="verdict" style="color:{sc(ai_s)}">{v}</div>
    </div>
  </div>
  <div class="metrics-row">{''.join(metrics[:5])}</div>
  <div class="sub-row">Sub growth: <strong style="color:{sub_col}">{sub_p}</strong> &nbsp;|&nbsp; Window: {item.get('posting_window','')}</div>
  {"<div class='why'>+ "+item.get('why_make_it','')+"</div>" if item.get('why_make_it') else ""}
  {"<div class='angle'>~ "+item.get('emotional_angle','')+"</div>" if item.get('emotional_angle') else ""}
  {"<div class='comp'>* "+item.get('competition_reality','')+"</div>" if item.get('competition_reality') else ""}
  {"<div class='skip'>- "+item.get('why_skip_it','')+"</div>" if item.get('why_skip_it') else ""}
  {hooks_html}
  {"<div class='thumb-box'>THUMBNAIL: <strong>"+thumb+"</strong> — "+thumb_c+"</div>" if thumb else ""}
  {"<div class='code-box'>CODE: "+code+"</div>" if code else ""}
  {"<ul class='structure'>"+struct+"</ul>" if struct else ""}
  {scripts_html}
  {"<div class='caption-box'>"+cap+"</div>" if cap else ""}
  {"<div class='tags-box'>"+tags+"</div>" if tags else ""}
  {"<div class='thread-box'>THREAD: \""+rp.get('twitter_thread','')[:100]+"\"</div>" if rp.get('twitter_thread') else ""}
  <a class="src-link" href="{item.get('url','')}" target="_blank">View source</a>
</div>"""

    make_now_c  = sum(1 for i in items if "NOW"  in i.get("ai_verdict",""))
    this_week_c = sum(1 for i in items if "WEEK" in i.get("ai_verdict",""))
    evergreen_c = sum(1 for i in items if "EVER" in i.get("ai_verdict",""))
    high_sub_c  = sum(1 for i in items if i.get("subscriber_potential")=="HIGH")

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Content Strategy — {now}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&display=swap');
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#020817;color:#e2e8f0;font-family:'JetBrains Mono',monospace;padding:28px;line-height:1.5}}
h1{{font-size:26px;font-weight:700;background:linear-gradient(135deg,#22c55e,#06b6d4,#f59e0b);
    -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:4px}}
.sub{{color:#475569;font-size:12px;margin-bottom:6px}}
.profile-bar{{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:12px 18px;
              margin-bottom:24px;font-size:11px;color:#64748b;line-height:1.8}}
.profile-bar strong{{color:#94a3b8}}
.stats{{display:flex;gap:12px;margin-bottom:28px;flex-wrap:wrap}}
.stat{{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:14px 20px}}
.stat-n{{font-size:28px;font-weight:700;margin-bottom:2px}}
.stat-l{{color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:1px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(540px,1fr));gap:18px}}
.card{{border:1.5px solid;border-radius:16px;padding:22px;transition:transform .15s}}
.card:hover{{transform:translateY(-2px)}}
.card-top{{display:flex;gap:14px;align-items:flex-start;margin-bottom:14px}}
.score-ring{{width:64px;height:64px;border-radius:50%;border:3px solid;display:flex;
             flex-direction:column;align-items:center;justify-content:center;flex-shrink:0}}
.score-num{{font-size:22px;font-weight:700;line-height:1.1}}
.score-lbl{{font-size:9px;opacity:.6}}
.card-body{{flex:1;min-width:0}}
.card-title{{font-size:13px;font-weight:600;color:#f1f5f9;margin-bottom:8px;line-height:1.4}}
.badges{{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:6px}}
.badge{{padding:2px 9px;border-radius:20px;font-size:10px;font-weight:600}}
.src-youtube{{background:#7f1d1d;color:#fca5a5}}.src-reddit{{background:#431407;color:#fdba74}}
.src-github{{background:#1e293b;color:#94a3b8}}.src-devto{{background:#2e1065;color:#c4b5fd}}
.src-hackernews{{background:#0c1a2e;color:#7dd3fc}}.src-twitter_x{{background:#0a0a1a;color:#93c5fd}}
.b-fmt{{background:#1e293b;color:#94a3b8}}.b-conf{{background:#1e293b;color:#fbbf24}}
.verdict{{font-size:11px;font-weight:700}}
.metrics-row{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}}
.metric{{background:#0f172a;padding:3px 10px;border-radius:20px;font-size:10px;color:#94a3b8}}
.sub-row{{font-size:11px;color:#64748b;margin-bottom:10px}}
.why{{background:#031a0e;border-left:3px solid #22c55e;padding:7px 11px;border-radius:4px;font-size:11px;color:#bbf7d0;margin-bottom:6px}}
.angle{{background:#071628;border-left:3px solid #06b6d4;padding:7px 11px;border-radius:4px;font-size:11px;color:#bae6fd;margin-bottom:6px}}
.comp{{background:#181208;border-left:3px solid #f59e0b;padding:7px 11px;border-radius:4px;font-size:11px;color:#fde68a;margin-bottom:6px}}
.skip{{background:#180808;border-left:3px solid #ef4444;padding:7px 11px;border-radius:4px;font-size:11px;color:#fecaca;margin-bottom:6px}}
.hook-box{{background:#0f172a;border:1px solid #7c3aed44;border-radius:8px;padding:10px 13px;margin-bottom:8px}}
.hook-icon{{color:#7c3aed;font-size:9px;font-weight:700;margin-right:8px}}
.hook-text{{color:#ddd6fe;font-size:13px;font-weight:600}}
.hook-alt{{color:#64748b;font-size:10px;margin-top:3px}}
.thumb-box{{background:#0f172a;border-radius:6px;padding:7px 11px;font-size:11px;color:#fde68a;margin-bottom:6px}}
.code-box{{background:#0a0a14;border:1px solid #1e293b;border-radius:6px;padding:7px 11px;font-size:10px;color:#6ee7b7;margin-bottom:6px;font-family:monospace}}
.structure{{margin:6px 0 6px 16px;color:#94a3b8;font-size:10px}}
.structure li{{margin-bottom:2px}}
.script-block{{background:#0a0f0a;border:1px solid #1a3a1a;border-radius:7px;padding:10px;margin-bottom:6px}}
.script-hdr{{color:#22c55e;font-size:9px;font-weight:700;margin-bottom:5px}}
.script-body{{color:#dcfce7;font-size:10px;line-height:1.6}}
.caption-box{{background:#0f0a1a;border-left:2px solid #7c3aed;padding:7px 11px;font-size:10px;color:#e9d5ff;margin-bottom:6px;border-radius:4px}}
.tags-box{{color:#38bdf8;font-size:10px;margin-bottom:6px}}
.thread-box{{background:#0a0f1a;border-left:2px solid #38bdf8;padding:7px 11px;font-size:10px;color:#bae6fd;margin-bottom:6px;border-radius:4px}}
.src-link{{color:#38bdf8;font-size:10px;text-decoration:none}}
.src-link:hover{{text-decoration:underline}}
</style></head><body>
<h1>AI Content Strategy Report</h1>
<div class="sub">Generated: {now}  ·  Provider: {provider_name}  ·  {len(items)} trends analyzed</div>
<div class="profile-bar">
  <strong>Niche:</strong> {profile.get('niche','')}  &nbsp;|&nbsp;
  <strong>Size:</strong> {CHANNEL_SIZES.get(profile.get('size','small'),'')}  &nbsp;|&nbsp;
  <strong>Platform:</strong> {profile.get('platform','')}
</div>
<div class="stats">
  <div class="stat"><div class="stat-n" style="color:#22c55e">{make_now_c}</div><div class="stat-l">Make Now</div></div>
  <div class="stat"><div class="stat-n" style="color:#eab308">{this_week_c}</div><div class="stat-l">This Week</div></div>
  <div class="stat"><div class="stat-n" style="color:#06b6d4">{evergreen_c}</div><div class="stat-l">Evergreen</div></div>
  <div class="stat"><div class="stat-n" style="color:#a855f7">{high_sub_c}</div><div class="stat-l">High Sub Growth</div></div>
  <div class="stat"><div class="stat-n" style="color:#f8fafc">{len(items)}</div><div class="stat-l">Total Analyzed</div></div>
</div>
<div class="grid">{cards}</div>
</body></html>"""

    Path(path).write_text(html, encoding="utf-8")
    sz = Path(path).stat().st_size // 1024
    print(f"  HTML report  → {path}  ({sz} KB)")


# ═════════════════════════════════════════════════════════════════════════════
#  SAVE  JSON + MARKDOWN
# ═════════════════════════════════════════════════════════════════════════════

def save_json(items: list[dict], meta: dict, path: str):
    Path(path).write_text(
        json.dumps({"meta": meta, "items": items}, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8"
    )
    print(f"  JSON         → {path}")


def save_markdown(items: list[dict], path: str, profile: dict):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# AI Content Strategy Report\n",
        f"*{now}  ·  Niche: {profile.get('niche','')}*\n",
        "---\n",
    ]
    for tier_key, header in [("NOW","MAKE NOW"),("WEEK","MAKE THIS WEEK"),
                               ("EVER","EVERGREEN"),("SKIP","SKIP")]:
        tier_items = [i for i in items if tier_key in i.get("ai_verdict","")]
        if not tier_items: continue
        lines.append(f"\n## {header}\n")
        for n, item in enumerate(tier_items[:15], 1):
            scripts = item.get("reel_script") or {}
            rp      = item.get("repurpose") or {}
            lines += [
                f"### {n}. {item.get('title','')}",
                f"**Score:** {item.get('ai_score',0)}/100  |  "
                f"**Format:** {item.get('ai_best_format','')} {item.get('ai_duration','')}  |  "
                f"**Sub growth:** {item.get('subscriber_potential','')}",
                f"**Why:** {item.get('why_make_it','')}",
                f"**Angle:** {item.get('emotional_angle','')}",
                f"**Competition:** {item.get('competition_reality','')}",
                f"**Window:** {item.get('posting_window','')}",
                f"\n**Hook:** \"{item.get('hook','')}\"",
                f"**Thumbnail:** {item.get('thumbnail_text','')} — {item.get('thumbnail_concept','')}",
                f"**Code to show:** {item.get('code_to_show','')}",
                "",
            ]
            if scripts.get("30s"):
                lines += [f"**30s Script:**", f"> {scripts['30s']}", ""]
            if scripts.get("15s"):
                lines += [f"**15s Script:**", f"> {scripts['15s']}", ""]
            struct = item.get("content_structure",[])
            if struct:
                lines.append("**Structure:**")
                for s in struct: lines.append(f"- {s}")
                lines.append("")
            if item.get("caption"):
                lines += [f"**Caption:**", item["caption"][:300], ""]
            if item.get("hashtags"):
                lines += [f"**Hashtags:** {' '.join(item['hashtags'][:15])}", ""]
            if rp.get("twitter_thread"):
                lines += [f"**Thread hook:** \"{rp['twitter_thread']}\"", ""]
            lines += [f"**Source:** {item.get('url','')}", "---", ""]

    Path(path).write_text("\n".join(lines), encoding="utf-8")
    print(f"  Markdown     → {path}")


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN PIPELINE
# ═════════════════════════════════════════════════════════════════════════════

def build_profile(args) -> dict:
    p = dict(DEFAULT_PROFILE)
    if getattr(args, "niche",    None): p["niche"]    = args.niche
    if getattr(args, "size",     None): p["size"]     = args.size
    if getattr(args, "platform", None): p["platform"] = args.platform
    return p


def run(args):
    profile  = build_profile(args)
    provider = getattr(args, "provider", "auto") or "auto"
    top_n    = getattr(args, "top", 20) or 20

    # ── Step 1: Fetch or load items ──────────────────────────────────────
    from_file = getattr(args, "from_file", None)
    if from_file:
        print(f"\n  Loading from {from_file}…")
        raw   = json.loads(Path(from_file).read_text(encoding="utf-8"))
        items = raw.get("all", raw.get("items", []))
        print(f"  Loaded {len(items)} items")
    else:
        if not HAS_ENGINE:
            sys.exit("❌  virality_engine.py not found in same folder")
        ve.YT_KEY = YT_KEY

        class EA:
            no_youtube = getattr(args, "no_youtube", False)
            no_reddit  = getattr(args, "no_reddit",  False)
            no_github  = getattr(args, "no_github",  False)
            no_devto   = getattr(args, "no_devto",   False)
            no_hn      = getattr(args, "no_hn",      False)
            no_twitter = getattr(args, "no_twitter", False)
            min_score  = 0
            category   = "all"

        result = ve.run_pipeline(EA())
        items  = result.get("all", [])

    candidates = items[:top_n]
    print(f"\n  Top {len(candidates)} items selected for AI analysis")

    # ── Step 2: Init AI client ───────────────────────────────────────────
    try:
        client = get_client(provider)
        print(f"  Provider: {PROVIDERS.get(client.provider,{}).get('name', client.provider)}")
    except RuntimeError as e:
        print(f"\n{Fore.RED}  {e}{Style.RESET_ALL}")
        # Try auto-fallback
        for fallback in ["gemini","groq","openrouter","anthropic"]:
            if fallback == provider: continue
            try:
                client = get_client(fallback)
                print(f"  {Fore.YELLOW}Auto-fallback to: {PROVIDERS[fallback]['name']}{Style.RESET_ALL}")
                break
            except RuntimeError:
                continue
        else:
            _print_no_key_help()
            return

    # ── Step 3: AI analysis ──────────────────────────────────────────────
    ai_items = analyze_all(candidates, client, profile, batch_size=5)

    tokens   = getattr(client, "tokens_used", 0)
    provider_info = PROVIDERS.get(client.provider, {})
    cost_str = provider_info.get("cost", "")
    print(f"\n  Tokens used: {tokens:,}  |  Cost: {cost_str}")

    # ── Step 4: Display ──────────────────────────────────────────────────
    show_scripts = not getattr(args, "brief", False)
    display(ai_items, top=top_n, show_scripts=show_scripts)

    # ── Step 5: Save all outputs ─────────────────────────────────────────
    ts  = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    meta = {
        "generated_at":    datetime.datetime.utcnow().isoformat()+"Z",
        "provider":        client.provider,
        "provider_name":   provider_info.get("name",""),
        "tokens_used":     tokens,
        "total_items":     len(ai_items),
        "make_now":        sum(1 for i in ai_items if "NOW"  in i.get("ai_verdict","")),
        "this_week":       sum(1 for i in ai_items if "WEEK" in i.get("ai_verdict","")),
        "evergreen":       sum(1 for i in ai_items if "EVER" in i.get("ai_verdict","")),
        "high_sub_growth": sum(1 for i in ai_items if i.get("subscriber_potential")=="HIGH"),
        "profile":         profile,
    }

    out_json    = getattr(args,"output",None)  or f"ai_strategy_{ts}.json"
    export_path = getattr(args,"export",None)  or f"ai_strategy_{ts}.html"

    print(f"\n  Saving outputs…")
    save_json(ai_items, meta, out_json)
    save_markdown(ai_items, out_json.replace(".json",".md"), profile)
    export_html(ai_items, export_path, profile, client.provider)

    print(f"\n{Fore.GREEN}  Done!  3 files saved:{Style.RESET_ALL}")
    print(f"    {out_json}")
    print(f"    {out_json.replace('.json','.md')}")
    print(f"    {export_path}\n")


# ═════════════════════════════════════════════════════════════════════════════
#  SCHEDULER
# ═════════════════════════════════════════════════════════════════════════════

def run_scheduled(args, interval_h: int):
    try:
        import schedule as sched
    except ImportError:
        sys.exit("❌  pip install schedule")

    def _job():
        print(f"\n  [{datetime.datetime.now().strftime('%H:%M')}] Scheduled run…")
        run(args)

    print(f"  Scheduler: every {interval_h}h — first run now…")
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
        description="AI-powered coding content strategist — free with Gemini",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        FREE OPTIONS (no credit card):
          Gemini     →  aistudio.google.com     (BEST — 250 req/day)
          Groq       →  console.groq.com        (fast — 14,400 req/day)
          OpenRouter →  openrouter.ai           (multiple free models)

        Examples:
          python ai_analyzer.py                              # auto-detect key
          python ai_analyzer.py --provider gemini           # force Gemini
          python ai_analyzer.py --provider groq             # force Groq
          python ai_analyzer.py --top 15 --niche "CSS"      # set niche
          python ai_analyzer.py --size medium               # channel size
          python ai_analyzer.py --from-file results.json    # skip fetching
          python ai_analyzer.py --brief                     # hide scripts
          python ai_analyzer.py --export report.html        # HTML dashboard
          python ai_analyzer.py --schedule 24               # daily auto-run
        """)
    )
    p.add_argument("--provider",    default="auto",  choices=["auto","gemini","groq","openrouter","anthropic"])
    p.add_argument("--top",         type=int, default=20)
    p.add_argument("--niche",       default="")
    p.add_argument("--size",        default="small", choices=["nano","small","medium","large"])
    p.add_argument("--platform",    default="")
    p.add_argument("--from-file",   default="")
    p.add_argument("--brief",       action="store_true")
    p.add_argument("--export",      default="")
    p.add_argument("--output",      default="")
    p.add_argument("--schedule",    type=int, default=0)
    p.add_argument("--no-youtube",  action="store_true")
    p.add_argument("--no-reddit",   action="store_true")
    p.add_argument("--no-github",   action="store_true")
    p.add_argument("--no-devto",    action="store_true")
    p.add_argument("--no-hn",       action="store_true")
    p.add_argument("--no-twitter",  action="store_true")
    args = p.parse_args()

    if args.schedule:
        run_scheduled(args, args.schedule)
    else:
        run(args)


if __name__ == "__main__":
    main()