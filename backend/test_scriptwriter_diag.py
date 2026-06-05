import os, json, time
from groq import Groq
from dotenv import load_dotenv
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

synopsis = {"summary": "AI is transforming jobs in 2025.", "key_hooks": ["automation", "salary impact", "skills gap"]}
style = "engaging"
duration_seconds = 60

prompt = (
    f"You are an expert viral video scriptwriter. "
    f"Create a {style} video script based on this synopsis: {json.dumps(synopsis)} "
    f"The video should be approximately {duration_seconds} seconds long. "
    "Output strictly in JSON format with keys: title_suggestion, seo_tags, video_description, scenes. "
    "Each scene must have: scene_index, start_time_seconds, end_time_seconds, voiceover_script, visual_generation_prompt, subtitle_animation_style."
)

start = time.time()
try:
    r = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        response_format={"type": "json_object"},
        timeout=30.0,
    )
    elapsed = time.time() - start
    raw = r.choices[0].message.content
    result = json.loads(raw)
    scenes = result.get("scenes", [])
    print(f"SUCCESS in {elapsed:.2f}s - scenes: {len(scenes)}")
    if scenes:
        print("First scene keys:", list(scenes[0].keys()))
        print("voiceover:", scenes[0].get("voiceover_script", "")[:100])
        print("image prompt:", scenes[0].get("visual_generation_prompt", "")[:100])
except Exception as e:
    print(f"FAILURE in {time.time()-start:.2f}s - {type(e).__name__}: {e}")
    if "raw" in dir():
        print("Raw output:", raw[:500])
