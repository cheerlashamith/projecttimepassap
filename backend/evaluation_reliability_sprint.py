"""
evaluation_reliability_sprint.py
================================
Phase 5.0.1 Evaluation Reliability Sprint.
Reads the 50 generated topics from content_quality_per_item.jsonl.
Strips previous scores and performs a BLIND re-evaluation with a prompt
that contains NO example numeric values.

Generates score distributions and extracts top/bottom 20 lists for
hooks, titles, thumbnails, and scripts.
"""

import json
import statistics
import time
import os
from datetime import datetime
from src.core.llm_provider import llm_client

REPORT_PATH = "evaluation_reliability_report.md"
INPUT_LOG = "content_quality_per_item.jsonl"
OUTPUT_LOG = "evaluation_reliability_per_item.jsonl"

def score_content_blind(topic, hook, title, thumbnail_desc, script_excerpt, mode):
    prompt = (
        f"You are a critical YouTube content strategist performing a BLIND evaluation.\n"
        f"Score this content strictly on its own merits. Use the full 0-100 scale. Be harsh but fair.\n\n"
        f"MODE: {mode}\n"
        f"TOPIC: {topic}\n"
        f"HOOK: {hook}\n"
        f"TITLE: {title}\n"
        f"THUMBNAIL: {thumbnail_desc}\n"
        f"SCRIPT EXCERPT: {script_excerpt[:300]}\n\n"
        f"Criteria (0-100):\n"
        f"- virality: trend alignment, shareability, emotional charge\n"
        f"- retention: pacing, narrative hooks within the video, payoff delivery\n"
        f"- ctr: thumbnail + title combo click-through potential\n"
        f"- engagement: comments/likes/saves likelihood\n\n"
        f"Provide a 1-sentence strength and 1-sentence weakness.\n"
        f"Output ONLY valid JSON in this exact structure without example numbers:\n"
        f"{{\n"
        f"  \"virality\": <integer 0-100>,\n"
        f"  \"retention\": <integer 0-100>,\n"
        f"  \"ctr\": <integer 0-100>,\n"
        f"  \"engagement\": <integer 0-100>,\n"
        f"  \"strength\": \"...\",\n"
        f"  \"weakness\": \"...\"\n"
        f"}}"
    )
    
    try:
        raw = llm_client.generate(prompt, json_mode=True, timeout_sec=90)
        if raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw.strip())
        
        v = float(data.get("virality", 50))
        r = float(data.get("retention", 50))
        c = float(data.get("ctr", 50))
        e = float(data.get("engagement", 50))
        
        final = (v * 0.30) + (r * 0.40) + (c * 0.20) + (e * 0.10)
        
        return {
            "virality": v, "retention": r, "ctr": c, "engagement": e,
            "final_score": round(final, 2),
            "strength": data.get("strength", ""),
            "weakness": data.get("weakness", ""),
        }
    except Exception as ex:
        print(f"  [scorer] Error: {ex}")
        return {"virality": 50, "retention": 50, "ctr": 50, "engagement": 50, "final_score": 50.0, "strength": "", "weakness": ""}

