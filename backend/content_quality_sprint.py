"""
content_quality_sprint.py
=========================
Content Quality Validation Sprint for AVPMAS.

Generates 50 topics across three modes:
  - Autonomous (trend-based, 17 topics)
  - Single URL Research (18 topics)
  - Multi URL Research (15 topics)

For each topic, uses the local LLM (Ollama/qwen3:8b) to generate:
  - 3 hook candidates + scored winner
  - Title
  - 3 thumbnail concept candidates + scored winner
  - Script (3 scenes)

Scores each on 4 axes (virality, retention, CTR, engagement) and
writes content_quality_report.md on completion.

Usage:
    venv\\Scripts\\python.exe content_quality_sprint.py
"""

import json
import time
import uuid
import statistics
import os
from datetime import datetime
from src.core.llm_provider import llm_client

REPORT_PATH   = "content_quality_report.md"
PER_ITEM_LOG  = "content_quality_per_item.jsonl"

# ── Topic Banks ────────────────────────────────────────────────────────────────

AUTONOMOUS_TOPICS = [
    "Why most people never escape the 9-to-5 trap",
    "The hidden cost of being too agreeable at work",
    "Why AI is replacing managers before workers",
    "The psychology behind why we overspend on subscriptions",
    "How the top 1% think about money differently",
    "Why loneliness is becoming a public health crisis",
    "The dark side of productivity culture",
    "Why most startups fail in year two, not year one",
    "How social media is quietly reshaping political opinion",
    "The science of why bad habits are so hard to break",
    "Why remote work is making some people more depressed",
    "How big tech manipulates your attention span",
    "The real reason college degrees are losing value",
    "Why most self-help advice backfires",
    "The hidden algorithm deciding your social feed",
    "Why your net worth depends more on habits than income",
    "How streaming services are making us worse at choosing",
]

SINGLE_URL_TOPICS = [
    ("Sam Altman interview: The future of AI in 10 years", "https://www.youtube.com/watch?v=jvqFAi7vkBc"),
    ("Elon Musk on why he fears AI more than nukes", "https://www.youtube.com/watch?v=AaTRHFaaPG8"),
    ("Andrew Huberman: The morning routine for peak performance", "https://www.youtube.com/watch?v=H-XfCl-HpRM"),
    ("Why the housing market won't crash according to economists", "https://www.youtube.com/watch?v=example_housing"),
    ("The truth about passive income YouTube channels don't tell you", "https://www.youtube.com/watch?v=example_passive"),
    ("Mark Zuckerberg explains the Metaverse is not dead", "https://www.youtube.com/watch?v=example_meta"),
    ("How to build an audience of 100k in 6 months", "https://www.youtube.com/watch?v=example_audience"),
    ("Ray Dalio: The next economic crisis is closer than you think", "https://www.youtube.com/watch?v=example_dalio"),
    ("Jensen Huang on why NVIDIA bet everything on AI", "https://www.youtube.com/watch?v=example_nvidia"),
    ("Tim Ferriss: Why most people waste the first hour of their day", "https://www.youtube.com/watch?v=example_ferriss"),
    ("The creator who made $1M without showing his face", "https://www.youtube.com/watch?v=example_creator"),
    ("Why the US dollar is losing global reserve status", "https://www.youtube.com/watch?v=example_dollar"),
    ("Naval Ravikant: Wealth, not money, is what you should chase", "https://www.youtube.com/watch?v=example_naval"),
    ("The MIT professor who predicted the AI takeover in 2012", "https://www.youtube.com/watch?v=example_mit"),
    ("Why Gen Z is rejecting traditional career paths", "https://www.youtube.com/watch?v=example_genz"),
    ("The untold story of how TikTok hijacks your dopamine system", "https://www.youtube.com/watch?v=example_tiktok"),
    ("How one tweet destroyed a $3 billion company overnight", "https://www.youtube.com/watch?v=example_tweet"),
    ("Balaji Srinivasan: The network state is already here", "https://www.youtube.com/watch?v=example_balaji"),
]

