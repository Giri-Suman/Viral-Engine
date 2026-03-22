"""
╔══════════════════════════════════════════════════════════════╗
║         VIRALITY ENGINE  —  Web UI Backend (Flask)          ║
╚══════════════════════════════════════════════════════════════╝

SETUP:
  pip install flask flask-cors requests beautifulsoup4 colorama google-generativeai

RUN:
  python app.py
  Open: http://localhost:5000
"""

import os, sys, json, time, threading, datetime, traceback, io, csv
from pathlib import Path

# ── Grab the REAL print before anything can patch it ─────────────────────
import builtins as _builtins
_REAL_PRINT = _builtins.print          # frozen forever — never reassigned

from flask import Flask, jsonify, request, send_from_directory, Response
from flask_cors import CORS

# ── Load .env ─────────────────────────────────────────────────────────────
def _load_env():
    for p in [Path(".env"), Path(__file__).parent / ".env"]:
        if p.exists():
            for enc in ["utf-8", "utf-8-sig", "cp1252"]:
                try:
                    text = p.read_text(encoding=enc)
                    break
                except Exception:
                    continue
            else:
                continue
            for line in text.splitlines():
                line = line.strip()
                if line and "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))

_load_env()
sys.path.insert(0, str(Path(__file__).parent))

app = Flask(__name__, static_folder="static", template_folder="static")
CORS(app)

# ── Job store ─────────────────────────────────────────────────────────────
jobs = {}

def new_job(job_id: str):
    jobs[job_id] = {
        "status":     "running",
        "logs":       [],
        "result":     None,
        "error":      None,
        "started_at": datetime.datetime.utcnow().isoformat(),
        "done_at":    None,
    }

def log(job_id: str, msg: str):
    """Append msg to job logs and print to console. NEVER calls builtins.print."""
    if job_id in jobs:
        jobs[job_id]["logs"].append(msg)
    # Use _REAL_PRINT which was captured before any monkey-patching
    _REAL_PRINT(f"[{job_id[:6]}] {msg}")


# ═════════════════════════════════════════════════════════════════════════════
#  ANALYSIS RUNNER
# ═════════════════════════════════════════════════════════════════════════════

