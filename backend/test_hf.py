import os
import json
import urllib.request
from dotenv import load_dotenv

load_dotenv()
hf_token = os.getenv("HUGGINGFACE_TOKEN")

url = "https://api-inference.huggingface.co/models/meta-llama/Meta-Llama-3-8B-Instruct"
headers = {"Authorization": f"Bearer {hf_token}", "Content-Type": "application/json"}
payload = {
    "inputs": "You are a scriptwriter. Output exactly this JSON: {\"hello\": \"world\"}",
    "parameters": {"max_new_tokens": 100}
}

req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
try:
    with urllib.request.urlopen(req) as response:
        print(response.read().decode())
except Exception as e:
    print(f"HF Error: {e}")
