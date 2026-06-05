"""
validate_scene_generation.py

Phase 4.5 Validation Test — runs the JSON Reliability Layer against 20 diverse
script samples and measures:
  - valid_json_pct    (passed Pydantic on first or repaired attempt)
  - repaired_json_pct (needed json_repair but succeeded)
  - splitter_pct      (fell back to scene splitter)
  - failed_pct        (complete failures — should be 0 with splitter active)

Target: >=95% valid scenes (valid + repaired + splitter counts as success).
Run: python validate_scene_generation.py
"""
import sys
import os
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core.scene_generator import generate_scenes

TEST_SCRIPTS = [
    # Short punchy hooks + body (30-45s range)
    "Everyone is using AI wrong. Here is why. First, you need to understand that AI is not magic. It is a tool. And like any tool it can be misused. The secret is to treat AI like a research assistant not a replacement. Start small. Automate one task. Measure the result. Then scale.",
    "The biggest lie in productivity: doing more equals achieving more. It does not. Focused depth beats scattered effort every time. Here is how to flip the script: pick one priority each morning. Guard it like your life depends on it. Everything else waits.",
    "Python just got 5x faster and most developers have no idea. The new JIT compiler in Python 3.13 changes everything. Here are three things you can do right now to take advantage of it.",
    "You are being watched right now. Every app on your phone is collecting data. Here is what they know and how to stop it in three simple steps.",
    "The Roman empire fell for one reason most historians ignore. It was not the barbarians. It was not corruption. It was the cost of complexity. As systems grow they require more energy to maintain until they collapse. Sound familiar?",
    # Medium complexity (45-60s)
    "I built a six-figure business from my bedroom using nothing but YouTube and a laptop. No team. No ads. No investors. Here is the exact framework I used and why most people never replicate it. Step one: find a pain that people pay to solve. Step two: become the most trusted face for that pain. Step three: package your knowledge. Step four: let the content sell for you while you sleep.",
    "Sleep is the most underrated performance drug on the planet. While you grind at 2am your competitors who slept eight hours are processing 40 percent more information rebuilding neural connections and waking up ready to outperform you. Here is what optimal sleep actually looks like and the one habit that ruins it for 90 percent of people.",
    "The universe is 93 billion light years across. Our galaxy is just one of two trillion galaxies. And somewhere in all of that the conditions for life exist again and again. Here is what the latest Webb telescope data tells us about where we should be looking.",
    "ChatGPT is about to be replaced. Not by OpenAI. By a startup nobody is talking about yet. Their model scores higher on every benchmark costs 80 percent less and runs locally on your laptop. Here is what you need to know before the rest of the world catches up.",
    "Your morning routine is sabotaging your success and you do not even know it. The problem is not the routine itself. It is the order. Most people start with email which floods their brain with other peoples priorities. Here is the exact sequence used by top performers to protect their most creative hours.",
    # Factual / educational
    "Quantum computers will break every password on earth within the next decade. But there is a solution already being deployed. It is called post-quantum cryptography and it will protect your data without any action required from you. Here is how it works.",
    "The Mediterranean diet reduces heart disease by 30 percent. But most people doing it are doing it wrong. The key is not the olive oil or the fish. It is the social eating. Shared meals reduce cortisol and inflammation in ways that food alone cannot replicate.",
    "Every programming language has a hierarchy. Python rules data science. Rust rules systems. JavaScript rules the web. But there is one language that does all three and most developers have never heard of it: Zig.",
    "Your attention span has not shrunk. The research showing humans now have shorter attention spans than goldfish is completely fabricated. What has changed is your attention selection. You are better than ever at filtering out boring content. So the solution is not shorter videos. It is more compelling ones.",
    "The moon is moving away from earth at 3.8 centimeters per year. In about 600 million years days will be 25 hours long and total solar eclipses will no longer exist. But before that happens the moon plays a critical role in stabilizing our climate that we almost never talk about.",
    # High-energy / motivational
    "Stop waiting for motivation. It is a lie. Motivation follows action not the other way around. The athletes who changed history did not wait to feel like training. They built systems that removed the need for willpower entirely. Here is how to build yours in seven days.",
    "The worst advice ever given: follow your passion. Passion is a result not a starting point. The people who love what they do are not the ones who found their passion. They are the ones who got so good at something that passion followed. Cal Newport was right.",
    "99 percent of startups fail not because of bad ideas but because of bad timing. The market has to be ready. The technology has to exist. And you have to be positioned before the wave breaks. Here is how to identify those windows before everyone else.",
    # Controversial / opinion
    "Remote work is making us lonelier and less creative. I know this is unpopular but the data is clear. Weak ties at the office generate more novel ideas than deep friendships at home. Here is what the research actually shows and what hybrid models get right.",
    "College is no longer worth it for most careers. The credential is still valuable but the learning is not. The gap between what universities teach and what companies need has never been wider. Here is what the top 1 percent of young professionals are doing instead.",
]