def run_analysis(job_id: str, config: dict):
    """Runs in a background thread."""
    try:
        log(job_id, "Starting analysis pipeline…")

        # ── Import engines ────────────────────────────────────────────────
        try:
            import virality_engine as ve
            log(job_id, "virality_engine loaded")
        except ImportError as e:
            raise RuntimeError(f"virality_engine.py not found — place it in the same folder. ({e})")

        try:
            import ai_analyzer as ai
            log(job_id, "ai_analyzer loaded")
        except ImportError as e:
            raise RuntimeError(f"ai_analyzer.py not found — place it in the same folder. ({e})")

        # ── Key validator ─────────────────────────────────────────────────
        VALID_PREFIXES = {
            "gemini":     ["AIza"],
            "groq":       ["gsk_"],
            "openrouter": ["sk-or"],
            "anthropic":  ["sk-ant"],
        }
        # These strings are NOT valid API keys — catch them early
        INVALID_PATTERNS = [
            "gen-lang-client",   # Google project/client ID, not a key
            "YOUR_",             # placeholder from .env.example
            "your_",
            "123456",            # obviously fake
        ]

        def validate_key(key: str, provider: str) -> tuple[bool, str]:
            """Returns (is_valid, reason). Catches wrong values before hitting the API."""
            if not key:
                return False, "empty"
            for bad in INVALID_PATTERNS:
                if bad in key:
                    return False, (
                        f"'{key[:30]}' looks like a project ID or placeholder, not an API key. "
                        f"Gemini keys start with 'AIza' — get yours at aistudio.google.com"
                    )
            if provider in VALID_PREFIXES:
                expected = VALID_PREFIXES[provider]
                if not any(key.startswith(p) for p in expected):
                    return False, (
                        f"Key doesn't match {provider} format. "
                        f"Expected prefix: {expected[0]}... "
                        f"Got: {key[:12]}..."
                    )
            if len(key) < 20:
                return False, f"Key too short ({len(key)} chars) — probably not a valid key"
            return True, "ok"

        # ── Patch API keys ────────────────────────────────────────────────
        # Priority: UI input → .env / env vars → already loaded in ai module
        yt_key      = config.get("youtube_key", "").strip() or os.environ.get("YOUTUBE_API_KEY", "")
        ai_key      = config.get("ai_key", "").strip()
        ai_provider = config.get("provider", "auto").lower()
        ve.YT_KEY   = yt_key

        # If UI key field is empty, pull from environment or ai module
        if not ai_key:
            for _env, _attr, _prov in [
                ("GEMINI_API_KEY",     "GEMINI_KEY",    "gemini"),
                ("GROQ_API_KEY",       "GROQ_KEY",      "groq"),
                ("OPENROUTER_API_KEY", "OPENROUTER_KEY","openrouter"),
                ("ANTHROPIC_API_KEY",  "ANTHROPIC_KEY", "anthropic"),
            ]:
                _k = os.environ.get(_env, "") or getattr(ai, _attr, "")
                if _k:
                    valid, reason = validate_key(_k, _prov)
                    if valid:
                        ai_key = _k
                        if ai_provider == "auto":
                            ai_provider = _prov
                        log(job_id, f"Key loaded from environment: {_prov}")
                        break
                    else:
                        log(job_id, f"WARNING: Skipping invalid key in .env ({_prov}): {reason}")

        # Validate UI-provided key
        if ai_key:
            # Auto-detect provider from key prefix
            if ai_provider == "auto":
                if   ai_key.startswith("AIza"):   ai_provider = "gemini"
                elif ai_key.startswith("gsk_"):   ai_provider = "groq"
                elif ai_key.startswith("sk-or"):  ai_provider = "openrouter"
                elif ai_key.startswith("sk-ant"): ai_provider = "anthropic"
                else:                             ai_provider = "gemini"

            valid, reason = validate_key(ai_key, ai_provider)
            if not valid:
                raise RuntimeError(
                    f"Invalid API key: {reason}\n"
                    f"   For Gemini: go to aistudio.google.com → Get API Key → key starts with AIza..."
                )

            log(job_id, f"Key validated for provider: {ai_provider} ({ai_key[:8]}...)")

            # Push key into both os.environ AND ai module
            env_map = {
                "gemini":     ("GEMINI_API_KEY",     "GEMINI_KEY"),
                "groq":       ("GROQ_API_KEY",        "GROQ_KEY"),
                "openrouter": ("OPENROUTER_API_KEY",  "OPENROUTER_KEY"),
                "anthropic":  ("ANTHROPIC_API_KEY",   "ANTHROPIC_KEY"),
            }
            if ai_provider in env_map:
                env_name, attr_name = env_map[ai_provider]
                os.environ[env_name] = ai_key
                setattr(ai, attr_name, ai_key)
                log(job_id, f"Provider: {ai_provider}  Key: {ai_key[:8]}...{ai_key[-4:]}  ({len(ai_key)} chars)")
        else:
            log(job_id, "WARNING: No AI key found — running math-only mode")

        # ── Build profile ─────────────────────────────────────────────────
        profile = {k: config.get(k, ai.DEFAULT_PROFILE.get(k, ""))
                   for k in ["niche","size","style","audience","goal","platform","avoid"]}

        # ── Step 1: Fetch + math score ────────────────────────────────────
        log(job_id, "Fetching trending content from all sources…")
        disabled = config.get("disabled_sources", [])

        class EngineArgs:
            no_youtube = "youtube"    in disabled or not yt_key
            no_reddit  = "reddit"     in disabled
            no_github  = "github"     in disabled
            no_devto   = "devto"      in disabled
            no_hn      = "hackernews" in disabled
            no_twitter = "twitter"    in disabled
            min_score  = 0
            category   = "all"

        # Patch builtins.print so engine output goes to job logs.
        # patched_print writes DIRECTLY to jobs dict — never calls log() or _REAL_PRINT recursively.
        _job_id_ref = job_id   # capture in closure

        def _patched(* args, **kwargs):
            msg = " ".join(str(a) for a in args).strip()
            if msg and _job_id_ref in jobs:
                jobs[_job_id_ref]["logs"].append(msg)
            # Write to stderr so it still appears in console without touching builtins.print
            import sys as _sys
            _sys.stderr.write(msg + "\n")

        _builtins.print = _patched          # patch
        try:
            result = ve.run_pipeline(EngineArgs())
        finally:
            _builtins.print = _REAL_PRINT   # ALWAYS restore, even on exception

        items = result.get("all", [])
        log(job_id, f"Fetched {len(items)} items from all sources")

        # ── Step 2: AI analysis ───────────────────────────────────────────
        top_n      = max(1, int(config.get("top_n", 20)))
        candidates = items[:top_n]
        skip_ai    = config.get("skip_ai", False)

        if skip_ai:
            log(job_id, "AI skipped — showing math scores only")
            ai_items = candidates
        else:
            log(job_id, f"Sending top {len(candidates)} items to AI ({ai_provider})…")
            try:
                client   = ai.get_client(ai_provider)
                pname    = ai.PROVIDERS.get(client.provider, {}).get("name", client.provider)
                log(job_id, f"AI provider ready: {pname}")
                ai_items = ai.analyze_all(candidates, client, profile, batch_size=5)
                tokens   = getattr(client, "tokens_used", 0)
                log(job_id, f"AI analysis complete — {tokens:,} tokens used")
            except RuntimeError as e:
                log(job_id, f"AI unavailable: {e} — falling back to math scores")
                ai_items = candidates

        # ── Step 3: Build result payload ──────────────────────────────────
        log(job_id, "Building report…")
        meta = {
            "generated_at":    datetime.datetime.utcnow().isoformat() + "Z",
            "provider":        ai_provider,
            "total_items":     len(ai_items),
            "make_now":        sum(1 for i in ai_items if "NOW"  in i.get("ai_verdict", "")),
            "this_week":       sum(1 for i in ai_items if "WEEK" in i.get("ai_verdict", "")),
            "evergreen":       sum(1 for i in ai_items if "EVER" in i.get("ai_verdict", "")),
            "skip":            sum(1 for i in ai_items if "SKIP" in i.get("ai_verdict", "")),
            "high_sub_growth": sum(1 for i in ai_items if i.get("subscriber_potential") == "HIGH"),
            "profile":         profile,
        }

        jobs[job_id]["result"]  = {"meta": meta, "items": ai_items}
        jobs[job_id]["status"]  = "done"
        jobs[job_id]["done_at"] = datetime.datetime.utcnow().isoformat()
        log(job_id, f"Done! {len(ai_items)} items ready")

    except Exception as e:
        # Make sure print is restored if we crash mid-patch
        _builtins.print = _REAL_PRINT
        tb = traceback.format_exc()
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"]  = str(e)
        log(job_id, f"ERROR: {e}")
        log(job_id, tb)


