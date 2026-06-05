import os
import asyncio
import edge_tts
from dotenv import load_dotenv
import sys
import time

if sys.version_info[0] == 3 and sys.version_info[1] >= 8 and sys.platform.startswith('win'):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()
VOICE = os.getenv("TTS_VOICE", "en-US-AriaNeural")


def _gtts_generate(text: str, output_path: str) -> bool:
    for attempt in range(2):
        try:
            from gtts import gTTS
            tts = gTTS(text, lang='en', tld='com')
            tts.save(output_path)
            return True
        except Exception as e:
            print(f"[tts_engine] gTTS attempt {attempt+1} failed: {e}")
            time.sleep(1)
    return False


async def _edge_generate(text: str, output_path: str) -> bool:
    for attempt in range(2):
        try:
            communicate = edge_tts.Communicate(text, VOICE)
            await communicate.save(output_path)
            return os.path.exists(output_path) and os.path.getsize(output_path) > 1024
        except Exception as e:
            print(f"[tts_engine] edge-tts attempt {attempt+1} failed: {e}")
            await asyncio.sleep(1 * (attempt + 1))
    return False


def _silent_fallback(output_path: str):
    try:
        from pydub import AudioSegment
        silence = AudioSegment.silent(duration=4000)
        silence.export(output_path, format="mp3")
    except Exception as e:
        print(f"[tts_engine] Silent fallback failed: {e}")


def generate_audio(text: str, output_path: str):
    if _gtts_generate(text, output_path):
        return
    try:
        asyncio.run(_edge_generate(text, output_path))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_edge_generate(text, output_path))
        loop.close()
    if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
        _silent_fallback(output_path)


async def _batch_generate_all(scripts: list, paths: list):
    tasks = []
    for i, script in enumerate(scripts):
        tasks.append(_edge_generate(script["text"], paths[i]))
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for i, (path, result) in enumerate(zip(paths, results)):
        if not (os.path.exists(path) and os.path.getsize(path) > 1024):
            print(f"[tts_engine] edge-tts failed for scene {i}, using gTTS...")
            _gtts_generate(scripts[i]["text"], path)


def batch_generate_audio(scripts: list) -> list:
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    if not scripts:
        return []
    paths = [f"tmp/avpmas_assets/audio_{i}.mp3" for i in range(len(scripts))]
    print(f"[tts_engine] Generating {len(scripts)} audio files...")
    start = time.time()

    # Phase 1: Try gTTS for all in parallel using threads
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(scripts), 6)) as executor:
        futures = {}
        for i, script in enumerate(scripts):
            futures[executor.submit(_gtts_generate, script["text"], paths[i])] = i
        for future in concurrent.futures.as_completed(futures):
            i = futures[future]
            try:
                success = future.result()
                if not success:
                    print(f"[tts_engine] gTTS failed for scene {i}")
            except Exception as e:
                print(f"[tts_engine] gTTS thread error for scene {i}: {e}")

    # Phase 2: edge-tts fallback for any that failed
    failed_indices = [
        i for i, p in enumerate(paths)
        if not os.path.exists(p) or os.path.getsize(p) == 0
    ]
    if failed_indices:
        print(f"[tts_engine] Falling back to edge-tts for {len(failed_indices)} failed scenes...")
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            tasks = []
            for i in failed_indices:
                tasks.append(_edge_generate(scripts[i]["text"], paths[i]))
            loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
            loop.close()
        except Exception as e:
            print(f"[tts_engine] edge-tts batch failed: {e}")

    # Phase 3: Silent fallback for any still missing
    for i, path in enumerate(paths):
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            print(f"[tts_engine] Scene {i} still missing audio — silent fallback")
            _silent_fallback(path)

    elapsed = time.time() - start
    print(f"[tts_engine] All {len(scripts)} audio files done in {elapsed:.1f}s")
    return paths