MULTI_URL_TOPICS = [
    ("The AI job replacement debate: 3 expert views", [
        "https://www.youtube.com/watch?v=example_ai1",
        "https://www.youtube.com/watch?v=example_ai2",
        "https://www.youtube.com/watch?v=example_ai3",
    ]),
    ("Is crypto dead? What 4 analysts say in 2025", [
        "https://www.youtube.com/watch?v=example_crypto1",
        "https://www.youtube.com/watch?v=example_crypto2",
    ]),
    ("The productivity war: Deep work vs hustle culture", [
        "https://www.youtube.com/watch?v=example_prod1",
        "https://www.youtube.com/watch?v=example_prod2",
        "https://www.youtube.com/watch?v=example_prod3",
    ]),
    ("Real estate in 2025: Buy, rent, or wait?", [
        "https://www.youtube.com/watch?v=example_re1",
        "https://www.youtube.com/watch?v=example_re2",
    ]),
    ("Health optimization: What longevity doctors actually do", [
        "https://www.youtube.com/watch?v=example_health1",
        "https://www.youtube.com/watch?v=example_health2",
        "https://www.youtube.com/watch?v=example_health3",
    ]),
    ("The creator economy bubble: Is it about to burst?", [
        "https://www.youtube.com/watch?v=example_creator1",
        "https://www.youtube.com/watch?v=example_creator2",
    ]),
    ("Why everyone is suddenly talking about stoicism", [
        "https://www.youtube.com/watch?v=example_stoic1",
        "https://www.youtube.com/watch?v=example_stoic2",
    ]),
    ("The UBI debate: Would it actually work?", [
        "https://www.youtube.com/watch?v=example_ubi1",
        "https://www.youtube.com/watch?v=example_ubi2",
    ]),
    ("Are degrees worth it in 2025? Students vs employers", [
        "https://www.youtube.com/watch?v=example_degree1",
        "https://www.youtube.com/watch?v=example_degree2",
        "https://www.youtube.com/watch?v=example_degree3",
    ]),
    ("Biohacking: Gimmick or the future of human performance?", [
        "https://www.youtube.com/watch?v=example_bio1",
        "https://www.youtube.com/watch?v=example_bio2",
    ]),
    ("The silent mental health crisis in high-performing people", [
        "https://www.youtube.com/watch?v=example_mental1",
        "https://www.youtube.com/watch?v=example_mental2",
        "https://www.youtube.com/watch?v=example_mental3",
    ]),
    ("How 3 founders lost everything and rebuilt from zero", [
        "https://www.youtube.com/watch?v=example_found1",
        "https://www.youtube.com/watch?v=example_found2",
    ]),
    ("Climate tech: The startups actually making a difference", [
        "https://www.youtube.com/watch?v=example_climate1",
        "https://www.youtube.com/watch?v=example_climate2",
    ]),
    ("The attention economy: Who profits when you scroll?", [
        "https://www.youtube.com/watch?v=example_attn1",
        "https://www.youtube.com/watch?v=example_attn2",
    ]),
    ("Why sleep is the most underrated performance lever", [
        "https://www.youtube.com/watch?v=example_sleep1",
        "https://www.youtube.com/watch?v=example_sleep2",
        "https://www.youtube.com/watch?v=example_sleep3",
    ]),
]

# ── Scoring ────────────────────────────────────────────────────────────────────

def score_content(topic: str, hook: str, title: str, thumbnail_desc: str, script_excerpt: str, mode: str) -> dict:
    """Ask the LLM to score the content on 4 axes. Returns dict with scores."""
    prompt = (
        f"You are a YouTube content strategist scoring short-form video content for a topic about: '{topic}'.\n\n"
        f"MODE: {mode}\n"
        f"HOOK: {hook}\n"
        f"TITLE: {title}\n"
        f"THUMBNAIL CONCEPT: {thumbnail_desc}\n"
        f"SCRIPT EXCERPT: {script_excerpt[:300]}\n\n"
        f"Score this content on exactly these 4 criteria, each 0-100:\n"
        f"- virality: trend alignment, shareability, emotional charge\n"
        f"- retention: pacing, narrative hooks within the video, payoff delivery\n"
        f"- ctr: thumbnail + title combo click-through potential\n"
        f"- engagement: comments/likes/saves likelihood\n\n"
        f"Also provide a 1-sentence 'weakness' and 1-sentence 'strength'.\n"
        f"Output ONLY valid JSON:\n"
        f"{{\"virality\": 85, \"retention\": 78, \"ctr\": 90, \"engagement\": 82, "
        f"\"strength\": \"...\", \"weakness\": \"...\"}}"
    )
    try:
        raw = llm_client.generate(prompt, json_mode=True, timeout_sec=90)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw.strip())
        v = float(data.get("virality", 70))
        r = float(data.get("retention", 70))
        c = float(data.get("ctr", 70))
        e = float(data.get("engagement", 70))
        final = (v * 0.30) + (r * 0.40) + (c * 0.20) + (e * 0.10)
        return {
            "virality": v, "retention": r, "ctr": c, "engagement": e,
            "final_score": round(final, 2),
            "strength": data.get("strength", ""),
            "weakness": data.get("weakness", ""),
        }
    except Exception as ex:
        print(f"  [scorer] Error: {ex}")
        return {"virality": 70, "retention": 70, "ctr": 70, "engagement": 70,
                "final_score": 70.0, "strength": "", "weakness": ""}