# ═════════════════════════════════════════════════════════════════════════════
#  REST ENDPOINTS
# ═════════════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/keys/check")
def check_keys():
    return jsonify({
        "gemini":     bool(os.environ.get("GEMINI_API_KEY")),
        "groq":       bool(os.environ.get("GROQ_API_KEY")),
        "openrouter": bool(os.environ.get("OPENROUTER_API_KEY")),
        "anthropic":  bool(os.environ.get("ANTHROPIC_API_KEY")),
        "youtube":    bool(os.environ.get("YOUTUBE_API_KEY")),
    })


@app.route("/api/keys/validate", methods=["POST"])
def validate_keys():
    """Validate keys before running — tells user exactly what's wrong."""
    data     = request.json or {}
    ai_key   = data.get("ai_key", "").strip()
    yt_key   = data.get("youtube_key", "").strip()
    provider = data.get("provider", "auto").lower()
    result   = {}

    VALID_PREFIXES = {
        "gemini":     ["AIza"],
        "groq":       ["gsk_"],
        "openrouter": ["sk-or"],
        "anthropic":  ["sk-ant"],
    }
    INVALID_PATTERNS = ["gen-lang-client", "YOUR_", "your_", "placeholder"]

    def check(key, prov):
        if not key:
            return {"status": "empty", "msg": "No key provided"}
        for bad in INVALID_PATTERNS:
            if bad.lower() in key.lower():
                return {
                    "status": "invalid",
                    "msg": f"This looks like a project ID, not an API key. "
                           f"Gemini keys start with 'AIza' — get yours at aistudio.google.com"
                }
        if prov in VALID_PREFIXES:
            if not any(key.startswith(p) for p in VALID_PREFIXES[prov]):
                return {
                    "status": "wrong_format",
                    "msg": f"{prov.title()} keys must start with '{VALID_PREFIXES[prov][0]}'. "
                           f"Your key starts with '{key[:8]}'"
                }
        if len(key) < 20:
            return {"status": "too_short", "msg": f"Key is too short ({len(key)} chars)"}
        return {"status": "ok", "msg": f"Key looks valid ({key[:8]}...)"}

    # Auto-detect provider for AI key
    if ai_key and provider == "auto":
        if   ai_key.startswith("AIza"):   provider = "gemini"
        elif ai_key.startswith("gsk_"):   provider = "groq"
        elif ai_key.startswith("sk-or"):  provider = "openrouter"
        elif ai_key.startswith("sk-ant"): provider = "anthropic"

    result["ai"]      = check(ai_key, provider)
    result["youtube"] = check(yt_key, "youtube") if yt_key else {"status": "empty", "msg": "Optional"}
    result["provider_detected"] = provider
    return jsonify(result)