def write_report(results):
    modes = {"autonomous": [], "single_url": [], "multi_url": []}
    for r in results:
        modes[r["mode"]].append(r)
        
    def get_stats(items):
        if not items: return {}
        finals = [i["scores"]["final_score"] for i in items]
        finals.sort()
        mean = statistics.mean(finals)
        median = statistics.median(finals)
        p50 = finals[int(len(finals)*0.50)]
        p90 = finals[int(len(finals)*0.90)] if len(finals) >= 10 else max(finals)
        p95 = finals[int(len(finals)*0.95)] if len(finals) >= 20 else max(finals)
        stdev = statistics.stdev(finals) if len(finals) > 1 else 0.0
        return {
            "mean": round(mean, 2),
            "median": round(median, 2),
            "p50": round(p50, 2),
            "p90": round(p90, 2),
            "p95": round(p95, 2),
            "stdev": round(stdev, 2),
            "min": min(finals),
            "max": max(finals)
        }

    overall_stats = get_stats(results)
    
    # Ranks
    sorted_res = sorted(results, key=lambda x: x["scores"]["final_score"], reverse=True)
    
    top_20 = sorted_res[:20]
    bottom_20 = sorted_res[-20:]

    lines = []
    lines.append("# evaluation_reliability_report.md")
    lines.append(f"**Sprint:** Phase 5.0.1 Evaluation Reliability Sprint")
    lines.append(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## Overall Score Distribution")
    lines.append(f"- **Mean:** {overall_stats['mean']}")
    lines.append(f"- **Median:** {overall_stats['median']}")
    lines.append(f"- **P50:** {overall_stats['p50']}")
    lines.append(f"- **P90:** {overall_stats['p90']}")
    lines.append(f"- **P95:** {overall_stats['p95']}")
    lines.append(f"- **Std Dev:** {overall_stats['stdev']}")
    lines.append(f"- **Min-Max Spread:** {overall_stats['min']} - {overall_stats['max']}")
    lines.append("")
    
    lines.append("## Mode Ranking Separation")
    lines.append("| Mode | Mean | Median | P90 | Std Dev |")
    lines.append("|------|------|--------|-----|---------|")
    for m in ["autonomous", "single_url", "multi_url"]:
        if modes[m]:
            s = get_stats(modes[m])
            lines.append(f"| {m} | {s['mean']} | {s['median']} | {s['p90']} | {s['stdev']} |")
            
    lines.append("")
    
    def format_item_list(title, items, key_extractor):
        lines.append(f"### {title}")
        lines.append("| Rank | Score | Content |")
        lines.append("|------|-------|---------|")
        for i, item in enumerate(items, 1):
            val = str(key_extractor(item))[:120].replace('\\n', ' ')
            lines.append(f"| {i} | {item['scores']['final_score']:.2f} | {val} |")
        lines.append("")

    format_item_list("Top 20 Hooks", top_20, lambda x: x['best_hook'])
    format_item_list("Bottom 20 Hooks", bottom_20, lambda x: x['best_hook'])
    format_item_list("Top 20 Titles", top_20, lambda x: x['title'])
    format_item_list("Bottom 20 Titles", bottom_20, lambda x: x['title'])
    format_item_list("Top 20 Thumbnails", top_20, lambda x: x['best_thumbnail'])
    format_item_list("Bottom 20 Thumbnails", bottom_20, lambda x: x['best_thumbnail'])
    format_item_list("Top 20 Scripts", top_20, lambda x: x['script'].get('hook', '') + ' ' + x['script'].get('body', ''))
    format_item_list("Bottom 20 Scripts", bottom_20, lambda x: x['script'].get('hook', '') + ' ' + x['script'].get('body', ''))

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
        
def main():
    print("=" * 60)
    print("  Phase 5.0.1 Evaluation Reliability Sprint")
    print("=" * 60)
    
    if not os.path.exists(INPUT_LOG):
        print(f"Error: {INPUT_LOG} not found.")
        return
        
    if os.path.exists(OUTPUT_LOG):
        os.remove(OUTPUT_LOG)
        
    items = []
    with open(INPUT_LOG, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
                
    print(f"Loaded {len(items)} items for blind re-evaluation.")
    
    results = []
    for i, item in enumerate(items):
        t0 = time.time()
        print(f"[{i+1}/{len(items)}] Rescoring: {item['topic'][:50]}")
        script_excerpt = item['script'].get('hook', '') + ' ' + item['script'].get('body', '')
        scores = score_content_blind(
            item['topic'],
            item['best_hook'],
            item['title'],
            str(item['best_thumbnail']),
            script_excerpt,
            item['mode']
        )
        item['scores'] = scores
        results.append(item)
        
        with open(OUTPUT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
            
        print(f"   => Score: {scores['final_score']} | v:{scores['virality']} r:{scores['retention']} c:{scores['ctr']} e:{scores['engagement']} [{round(time.time()-t0, 1)}s]")

    write_report(results)
    print(f"\nDone. Report written to {REPORT_PATH}")

if __name__ == "__main__":
    main()
