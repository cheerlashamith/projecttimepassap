import os
import json
import time
from dotenv import load_dotenv

load_dotenv()

# Try Groq first, fall back to Gemini REST
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

_groq_client = None

def _get_groq_client():
    global _groq_client
    if _groq_client is None and GROQ_API_KEY:
        try:
            from groq import Groq
            _groq_client = Groq(api_key=GROQ_API_KEY)
        except Exception as e:
            print(f"[llm_client] Groq init failed: {e}")
    return _groq_client


def _generate_json_groq(prompt: str) -> dict:
    """Fast JSON generation via Groq (Llama 3.1 8B)."""
    client = _get_groq_client()
    if not client:
        return None
    
    max_retries = 2
    for attempt in range(max_retries):
        try:
            completion = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                response_format={"type": "json_object"},
                timeout=30.0,
            )
            return json.loads(completion.choices[0].message.content)
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"[llm_client] Groq failed after {max_retries} attempts: {e}")
                return None
            time.sleep(1)


def _generate_json_gemini(prompt: str) -> dict:
    """Fallback JSON generation via Gemini REST API."""
    if not GEMINI_API_KEY:
        return None
    
    try:
        import httpx
        model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "responseMimeType": "application/json",
                "maxOutputTokens": 4096,
            }
        }
        
        timeout = httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
    except Exception as e:
        print(f"[llm_client] Gemini fallback failed: {e}")
        return None


def generate_json(prompt: str) -> dict:
    """Generate JSON: Groq → Gemini fallback."""
    # Try Groq first (fastest)
    result = _generate_json_groq(prompt)
    if result:
        return result
    
    # Fallback to Gemini
    result = _generate_json_gemini(prompt)
    if result:
        return result
    
    raise Exception("All LLM providers failed for JSON generation")


def extract_synopsis(transcript: str) -> dict:
    prompt = f"""
    You are an AI tasked with analyzing transcripts from MULTIPLE videos. 
    Synthesize this information into one cohesive, original synopsis that does not plagiarize any single source.
    Provide the output in JSON format with two keys:
    - "summary": A brief 2-sentence summary synthesizing the core topic.
    - "key_hooks": A list of 3-5 engaging points drawn from across the sources.
    
    Transcript:
    {transcript[:8000]}
    """
    return generate_json(prompt)

def generate_script(synopsis: dict, style: str, duration_seconds: int) -> dict:
    prompt = f"""
    You are an expert viral video scriptwriter. 
    Create a {style} video script based on this synopsis: {json.dumps(synopsis)}
    The video should be approximately {duration_seconds} seconds long.
    
    Output strictly in JSON format matching this schema:
    {{
        "title_suggestion": "String",
        "seo_tags": ["tag1", "tag2"],
        "video_description": "String",
        "thumbnail_prompt": "String",
        "scenes": [
            {{
                "scene_index": 1,
                "start_time_seconds": 0.0,
                "end_time_seconds": 3.0,
                "voiceover_script": "String",
                "visual_generation_prompt": "String",
                "subtitle_animation_style": "dynamic_pop_yellow"
            }}
        ]
    }}
    """
    return generate_json(prompt)

def generate_autonomous_synopsis() -> dict:
    prompt = """You are an AI viral trend researcher. Brainstorm a completely original, highly engaging, recent viral topic for a short-form video.
    Output strictly in JSON format with two keys:
    - "summary": A brief 2-sentence summary synthesizing the core topic.
    - "key_hooks": A list of 3-5 engaging points drawn from the topic."""
    return generate_json(prompt)
