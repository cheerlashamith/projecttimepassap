import os
import json
import httpx
from typing import Optional
from dotenv import load_dotenv
from src.core.observability import logger

load_dotenv()


class LocalLLMProvider:
    def __init__(self, primary_model: str = "llama3.2:3b", fallback_model: str = "qwen3:8b"):
        self.primary_model = primary_model
        self.fallback_model = fallback_model
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self._groq_client = None

    def _get_groq_client(self):
        if self._groq_client is None and self.groq_api_key:
            try:
                from groq import Groq
                self._groq_client = Groq(api_key=self.groq_api_key)
            except Exception as e:
                logger.warning(f"[LLMProvider] Groq init failed: {e}")
        return self._groq_client

    def _generate_groq(self, prompt: str, json_mode: bool = False, timeout_sec: int = 30) -> Optional[str]:
        client = self._get_groq_client()
        if not client:
            return None
        try:
            kwargs = {
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7,
                "timeout": timeout_sec,
            }
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}

            completion = client.chat.completions.create(**kwargs)
            content = completion.choices[0].message.content
            if content and len(content.strip()) > 5:
                logger.info(f"[LLMProvider] Groq succeeded ({len(content)} chars)")
                return content
            return None
        except Exception as e:
            logger.warning(f"[LLMProvider] Groq failed: {e}")
            return None

    def check_health(self) -> bool:
        try:
            response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=3.0)
            return response.status_code == 200
        except httpx.RequestError:
            return False

    def _generate_gemini(self, prompt: str, json_mode: bool = False, timeout_sec: int = 60) -> Optional[str]:
        if not self.gemini_api_key:
            return None
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent?key={self.gemini_api_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.7,
                    "maxOutputTokens": 8192,
                }
            }
            if json_mode:
                payload["generationConfig"]["responseMimeType"] = "application/json"

            timeout = httpx.Timeout(connect=10.0, read=float(timeout_sec), write=15.0, pool=5.0)
            with httpx.Client(timeout=timeout) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
                text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                if text and len(text.strip()) > 5:
                    logger.info(f"[LLMProvider] Gemini ({len(text)} chars)")
                    return text
                return None
        except Exception as e:
            logger.warning(f"[LLMProvider] Gemini failed: {e}")
            return None

    def _generate_ollama(self, prompt: str, model: str, json_mode: bool = False, timeout_sec: int = 120) -> Optional[str]:
        url = "http://127.0.0.1:11434/api/chat"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"num_predict": 4096, "temperature": 0.7},
            "stream": False
        }
        if json_mode:
            payload["format"] = "json"

        try:
            timeout = httpx.Timeout(connect=5.0, read=float(timeout_sec), write=10.0, pool=5.0)
            with httpx.Client(timeout=timeout) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                result = response.json().get("message", {}).get("content", "")
                if result and len(result.strip()) > 5:
                    return result
                return None
        except Exception as e:
            logger.warning(f"[LLMProvider] Ollama {model}: {e}")
            return None

    def _mock_response(self, json_mode: bool) -> str:
        if json_mode:
            return json.dumps([{"scene_index": 0, "voiceover_script": "Welcome to this video. Let me share something important with you.", "visual_generation_prompt": "Cinematic 9:16 vertical shot with dramatic lighting and vibrant colors.", "subtitle_animation_style": "fade"}])
        return "Welcome to this video. Let me share something important with you."

    def generate(self, prompt: str, use_fallback: bool = False, json_mode: bool = False, timeout_sec: int = 30) -> str:
        groq_result = self._generate_groq(prompt, json_mode=json_mode, timeout_sec=timeout_sec)
        if groq_result:
            return groq_result

        gemini_result = self._generate_gemini(prompt, json_mode=json_mode, timeout_sec=max(timeout_sec, 60))
        if gemini_result:
            return gemini_result

        is_healthy = self.check_health()
        if is_healthy:
            model = self.fallback_model if use_fallback else self.primary_model
            logger.info(f"[LLMProvider] Trying Ollama {model}")
            result = self._generate_ollama(prompt, model, json_mode=json_mode, timeout_sec=120)
            if result:
                return result
            if not use_fallback:
                logger.info("[LLMProvider] Trying Ollama fallback")
                result = self._generate_ollama(prompt, self.fallback_model, json_mode=json_mode, timeout_sec=120)
                if result:
                    return result

        logger.warning("[LLMProvider] All backends failed. Returning mock.")
        return self._mock_response(json_mode)


llm_client = LocalLLMProvider()