def run_validation():
    results = []
    for i, script in enumerate(TEST_SCRIPTS):
        print(f"\n[{i+1:02d}/20] Testing script: '{script[:60]}...'")
        result = generate_scenes(script=script, duration_seconds=45)
        method = result["method"]
        attempt = result["attempt"]
        scenes = result["scene_list"].scenes
        n_scenes = len(scenes)
        success = n_scenes >= 1

        # Scene quality metrics
        total_words = sum(len(s.voiceover_script.split()) for s in scenes)
        total_duration = sum(s.duration() for s in scenes)
        avg_words = total_words / n_scenes if n_scenes > 0 else 0
        avg_dur = total_duration / n_scenes if n_scenes > 0 else 0

        results.append({
            "index": i + 1,
            "method": method,
            "attempt": attempt,
            "n_scenes": n_scenes,
            "total_words": total_words,
            "total_duration": round(total_duration, 1),
            "avg_words_per_scene": round(avg_words, 1),
            "avg_scene_duration": round(avg_dur, 1),
            "success": success,
        })
        status = "PASS" if success else "FAIL"
        print(f"  [{status}] method={method}, attempt={attempt}, scenes={n_scenes}, "
              f"words={total_words}, duration={total_duration:.0f}s, avg_wps={avg_words:.1f}")

    # --- Reliability tallies ---
    total = len(results)
    llm_count      = sum(1 for r in results if r["method"] == "llm")
    repaired_count = sum(1 for r in results if r["method"] == "repaired")
    splitter_count = sum(1 for r in results if r["method"] == "splitter_fallback")
    success_count  = sum(1 for r in results if r["success"])
    failed_count   = total - success_count

    valid_pct    = llm_count / total * 100
    repaired_pct = repaired_count / total * 100
    splitter_pct = splitter_count / total * 100
    failed_pct   = failed_count / total * 100
    overall_pct  = success_count / total * 100

    # --- Quality averages (successful only) ---
    ok = [r for r in results if r["success"]]
    q_scenes  = sum(r["n_scenes"] for r in ok) / len(ok) if ok else 0
    q_dur     = sum(r["total_duration"] for r in ok) / len(ok) if ok else 0
    q_wps     = sum(r["avg_words_per_scene"] for r in ok) / len(ok) if ok else 0
    q_scl     = sum(r["avg_scene_duration"] for r in ok) / len(ok) if ok else 0

    report = (
        "\n=============================================================\n"
        "  SCENE GENERATION RELIABILITY METRICS\n"
        "=============================================================\n"
        f"  Total Scripts Tested:     {total}\n"
        f"  Valid JSON (LLM direct):  {llm_count:2d}  ({valid_pct:.1f}%)\n"
        f"  Repaired JSON:            {repaired_count:2d}  ({repaired_pct:.1f}%)\n"
        f"  Splitter Fallback:        {splitter_count:2d}  ({splitter_pct:.1f}%)\n"
        f"  Unrecoverable Failures:   {failed_count:2d}  ({failed_pct:.1f}%)\n"
        "-------------------------------------------------------------\n"
        f"  Overall Success Rate:     {success_count:2d}/{total} ({overall_pct:.1f}%)\n"
        f"  Target >=95%:             {'PASSED' if overall_pct >= 95 else 'FAILED'}\n"
        f"  Target <=5% failures:     {'PASSED' if failed_pct <= 5 else 'FAILED'}\n"
        "=============================================================\n"
        "  SCENE QUALITY METRICS (successful runs)\n"
        "=============================================================\n"
        f"  Avg Scene Count:          {q_scenes:.1f} scenes\n"
        f"  Avg Total Duration:       {q_dur:.1f}s\n"
        f"  Avg Words per Scene:      {q_wps:.1f} words\n"
        f"  Avg Scene Length:         {q_scl:.1f}s\n"
        "=============================================================\n"
    )
    print(report)

    # Write report file
    report_path = os.path.join(
        "C:\\Users\\shami\\.gemini\\antigravity-ide\\brain\\f2d5c65b-3621-4391-ace0-d59f7a5fe8a2\\artifacts",
        "scene_generation_validation.md"
    )
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Scene Generation Validation Report\n\n")
        f.write("## Reliability Metrics\n\n")
        f.write(f"- **Total Scripts Tested:** {total}\n")
        f.write(f"- **Valid JSON (LLM direct):** {llm_count} ({valid_pct:.1f}%)\n")
        f.write(f"- **Repaired JSON:** {repaired_count} ({repaired_pct:.1f}%)\n")
        f.write(f"- **Splitter Fallback:** {splitter_count} ({splitter_pct:.1f}%)\n")
        f.write(f"- **Unrecoverable Failures:** {failed_count} ({failed_pct:.1f}%)\n")
        f.write(f"\n**Overall Success Rate: {success_count}/{total} ({overall_pct:.1f}%)**  \n")
        f.write(f"**Target >=95%: {'PASSED' if overall_pct >= 95 else 'FAILED'}**  \n")
        f.write(f"**Target <=5% failures: {'PASSED' if failed_pct <= 5 else 'FAILED'}**\n\n")
        f.write("## Scene Quality Metrics (successful runs)\n\n")
        f.write(f"- **Avg Scene Count:** {q_scenes:.1f}\n")
        f.write(f"- **Avg Total Duration:** {q_dur:.1f}s\n")
        f.write(f"- **Avg Words per Scene:** {q_wps:.1f}\n")
        f.write(f"- **Avg Scene Length:** {q_scl:.1f}s\n\n")
        f.write("## Per-Script Results\n\n")
        f.write("| # | Method | Attempt | Scenes | Words | Duration | Avg W/Scene | Avg Len | Pass |\n")
        f.write("|---|--------|---------|--------|-------|----------|-------------|---------|------|\n")
        for r in results:
            f.write(
                f"| {r['index']} | {r['method']} | {r['attempt']} | {r['n_scenes']} | "
                f"{r['total_words']} | {r['total_duration']}s | {r['avg_words_per_scene']} | "
                f"{r['avg_scene_duration']}s | {'PASS' if r['success'] else 'FAIL'} |\n"
            )

    print(f"Report saved to: {report_path}")
    return overall_pct >= 95

if __name__ == "__main__":
    passed = run_validation()
    sys.exit(0 if passed else 1)
