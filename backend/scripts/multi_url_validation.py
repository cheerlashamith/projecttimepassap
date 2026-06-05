"""
Multi-URL Research Mode Validation Script

Tests three scenarios side-by-side:
  Test A: Research Mode — 1 URL (deep analysis)
  Test B: Research Mode — 5 URLs (aggregated synthesis)
  Test C: Autonomous Mode — no URLs (unchanged)

Uses mocked LLM calls for fast deterministic execution.
Outputs multi_url_validation_report.md with comparison table.
"""
import sys
import os
import json
import time
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.langgraph_builder import build_graph
from src.state_schema import new_state
from src.core.llm_provider import LocalLLMProvider


# ── Deterministic LLM Mock ────────────────────────────────────────────────────

def mock_llm_generate(self, prompt: str, use_fallback: bool = False,
                       json_mode: bool = False, temperature: float = 0.7, **kwargs):
    p = prompt.lower()

    # Research Synthesizer
    if "extract only abstract patterns" in p or "youtube content strategist" in p and "abstract" in p:
        return json.dumps({
            "hook_patterns":            ["Opens with a provocative question", "Leads with a surprising statistic"],
            "title_patterns":           ["Number + Outcome format", "Contrarian headline structure"],
            "storytelling_structures":  ["Problem → Agitation → Solution arc", "Before/After contrast framing"],
            "emotional_triggers":       ["Curiosity gap", "FOMO", "Aspiration"],
            "cta_patterns":             ["Soft CTA mid-video", "Strong CTA in final 10 seconds"],
            "thumbnail_patterns":       ["High-contrast face with text overlay", "Before/after split composition"],
            "pain_points":              ["Wasted time on ineffective tools", "Fear of being left behind by AI"],
            "retention_techniques":     ["Open loops at 30-second marks", "Pattern interrupts every 45 seconds"],
            "recurring_themes":         ["AI productivity", "Creator workflow automation"]
        })

    # Research Judge scoring
    if "score each of the following extracted" in p or "strategic value" in p:
        return json.dumps({
            "scores": {str(i): {"novelty": 78 + i, "emotional_strength": 82, "applicability": 75} for i in range(10)},
            "top_topic": "How AI tools are silently replacing manual creator workflows in 2025",
            "top_hooks": [
                "Opens with a bold claim creators haven't heard yet",
                "Leads with audience's biggest fear before revealing the solution",
                "Uses a curiosity gap that can only be resolved by watching"
            ],
            "judge_confidence": 84
        })

    # Trend Judge
    if "evaluate them based on:" in p and "trend" in p:
        return json.dumps({
            "top_5_ids": [0, 1, 2, 3, 4],
            "scores": {
                "0": {"novelty": 90, "growth": 88, "competition": 35, "fit": 95},
                "1": {"novelty": 82, "growth": 80, "competition": 55, "fit": 88},
            }
        })

    # Hook Judge
    if "youtube retention analyst" in p:
        ids = {}
        # Extract IDs from prompt
        for line in prompt.split("\n"):
            if line.startswith("ID: hook_"):
                hid = line.replace("ID: ", "").strip()
                ids[hid] = 80 + len(ids) * 3
        winning = max(ids, key=ids.get) if ids else "hook_0"
        return json.dumps({"winning_id": winning, "scores": ids})

    # Script Judge
    if "youtube script consultant" in p:
        return json.dumps({
            "winning_id": "script_1",
            "scores": {"script_0": 78, "script_1": 92, "script_2": 81},
            "reasoning": "Script 1 best follows the problem-agitation-solution arc."
        })

    # Thumbnail Judge
    if "thumbnail" in p and ("consultant" in p or "evaluate" in p):
        return json.dumps({
            "winning_id": "thumb_2",
            "scores": {"thumb_0": 70, "thumb_1": 79, "thumb_2": 94, "thumb_3": 65, "thumb_4": 83},
            "reasoning": "Thumb 2 uses high-contrast face with curiosity text overlay."
        })

    # Hook generation
    if "hook" in p and "write a single" in p:
        hooks = [
            "AI just made your editor obsolete — here's what to do next.",
            "You're losing 10 hours a week to tasks AI can do in seconds.",
            "Every top creator is using this tool, and you've never heard of it.",
            "The AI workflow change that doubled my output in 30 days.",
            "Stop editing manually — this one shift changes everything."
        ]
        return hooks[hash(prompt) % 5]

    # Script generation
    if "write a video script" in p:
        return "Here's how AI is quietly transforming the creator economy. First, let's look at what's changing..."

    # Thumbnail generation
    if "generate a highly clickbaity" in p:
        return "Split-frame thumbnail: left side shows stressed creator at desk, right side shows relaxed creator with AI dashboard. Bold red text overlay: 'AI Did This'."

    if json_mode:
        return "{}"
    return "Generic response"


