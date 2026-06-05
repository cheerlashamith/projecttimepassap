import os


def fetch_bgm(mood: str = "lofi") -> str:
    """
    Returns a background music file path.
    Priority:
      1. Pre-existing file in assets/background_music/
      2. Previously cached file in tmp/avpmas_assets/
      3. Generate a silent track locally (instant, no network)
    """
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    
    # 1. Check for real BGM files in assets directory
    assets_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "background_music")
    if os.path.isdir(assets_dir):
        for fname in os.listdir(assets_dir):
            if fname.endswith(('.mp3', '.m4a', '.wav', '.ogg')):
                full_path = os.path.join(assets_dir, fname)
                if os.path.getsize(full_path) > 1024:
                    print(f"[bgm_fetcher] Using local BGM: {full_path}")
                    return full_path
    
    # 2. Check cached BGM
    cached_path = f"tmp/avpmas_assets/bgm_{mood}.m4a"
    if os.path.exists(cached_path) and os.path.getsize(cached_path) > 1024:
        print(f"[bgm_fetcher] Using cached BGM: {cached_path}")
        return cached_path
    
    # 3. Generate a subtle ambient tone locally (instant, no download)
    ambient_path = f"tmp/avpmas_assets/bgm_ambient.mp3"
    try:
        from pydub import AudioSegment
        from pydub.generators import Sine
        
        # Create a subtle ambient drone — sounds more professional than silence
        # Low-frequency sine wave at very low volume
        tone = Sine(220).to_audio_segment(duration=90000)  # 90 seconds, 220Hz
        tone = tone - 35  # Very quiet (-35dB)
        
        # Add a second harmonic for richness
        tone2 = Sine(330).to_audio_segment(duration=90000)
        tone2 = tone2 - 40
        
        ambient = tone.overlay(tone2)
        
        # Fade in and out for polish
        ambient = ambient.fade_in(3000).fade_out(3000)
        ambient.export(ambient_path, format="mp3")
        print(f"[bgm_fetcher] Generated ambient BGM locally: {ambient_path}")
        return ambient_path
    except Exception as e:
        print(f"[bgm_fetcher] Ambient generation failed: {e}")
    
    # 4. Silent fallback (always works)
    silent_path = f"tmp/avpmas_assets/bgm_silent.mp3"
    try:
        from pydub import AudioSegment
        silence = AudioSegment.silent(duration=90000)  # 90 seconds
        silence.export(silent_path, format="mp3")
        print(f"[bgm_fetcher] Generated silent BGM: {silent_path}")
        return silent_path
    except Exception as e:
        print(f"[bgm_fetcher] Silent BGM generation also failed: {e}")
    
    return None
