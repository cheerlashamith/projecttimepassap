import urllib.request
import json
import time

def main():
    print("Starting video...")
    data = json.dumps({'mode': 'autonomous', 'youtube_urls': [], 'target_duration_seconds': 15, 'script_style': 'energetic'}).encode()
    req = urllib.request.Request('http://127.0.0.1:8000/api/v1/video/start', data=data, headers={'Content-Type': 'application/json'})
    try:
        res = urllib.request.urlopen(req)
        body = json.loads(res.read().decode())
        print(f"Start Response: {body}")
        checkpoint_id = body["checkpoint_id"]
    except Exception as e:
        print(f"Failed to start: {e}")
        return

    print(f"Connecting to SSE for {checkpoint_id}...")
    req_sse = urllib.request.Request(f'http://127.0.0.1:8000/api/v1/video/stream/{checkpoint_id}')
    try:
        with urllib.request.urlopen(req_sse) as response:
            for line in response:
                line = line.decode().strip()
                if line:
                    print(f"SSE: {line}")
    except Exception as e:
        print(f"SSE Error: {e}")

if __name__ == "__main__":
    main()