# ── Test Runner ───────────────────────────────────────────────────────────────

def run_test(app, label: str, youtube_urls: list, thread_id: str) -> dict:
    """Runs one pipeline test and returns result metrics."""
    state = new_state(
        mode="AI creator tools",
        youtube_urls=youtube_urls,
        duration=60,
        style="engaging"
    )

    # Inject mock transcripts for Research Mode tests (bypass real HTTP calls)
    if youtube_urls:
        state["transcripts"] = [
            {
                "url": url,
                "video_id": f"mock_{i}",
                "raw_text": (
                    f"Welcome to video {i+1}. Today we're talking about AI automation for creators. "
                    "First, the problem: manual editing takes forever. Here's how AI changes that. "
                    "The key insight is that most creators waste 80% of their time on repetitive tasks. "
                    "AI tools like auto-captioning, smart cuts, and script generators handle this instantly. "
                    "By the end of this video you'll have a complete AI workflow. Let's dive in."
                ) * 10,
                "word_count": 800,
                "status": "success",
                "error": None
            }
            for i, url in enumerate(youtube_urls)
        ]

    start = time.time()
    final = app.invoke(state, config={"configurable": {"thread_id": thread_id}})
    elapsed = time.time() - start

    return {
        "label":                     label,
        "elapsed":                   elapsed,
        "mode":                      "Research" if youtube_urls else "Autonomous",
        "url_count":                 len(youtube_urls),
        "transcripts_ok":            sum(1 for t in final.get("transcripts", []) if t.get("status") == "success"),
        "research_report_keys":      list((final.get("research_report") or {}).keys()),
        "pattern_count":             sum(
            len(v) for v in (final.get("research_report") or {}).values() if isinstance(v, list)
        ),
        "research_score":            final.get("research_score"),
        "research_confidence_score": final.get("research_confidence_score"),
        "synopsis_topic":            (final.get("synopsis_data") or {}).get("topic"),
        "synopsis_hooks":            (final.get("synopsis_data") or {}).get("hooks", []),
        "hook_count":                len(final.get("candidate_hooks", [])),
        "selected_hook":             (final.get("selected_hook") or {}).get("content"),
        "script_count":              len(final.get("candidate_scripts", [])),
        "selected_script":           ((final.get("selected_script") or {}).get("content") or "")[:80],
        "thumbnail_count":           len(final.get("candidate_thumbnails", [])),
        "selected_thumbnail":        ((final.get("selected_thumbnail") or {}).get("content") or "")[:80],
        "error_logs":                final.get("error_logs", []),
    }