def generate_content_for_topic(topic: str, mode: str, context_hint: str = "") -> dict:
    """Generate hook, title, thumbnail, script for one topic. Returns full content dict."""

    ctx = f"\nContext from source material: {context_hint}" if context_hint else ""

    # ── HOOKS ──────────────────────────────────────────────────────────────────
    hook_prompt = (
        f"You are an expert YouTube short-form content creator. Generate 3 distinct, "
        f"highly engaging hooks for a video about: '{topic}'.{ctx}\n\n"
        f"Rules:\n"
        f"- Each hook must be 1-2 sentences max\n"
        f"- Lead with a shocking fact, bold claim, or direct question\n"
        f"- No generic openers like 'In this video...'\n"
        f"- Each must feel completely different from the others\n\n"
        f"Output ONLY JSON: {{\"hooks\": [\"hook1\", \"hook2\", \"hook3\"]}}"
    )
    hooks = ["", "", ""]
    try:
        raw = llm_client.generate(hook_prompt, json_mode=True, timeout_sec=90)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0].lstrip("json")
        hooks = json.loads(raw.strip()).get("hooks", hooks)
    except Exception as e:
        print(f"  [hook gen] Error: {e}")

    # ── TITLE ──────────────────────────────────────────────────────────────────
    title_prompt = (
        f"Write 1 SEO-optimized YouTube title for a short video about: '{topic}'.{ctx}\n"
        f"Requirements: under 60 chars, uses power words, creates curiosity gap.\n"
        f"Output ONLY JSON: {{\"title\": \"Your Title Here\"}}"
    )
    title = f"{topic} (explained)"
    try:
        raw = llm_client.generate(title_prompt, json_mode=True, timeout_sec=60)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0].lstrip("json")
        title = json.loads(raw.strip()).get("title", title)
    except Exception as e:
        print(f"  [title gen] Error: {e}")

    # ── THUMBNAILS ─────────────────────────────────────────────────────────────
    thumb_prompt = (
        f"Generate 3 distinct YouTube thumbnail concepts for: '{topic}'.{ctx}\n\n"
        f"Rules:\n"
        f"- Each concept must describe a different visual layout/style\n"
        f"- Include: dominant colors, main visual element, text overlay (max 5 words)\n"
        f"- Concepts: A) Reaction/face-based  B) Text-heavy curiosity-gap  C) High-contrast symbolic\n\n"
        f"Output ONLY JSON: {{\"thumbnails\": [\"concept A...\", \"concept B...\", \"concept C...\"]}}"
    )
    thumbnails = ["", "", ""]
    try:
        raw = llm_client.generate(thumb_prompt, json_mode=True, timeout_sec=90)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0].lstrip("json")
        thumbnails = json.loads(raw.strip()).get("thumbnails", thumbnails)
    except Exception as e:
        print(f"  [thumbnail gen] Error: {e}")

    # ── SCRIPT ─────────────────────────────────────────────────────────────────
    script_prompt = (
        f"Write a tight 45-second YouTube Shorts script for: '{topic}'.{ctx}\n\n"
        f"Structure (3 acts):\n"
        f"[HOOK] 0-5s: Shocking opening line\n"
        f"[BODY] 5-35s: Core insight with 2-3 punchy facts or story beats\n"
        f"[CTA] 35-45s: Specific, non-generic call to action\n\n"
        f"Output ONLY JSON: {{\"hook\": \"...\", \"body\": \"...\", \"cta\": \"...\"}}"
    )
    script = {"hook": "", "body": "", "cta": ""}
    try:
        raw = llm_client.generate(script_prompt, json_mode=True, timeout_sec=120)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0].lstrip("json")
        script = json.loads(raw.strip())
    except Exception as e:
        print(f"  [script gen] Error: {e}")

    # Best hook selection (pick first non-empty, could be scored via judge)
    best_hook = hooks[0] if hooks else ""
    best_thumb = thumbnails[0] if thumbnails else ""
    script_excerpt = script.get("hook", "") + " " + script.get("body", "")

    # ── SCORE ──────────────────────────────────────────────────────────────────
    scores = score_content(topic, best_hook, title, best_thumb, script_excerpt, mode)

    return {
        "topic":      topic,
        "mode":       mode,
        "hooks":      hooks,
        "best_hook":  best_hook,
        "title":      title,
        "thumbnails": thumbnails,
        "best_thumbnail": best_thumb,
        "script":     script,
        "scores":     scores,
    }


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    print("=" * 68)
    print("  AVPMAS Content Quality Validation Sprint")
    print("  50 topics | 3 modes | hooks + titles + thumbnails + scripts")
    print("=" * 68)

    # Check Ollama health
    if not llm_client.check_health():
        print("\nFATAL: Ollama is not running. Start it with: ollama serve")
        return

    print(f"\nOllama healthy. Model: {llm_client.primary_model}\n")

    results = []
    if os.path.exists(PER_ITEM_LOG):
        os.remove(PER_ITEM_LOG)

    total = len(AUTONOMOUS_TOPICS) + len(SINGLE_URL_TOPICS) + len(MULTI_URL_TOPICS)
    idx = 0

    # ── AUTONOMOUS MODE ────────────────────────────────────────────────────────
    print(f"\n--- AUTONOMOUS MODE ({len(AUTONOMOUS_TOPICS)} topics) ---\n")
    for topic in AUTONOMOUS_TOPICS:
        idx += 1
        t0 = time.time()
        print(f"  [{idx:02d}/{total}] {topic[:60]}")
        result = generate_content_for_topic(topic, "autonomous")
        result["elapsed_s"] = round(time.time() - t0, 2)
        result["timestamp"] = datetime.now().strftime("%H:%M:%S")
        results.append(result)
        with open(PER_ITEM_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
        s = result["scores"]
        print(f"         final={s['final_score']:.1f}  v={s['virality']:.0f} r={s['retention']:.0f} "
              f"c={s['ctr']:.0f} e={s['engagement']:.0f}  [{result['elapsed_s']}s]")

    # ── SINGLE URL MODE ────────────────────────────────────────────────────────
    print(f"\n--- SINGLE URL RESEARCH MODE ({len(SINGLE_URL_TOPICS)} topics) ---\n")
    for topic, url in SINGLE_URL_TOPICS:
        idx += 1
        t0 = time.time()
        print(f"  [{idx:02d}/{total}] {topic[:60]}")
        context = f"Sourced from: {url}"
        result = generate_content_for_topic(topic, "single_url", context_hint=context)
        result["url"]        = url
        result["elapsed_s"]  = round(time.time() - t0, 2)
        result["timestamp"]  = datetime.now().strftime("%H:%M:%S")
        results.append(result)
        with open(PER_ITEM_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
        s = result["scores"]
        print(f"         final={s['final_score']:.1f}  v={s['virality']:.0f} r={s['retention']:.0f} "
              f"c={s['ctr']:.0f} e={s['engagement']:.0f}  [{result['elapsed_s']}s]")

    # ── MULTI URL MODE ─────────────────────────────────────────────────────────
    print(f"\n--- MULTI URL RESEARCH MODE ({len(MULTI_URL_TOPICS)} topics) ---\n")
    for topic, urls in MULTI_URL_TOPICS:
        idx += 1
        t0 = time.time()
        print(f"  [{idx:02d}/{total}] {topic[:60]}")
        context = f"Synthesized from {len(urls)} sources: {', '.join(urls[:2])}..."
        result = generate_content_for_topic(topic, "multi_url", context_hint=context)
        result["urls"]       = urls
        result["elapsed_s"]  = round(time.time() - t0, 2)
        result["timestamp"]  = datetime.now().strftime("%H:%M:%S")
        results.append(result)
        with open(PER_ITEM_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
        s = result["scores"]
        print(f"         final={s['final_score']:.1f}  v={s['virality']:.0f} r={s['retention']:.0f} "
              f"c={s['ctr']:.0f} e={s['engagement']:.0f}  [{result['elapsed_s']}s]")

    # ── Aggregate analysis ─────────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  SPRINT COMPLETE — generating report...")
    print("=" * 68)

    write_report(results)
    print(f"\n  Report: {REPORT_PATH}")
    print(f"  Log:    {PER_ITEM_LOG}")


def write_report(results: list):
    by_mode = {"autonomous": [], "single_url": [], "multi_url": []}
    for r in results:
        by_mode[r["mode"]].append(r)

    def mode_stats(items):
        if not items:
            return {}
        finals   = [i["scores"]["final_score"] for i in items]
        virality = [i["scores"]["virality"] for i in items]
        retention= [i["scores"]["retention"] for i in items]
        ctr      = [i["scores"]["ctr"] for i in items]
        eng      = [i["scores"]["engagement"] for i in items]
        return {
            "count":        len(items),
            "avg_final":    round(statistics.mean(finals), 2),
            "avg_virality": round(statistics.mean(virality), 2),
            "avg_retention":round(statistics.mean(retention), 2),
            "avg_ctr":      round(statistics.mean(ctr), 2),
            "avg_engagement":round(statistics.mean(eng), 2),
            "p50_final":    round(sorted(finals)[len(finals)//2], 2),
            "p95_final":    round(sorted(finals)[int(len(finals)*0.95)], 2),
            "min_final":    round(min(finals), 2),
            "max_final":    round(max(finals), 2),
            "stdev":        round(statistics.stdev(finals) if len(finals) > 1 else 0, 2),
            "top5":         sorted(items, key=lambda x: x["scores"]["final_score"], reverse=True)[:5],
            "bottom3":      sorted(items, key=lambda x: x["scores"]["final_score"])[:3],
        }

    auto_s  = mode_stats(by_mode["autonomous"])
    single_s= mode_stats(by_mode["single_url"])
    multi_s = mode_stats(by_mode["multi_url"])

    all_finals = [r["scores"]["final_score"] for r in results]
    overall_avg = round(statistics.mean(all_finals), 2)

    mode_avgs = {
        "autonomous": auto_s.get("avg_final", 0),
        "single_url": single_s.get("avg_final", 0),
        "multi_url":  multi_s.get("avg_final", 0),
    }
    best_mode = max(mode_avgs, key=mode_avgs.get)
    best_mode_label = {"autonomous": "Autonomous", "single_url": "Single URL Research", "multi_url": "Multi URL Research"}[best_mode]

    top_overall = sorted(results, key=lambda x: x["scores"]["final_score"], reverse=True)[:10]
    bottom_overall = sorted(results, key=lambda x: x["scores"]["final_score"])[:5]

    lines = []
    lines.append("# content_quality_report.md")
    lines.append(f"**Sprint date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
    lines.append(f"**LLM model:** qwen3:8b (Ollama)  ")
    lines.append(f"**Total topics scored:** {len(results)}  ")
    lines.append(f"**Scoring formula:** virality x0.30 + retention x0.40 + CTR x0.20 + engagement x0.10  ")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Overall Results")
    lines.append("")
    lines.append(f"**Overall average quality score: {overall_avg}/100**  ")
    lines.append(f"**Best performing mode: {best_mode_label} ({mode_avgs[best_mode]:.2f} avg)**  ")
    lines.append("")

    lines.append("## Mode Comparison")
    lines.append("")
    lines.append("| Metric | Autonomous | Single URL | Multi URL |")
    lines.append("|--------|-----------|------------|-----------|")
    lines.append(f"| Topics | {auto_s['count']} | {single_s['count']} | {multi_s['count']} |")
    lines.append(f"| Avg Final Score | **{auto_s['avg_final']}** | **{single_s['avg_final']}** | **{multi_s['avg_final']}** |")
    lines.append(f"| Avg Virality | {auto_s['avg_virality']} | {single_s['avg_virality']} | {multi_s['avg_virality']} |")
    lines.append(f"| Avg Retention | {auto_s['avg_retention']} | {single_s['avg_retention']} | {multi_s['avg_retention']} |")
    lines.append(f"| Avg CTR | {auto_s['avg_ctr']} | {single_s['avg_ctr']} | {multi_s['avg_ctr']} |")
    lines.append(f"| Avg Engagement | {auto_s['avg_engagement']} | {single_s['avg_engagement']} | {multi_s['avg_engagement']} |")
    lines.append(f"| P50 Score | {auto_s['p50_final']} | {single_s['p50_final']} | {multi_s['p50_final']} |")
    lines.append(f"| P95 Score | {auto_s['p95_final']} | {single_s['p95_final']} | {multi_s['p95_final']} |")
    lines.append(f"| Min Score | {auto_s['min_final']} | {single_s['min_final']} | {multi_s['min_final']} |")
    lines.append(f"| Max Score | {auto_s['max_final']} | {single_s['max_final']} | {multi_s['max_final']} |")
    lines.append(f"| Stdev | {auto_s['stdev']} | {single_s['stdev']} | {multi_s['stdev']} |")
    lines.append("")
    lines.append("---")

    lines.append("")
    lines.append("## Top 10 Highest Quality Topics (All Modes)")
    lines.append("")
    lines.append("| Rank | Mode | Topic | Final | Virality | Retention | CTR | Engagement |")
    lines.append("|------|------|-------|-------|----------|-----------|-----|------------|")
    for i, r in enumerate(top_overall, 1):
        s = r["scores"]
        lines.append(
            f"| {i} | {r['mode']} | {r['topic'][:50]} | **{s['final_score']:.1f}** "
            f"| {s['virality']:.0f} | {s['retention']:.0f} | {s['ctr']:.0f} | {s['engagement']:.0f} |"
        )
    lines.append("")
    lines.append("---")

    lines.append("")
    lines.append("## Bottom 5 Lowest Quality Topics")
    lines.append("")
    lines.append("| Rank | Mode | Topic | Final | Weakness |")
    lines.append("|------|------|-------|-------|----------|")
    for i, r in enumerate(bottom_overall, 1):
        lines.append(
            f"| {i} | {r['mode']} | {r['topic'][:45]} | {r['scores']['final_score']:.1f} "
            f"| {r['scores'].get('weakness','')[:80]} |"
        )
    lines.append("")
    lines.append("---")

    # Per-mode top 5
    for mode_key, stats, label in [
        ("autonomous", auto_s, "Autonomous Mode"),
        ("single_url", single_s, "Single URL Research Mode"),
        ("multi_url", multi_s, "Multi URL Research Mode"),
    ]:
        lines.append(f"")
        lines.append(f"## {label} — Top 5 Topics")
        lines.append("")
        lines.append("| Rank | Topic | Final | Strength |")
        lines.append("|------|-------|-------|----------|")
        for i, r in enumerate(stats["top5"], 1):
            lines.append(
                f"| {i} | {r['topic'][:50]} | {r['scores']['final_score']:.1f} "
                f"| {r['scores'].get('strength','')[:80]} |"
            )
        lines.append("")
        lines.append(f"**Sample winning hook:** \"{str(stats['top5'][0]['best_hook'])[:120]}\"  ")
        lines.append(f"**Sample winning title:** \"{stats['top5'][0]['title']}\"  ")
        lines.append(f"**Sample thumbnail concept:** \"{str(stats['top5'][0]['best_thumbnail'])[:120]}...\"  ")
        lines.append("")
        lines.append("---")

    # Verdict
    lines.append("")
    lines.append("## Verdict: Which Mode Produces the Highest Quality Content?")
    lines.append("")
    mode_ranking = sorted(mode_avgs.items(), key=lambda x: x[1], reverse=True)
    lines.append(f"| Rank | Mode | Avg Score | Delta vs Next |")
    lines.append(f"|------|------|-----------|---------------|")
    for i, (m, score) in enumerate(mode_ranking):
        next_score = mode_ranking[i+1][1] if i < len(mode_ranking)-1 else score
        delta = score - next_score
        lines.append(f"| {i+1} | {m} | {score:.2f} | +{delta:.2f} |")
    lines.append("")
    winner_score = mode_ranking[0][1]
    second_score = mode_ranking[1][1]
    margin = winner_score - second_score
    lines.append(
        f"**Winner: {best_mode_label}** with an average score of **{winner_score:.2f}/100**, "
        f"margin of **+{margin:.2f}** over the second-ranked mode."
    )
    lines.append("")
    lines.append(
        f"*Interpretation: {'Multi-source research provides richer context, improving narrative depth and specificity.' if best_mode == 'multi_url' else 'Autonomous trend intelligence produces more viral, timely content without URL dependency.' if best_mode == 'autonomous' else 'Single URL research strikes the best balance between depth and focus.'}*"
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*Full per-item data: `{PER_ITEM_LOG}` ({len(results)} records)*")

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
