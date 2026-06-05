import google.generativeai as genai
import os
import json
from dotenv import load_dotenv

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-1.5-flash"))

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
    response = model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
    return json.loads(response.text)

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
    response = model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
    return json.loads(response.text)