@app.route("/api/analyze", methods=["POST"])
def start_analysis():
    config = request.json or {}
    job_id = f"job_{int(time.time() * 1000)}"
    new_job(job_id)
    threading.Thread(target=run_analysis, args=(job_id, config), daemon=True).start()
    return jsonify({"job_id": job_id, "status": "running"})


@app.route("/api/job/<job_id>")
def job_status(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    j = jobs[job_id]
    return jsonify({
        "status":     j["status"],
        "logs":       j["logs"],
        "error":      j["error"],
        "started_at": j["started_at"],
        "done_at":    j["done_at"],
        "has_result": j["result"] is not None,
    })


@app.route("/api/job/<job_id>/result")
def job_result(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    if jobs[job_id]["status"] != "done":
        return jsonify({"error": "Not ready yet"}), 400
    return jsonify(jobs[job_id]["result"])


@app.route("/api/job/<job_id>/download/<fmt>")
def download(job_id, fmt):
    if job_id not in jobs or jobs[job_id]["status"] != "done":
        return jsonify({"error": "Results not ready"}), 400

    data    = jobs[job_id]["result"]
    items   = data.get("items", [])
    meta    = data.get("meta", {})
    profile = meta.get("profile", {})
    ts      = datetime.datetime.now().strftime("%Y%m%d_%H%M")

    if fmt == "json":
        content  = json.dumps(data, indent=2, ensure_ascii=False, default=str)
        mimetype = "application/json"
        filename = f"virality_{ts}.json"

    elif fmt == "markdown":
        content  = _build_markdown(items, meta, profile)
        mimetype = "text/markdown"
        filename = f"virality_{ts}.md"

    elif fmt == "html":
        content  = _build_html(items, meta, profile)
        mimetype = "text/html"
        filename = f"virality_{ts}.html"

    elif fmt == "csv":
        content  = _build_csv(items)
        mimetype = "text/csv"
        filename = f"virality_{ts}.csv"

    else:
        return jsonify({"error": "Unknown format"}), 400

    return Response(
        content,
        mimetype=mimetype,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ═════════════════════════════════════════════════════════════════════════════
#  EXPORT BUILDERS
# ═════════════════════════════════════════════════════════════════════════════

def _build_markdown(items, meta, profile):
    now   = meta.get("generated_at", "")[:16].replace("T", " ")
    lines = [
        "# Virality Intelligence Report\n",
        f"*Generated: {now} UTC*\n",
        f"**Niche:** {profile.get('niche','')}  |  "
        f"**Size:** {profile.get('size','')}  |  "
        f"**Platform:** {profile.get('platform','')}\n",
        f"Make Now: {meta.get('make_now',0)}  |  "
        f"This Week: {meta.get('this_week',0)}  |  "
        f"Evergreen: {meta.get('evergreen',0)}  |  "
        f"Total: {meta.get('total_items',0)}\n",
        "---\n",
    ]
    for tier_key, header in [
        ("NOW",  "MAKE NOW"),
        ("WEEK", "MAKE THIS WEEK"),
        ("EVER", "EVERGREEN"),
        ("SKIP", "SKIP"),
    ]:
        tier = [i for i in items if tier_key in i.get("ai_verdict", "")]
        if not tier:
            continue
        lines.append(f"\n## {header}\n")
        for n, item in enumerate(tier[:20], 1):
            scripts = item.get("reel_script") or {}
            rp      = item.get("repurpose") or {}
            score   = item.get("ai_score", item.get("_score", 0))
            fmt     = item.get("ai_best_format", item.get("best_format", ""))
            lines += [
                f"### {n}. {item.get('title','')}",
                f"**Score:** {score:.0f}  |  **Format:** {fmt}  |  "
                f"**Source:** {item.get('source','').upper()}  |  "
                f"**Sub Growth:** {item.get('subscriber_potential','')}",
                "",
            ]
            for field, label in [
                ("why_make_it",       "Why"),
                ("emotional_angle",   "Angle"),
                ("competition_reality","Competition"),
                ("posting_window",    "Window"),
                ("hook",              "Hook"),
                ("thumbnail_text",    "Thumbnail"),
                ("code_to_show",      "Code"),
            ]:
                if item.get(field):
                    lines.append(f"**{label}:** {item[field]}")
            lines.append("")
            for dur in ["30s", "15s", "60s"]:
                if scripts.get(dur):
                    lines += [f"**{dur} Script:**", f"> {scripts[dur]}", ""]
                    break
            struct = item.get("content_structure", [])
            if struct:
                lines.append("**Structure:**")
                for s in struct:
                    lines.append(f"- {s}")
                lines.append("")
            if item.get("caption"):
                lines += ["**Caption:**", item["caption"][:400], ""]
            if item.get("hashtags"):
                lines.append(f"**Tags:** {' '.join(item['hashtags'][:15])}")
            if rp.get("twitter_thread"):
                lines.append(f"**Thread:** \"{rp['twitter_thread']}\"")
            lines += [f"**Source:** {item.get('url','')}", "---", ""]
    return "\n".join(lines)


def _build_csv(items):
    buf    = io.StringIO()
    fields = [
        "title", "source", "ai_score", "ai_verdict", "best_format",
        "subscriber_potential", "posting_window", "hook", "thumbnail_text",
        "code_to_show", "url", "views", "score", "stars",
        "reactions", "points", "comments",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in items:
        row = {f: item.get(f, "") for f in fields}
        row["ai_score"]    = item.get("ai_score", item.get("_score", 0))
        row["best_format"] = item.get("ai_best_format", item.get("best_format", ""))
        writer.writerow(row)
    return buf.getvalue()


def _build_html(items, meta, profile):
    """Build a self-contained HTML report."""
    now      = meta.get("generated_at", "")[:16].replace("T", " ")
    provider = meta.get("provider", "")

    def sc(s):
        if s >= 78: return "#22c55e"
        if s >= 60: return "#eab308"
        return "#ef4444"

    def vbg(v):
        if "NOW"  in v: return "#031a0e"
        if "WEEK" in v: return "#181208"
        if "EVER" in v: return "#071628"
        return "#180808"

    def esc(s):
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")

    cards = ""
    for item in items[:60]:
        score   = item.get("ai_score", item.get("_score", 0))
        verdict = item.get("ai_verdict", item.get("verdict", ""))
        fmt     = item.get("ai_best_format", item.get("best_format", ""))
        src     = item.get("source", "")
        sub_p   = item.get("subscriber_potential", "")
        sub_col = "#22c55e" if sub_p=="HIGH" else "#eab308" if sub_p=="MEDIUM" else "#ef4444"
        scripts = item.get("reel_script") or {}
        rp      = item.get("repurpose") or {}
        struct  = "".join(f"<li>{esc(s)}</li>" for s in (item.get("content_structure") or [])[:4])
        tags    = " ".join(
            ("#" + t if not t.startswith("#") else t)
            for t in (item.get("hashtags") or [])[:12]
        )
        metrics = []
        for k, lbl in [("views","views"),("score","upvotes"),("stars","stars"),
                       ("reactions","reactions"),("points","pts"),("comments","comments")]:
            if item.get(k): metrics.append(f'<span class="metric">{lbl}: {item[k]:,}</span>')
        if item.get("stars_gained_week", 0) > 0:
            metrics.append(f'<span class="metric">+{item["stars_gained_week"]:,} stars/wk</span>')

        script_html = ""
        for dur in ["15s", "30s", "60s"]:
            if scripts.get(dur):
                script_html += (
                    f'<div class="script-block">'
                    f'<div class="script-hdr">{dur} Script</div>'
                    f'<div class="script-body">{esc(scripts[dur])}</div>'
                    f'</div>'
                )

        cards += f"""
        <div class="card" style="border-color:{sc(score)};background:{vbg(verdict)}">
          <div class="card-top">
            <div class="score-ring" style="border-color:{sc(score)};color:{sc(score)}">
              <div class="score-num">{score:.0f}</div>
              <div class="score-lbl">{'AI' if item.get('ai_score') else 'MATH'}</div>
            </div>
            <div class="card-body">
              <div class="card-title">{esc((item.get('title') or '')[:80])}</div>
              <div class="badges">
                <span class="badge b-src">{src.upper()}</span>
                <span class="badge b-fmt">{fmt.upper()}</span>
              </div>
              <div class="verdict" style="color:{sc(score)}">{verdict}</div>
            </div>
          </div>
          <div class="metrics-row">{''.join(metrics[:5])}</div>
          <div class="sub-row">
            Sub growth: <strong style="color:{sub_col}">{sub_p}</strong>
            &nbsp;|&nbsp; {esc(item.get('posting_window',''))}
          </div>
          {'<div class="why">' + esc(item.get("why_make_it","")) + '</div>' if item.get("why_make_it") else ''}
          {'<div class="angle">' + esc(item.get("emotional_angle","")) + '</div>' if item.get("emotional_angle") else ''}
          {'<div class="comp">' + esc(item.get("competition_reality","")) + '</div>' if item.get("competition_reality") else ''}
          {'<div class="skip-r">' + esc(item.get("why_skip_it","")) + '</div>' if item.get("why_skip_it") else ''}
          {'<div class="hook-box"><span class="hook-lbl">HOOK</span><span class="hook-txt">&quot;' + esc(item.get("hook","")) + '&quot;</span></div>' if item.get("hook") else ''}
          {'<div class="thumb-box"><strong>' + esc(item.get("thumbnail_text","")) + '</strong> — ' + esc(item.get("thumbnail_concept","")) + '</div>' if item.get("thumbnail_text") else ''}
          {'<div class="code-box">' + esc(item.get("code_to_show","")) + '</div>' if item.get("code_to_show") else ''}
          {'<ul class="struct">' + struct + '</ul>' if struct else ''}
          {script_html}
          {'<div class="caption-box">' + esc((item.get("caption") or "")[:300]) + '</div>' if item.get("caption") else ''}
          {'<div class="tags-box">' + esc(tags) + '</div>' if tags else ''}
          {'<div class="thread-box">Thread: &quot;' + esc((rp.get("twitter_thread") or "")[:120]) + '&quot;</div>' if rp.get("twitter_thread") else ''}
          {'<a class="src-link" href="' + esc(item.get("url","")) + '" target="_blank">View source &rarr;</a>' if item.get("url") else ''}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Virality Report — {now}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&display=swap');
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#020817;color:#e2e8f0;font-family:'JetBrains Mono',monospace;padding:28px;line-height:1.5}}
h1{{font-size:26px;font-weight:700;background:linear-gradient(135deg,#22c55e,#06b6d4,#f59e0b);
    -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:4px}}
.sub{{color:#475569;font-size:12px;margin-bottom:24px}}
.stats{{display:flex;gap:12px;margin-bottom:28px;flex-wrap:wrap}}
.stat{{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:14px 20px}}
.stat-n{{font-size:28px;font-weight:700;margin-bottom:2px}}
.stat-l{{color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:1px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(540px,1fr));gap:18px}}
.card{{border:1.5px solid;border-radius:16px;padding:22px;transition:transform .15s}}
.card:hover{{transform:translateY(-2px)}}
.card-top{{display:flex;gap:14px;margin-bottom:14px}}
.score-ring{{width:60px;height:60px;border-radius:50%;border:3px solid;
             display:flex;flex-direction:column;align-items:center;justify-content:center;flex-shrink:0}}
.score-num{{font-size:20px;font-weight:700;line-height:1.1}}
.score-lbl{{font-size:9px;opacity:.6}}
.card-body{{flex:1;min-width:0}}
.card-title{{font-size:13px;font-weight:600;color:#f1f5f9;margin-bottom:8px;line-height:1.4}}
.badges{{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:6px}}
.badge{{padding:2px 9px;border-radius:20px;font-size:10px;font-weight:600;
        background:#1e293b;color:#94a3b8;border:1px solid #334155}}
.verdict{{font-size:11px;font-weight:700}}
.metrics-row{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}}
.metric{{background:#0f172a;padding:3px 10px;border-radius:20px;font-size:10px;color:#94a3b8}}
.sub-row{{font-size:11px;color:#64748b;margin-bottom:10px}}
.why{{background:#031a0e;border-left:3px solid #22c55e;padding:7px 11px;
      border-radius:4px;font-size:11px;color:#bbf7d0;margin-bottom:6px}}
.angle{{background:#071628;border-left:3px solid #06b6d4;padding:7px 11px;
        border-radius:4px;font-size:11px;color:#bae6fd;margin-bottom:6px}}
.comp{{background:#181208;border-left:3px solid #f59e0b;padding:7px 11px;
       border-radius:4px;font-size:11px;color:#fde68a;margin-bottom:6px}}
.skip-r{{background:#180808;border-left:3px solid #ef4444;padding:7px 11px;
         border-radius:4px;font-size:11px;color:#fecaca;margin-bottom:6px}}
.hook-box{{background:#0f172a;border:1px solid #7c3aed44;border-radius:8px;
           padding:10px 13px;margin-bottom:8px}}
.hook-lbl{{color:#7c3aed;font-size:9px;font-weight:700;margin-right:8px}}
.hook-txt{{color:#ddd6fe;font-size:13px;font-weight:600}}
.thumb-box{{background:#0f172a;padding:7px 11px;border-radius:6px;
            font-size:11px;color:#fde68a;margin-bottom:6px}}
.code-box{{background:#0a0a14;border:1px solid #1e293b;border-radius:6px;
           padding:7px 11px;font-size:10px;color:#6ee7b7;margin-bottom:6px}}
.struct{{margin:6px 0 6px 16px;color:#94a3b8;font-size:10px}}
.struct li{{margin-bottom:2px}}
.script-block{{background:#0a0f0a;border:1px solid #1a3a1a;border-radius:7px;
               padding:10px;margin-bottom:6px}}
.script-hdr{{color:#22c55e;font-size:9px;font-weight:700;margin-bottom:5px}}
.script-body{{color:#dcfce7;font-size:10px;line-height:1.6}}
.caption-box{{background:#0f0a1a;border-left:2px solid #7c3aed;padding:7px 11px;
              font-size:10px;color:#e9d5ff;margin-bottom:6px;border-radius:4px}}
.tags-box{{color:#38bdf8;font-size:10px;margin-bottom:6px}}
.thread-box{{background:#0a0f1a;border-left:2px solid #38bdf8;padding:7px 11px;
             font-size:10px;color:#bae6fd;margin-bottom:6px;border-radius:4px}}
.src-link{{color:#38bdf8;font-size:10px;text-decoration:none}}
.src-link:hover{{text-decoration:underline}}
</style></head><body>
<h1>Virality Intelligence Report</h1>
<div class="sub">Generated: {now} UTC  ·  Provider: {provider}  ·  {len(items)} items analyzed  ·  Niche: {esc(profile.get('niche',''))}</div>
<div class="stats">
  <div class="stat"><div class="stat-n" style="color:#22c55e">{meta.get('make_now',0)}</div><div class="stat-l">Make Now</div></div>
  <div class="stat"><div class="stat-n" style="color:#eab308">{meta.get('this_week',0)}</div><div class="stat-l">This Week</div></div>
  <div class="stat"><div class="stat-n" style="color:#06b6d4">{meta.get('evergreen',0)}</div><div class="stat-l">Evergreen</div></div>
  <div class="stat"><div class="stat-n" style="color:#a855f7">{meta.get('high_sub_growth',0)}</div><div class="stat-l">High Sub Growth</div></div>
  <div class="stat"><div class="stat-n" style="color:#f8fafc">{meta.get('total_items',0)}</div><div class="stat-l">Total</div></div>
</div>
<div class="grid">{cards}</div>
</body></html>"""


if __name__ == "__main__":
    Path("static").mkdir(exist_ok=True)
    _REAL_PRINT("\n  Virality Engine UI")
    _REAL_PRINT("  Open: http://localhost:5000\n")
    app.run(debug=False, host="0.0.0.0", port=5000, threaded=True)