def build_report(results: list) -> str:
    lines = ["# AVPMAS V3: Multi-URL Research Mode Validation Report\n"]
    lines.append(f"**Generated:** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}\n")

    # ── Per-test detail ───────────────────────────────────────────────────────
    for r in results:
        lines.append(f"\n## {r['label']}\n")
        lines.append(f"- **Mode:** {r['mode']}")
        lines.append(f"- **URLs supplied:** {r['url_count']}")
        lines.append(f"- **Execution time:** {r['elapsed']:.2f}s")
        lines.append(f"- **Transcripts succeeded:** {r['transcripts_ok']}/{r['url_count']}")
        if r["research_report_keys"]:
            lines.append(f"- **Research report fields:** {', '.join(r['research_report_keys'])}")
            lines.append(f"- **Total patterns extracted:** {r['pattern_count']}")
        lines.append(f"- **Research score:** {r['research_score']}")
        lines.append(f"- **Research confidence score:** {r['research_confidence_score']}")
        lines.append(f"- **Synopsis topic:** {r['synopsis_topic']}")
        if r["synopsis_hooks"]:
            lines.append(f"- **Top hooks from Research Judge:**")
            for h in r["synopsis_hooks"]:
                lines.append(f"  - {h}")
        lines.append(f"- **Hook candidates generated:** {r['hook_count']}")
        lines.append(f"- **Selected hook:** {r['selected_hook']}")
        lines.append(f"- **Script candidates generated:** {r['script_count']}")
        lines.append(f"- **Selected script (truncated):** {r['selected_script']}...")
        lines.append(f"- **Thumbnail candidates generated:** {r['thumbnail_count']}")
        lines.append(f"- **Selected thumbnail (truncated):** {r['selected_thumbnail']}...")
        if r["error_logs"]:
            lines.append(f"- **Errors:** {'; '.join(r['error_logs'])}")

    # ── Comparison table ──────────────────────────────────────────────────────
    lines.append("\n## Comparison Table\n")
    lines.append("| Metric | " + " | ".join(r["label"] for r in results) + " |")
    lines.append("|---|" + "---|" * len(results))

    rows = [
        ("Mode",                      "mode"),
        ("URLs supplied",              "url_count"),
        ("Transcripts OK",             "transcripts_ok"),
        ("Patterns extracted",         "pattern_count"),
        ("Research score",             "research_score"),
        ("Research confidence score",  "research_confidence_score"),
        ("Hook candidates",            "hook_count"),
        ("Script candidates",          "script_count"),
        ("Thumbnail candidates",       "thumbnail_count"),
        ("Execution time (s)",         "elapsed"),
    ]
    for label, key in rows:
        vals = [str(r.get(key, "N/A")) for r in results]
        lines.append(f"| {label} | " + " | ".join(vals) + " |")

    # ── Success criteria ──────────────────────────────────────────────────────
    lines.append("\n## Success Criteria\n")
    all_pass = True

    checks = []
    for r in results:
        if r["mode"] == "Research":
            checks.append((f"{r['label']}: synopsis_data.topic set",
                           bool(r["synopsis_topic"])))
            checks.append((f"{r['label']}: research_confidence_score set",
                           r["research_confidence_score"] is not None))
            if r["url_count"] > 1:
                checks.append((f"{r['label']}: patterns extracted",
                               r["pattern_count"] > 0))
        checks.append((f"{r['label']}: selected_hook set", bool(r["selected_hook"])))
        checks.append((f"{r['label']}: selected_script set", bool(r["selected_script"])))
        checks.append((f"{r['label']}: selected_thumbnail set", bool(r["selected_thumbnail"])))

    for desc, passed in checks:
        icon = "✅" if passed else "❌"
        lines.append(f"- {icon} {desc}")
        if not passed:
            all_pass = False

    lines.append(f"\n**Overall result: {'✅ ALL PASS' if all_pass else '❌ FAILURES DETECTED'}**")
    return "\n".join(lines)


# ── Main ──────────────────────────────────────────────────────────────────────

def run_validation():
    print("Starting Multi-URL Research Mode Validation...\n")

    app = build_graph()
    results = []

    with patch.object(LocalLLMProvider, "generate", mock_llm_generate):

        print("Test A: Research Mode — 1 URL...")
        results.append(run_test(
            app,
            label="Test A: Research Mode (1 URL)",
            youtube_urls=["https://www.youtube.com/watch?v=jNQXAC9IVRw"],
            thread_id="val_1url"
        ))

        print("Test B: Research Mode — 5 URLs...")
        results.append(run_test(
            app,
            label="Test B: Research Mode (5 URLs)",
            youtube_urls=[
                "https://www.youtube.com/watch?v=jNQXAC9IVRw",
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "https://www.youtube.com/watch?v=ScMzIvxBSi4",
                "https://www.youtube.com/watch?v=9bZkp7q19f0",
                "https://www.youtube.com/watch?v=kJQP7kiw5Fk",
            ],
            thread_id="val_5url"
        ))

        print("Test C: Autonomous Mode — no URLs...")
        results.append(run_test(
            app,
            label="Test C: Autonomous Mode",
            youtube_urls=[],
            thread_id="val_auto"
        ))

    report = build_report(results)

    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "multi_url_validation_report.md"
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\nValidation complete. Report saved to:\n{out_path}")
    return results


if __name__ == "__main__":
    run_validation()
