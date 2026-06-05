import urllib.request
import json
import time

def main():
    print("Starting video pipeline...")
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
    
    hitl_reached = False
    try:
        with urllib.request.urlopen(req_sse) as response:
            for line in response:
                line = line.decode().strip()
                if line.startswith("data: "):
                    data_str = line[6:]
                    data_json = json.loads(data_str)
                    print(f"SSE Status: {data_json['status']}")
                    if data_json["status"] == "hitl_paused":
                        hitl_reached = True
                        break
                    elif data_json["status"] == "failed":
                        print(f"Pipeline failed: {data_json.get('errors')}")
                        return
    except Exception as e:
        print(f"SSE Error: {e}")
        return

    if not hitl_reached:
        print("Never reached hitl_paused")
        return
        
    print("Fetching checkpoint...")
    req_cp = urllib.request.Request(f'http://127.0.0.1:8000/api/v1/video/checkpoint/{checkpoint_id}')
    try:
        res = urllib.request.urlopen(req_cp)
        checkpoint_data = json.loads(res.read().decode())
        scenes = checkpoint_data.get("script_scenes", [])
        print(f"Fetched {len(scenes)} scenes.")
    except Exception as e:
        print(f"Failed to fetch checkpoint: {e}")
        return
        
    print("Resuming video pipeline...")
    resume_payload = json.dumps({'checkpoint_id': checkpoint_id, 'updated_script': scenes}).encode()
    req_resume = urllib.request.Request('http://127.0.0.1:8000/api/v1/video/resume', data=resume_payload, headers={'Content-Type': 'application/json'})
    try:
        res = urllib.request.urlopen(req_resume)
        body = json.loads(res.read().decode())
        print(f"Resume Response: {body}")
    except Exception as e:
        print(f"Failed to resume: {e}")
        return
        
    print(f"Re-connecting to SSE for {checkpoint_id} after resume...")
    req_sse2 = urllib.request.Request(f'http://127.0.0.1:8000/api/v1/video/stream/{checkpoint_id}')
    try:
        with urllib.request.urlopen(req_sse2) as response:
            for line in response:
                line = line.decode().strip()
                if line.startswith("data: "):
                    data_str = line[6:]
                    data_json = json.loads(data_str)
                    print(f"SSE Status: {data_json['status']}")
                    if data_json["status"] == "completed":
                        print("PIPELINE COMPLETED SUCCESSFULLY!")
                        break
                    elif data_json["status"] == "failed":
                        print(f"Pipeline failed: {data_json.get('errors')}")
                        break
    except Exception as e:
        print(f"SSE Error: {e}")

if __name__ == "__main__":
    main()
