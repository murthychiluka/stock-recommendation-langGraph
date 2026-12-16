
import os
import requests
from dotenv import load_dotenv

load_dotenv()

# Read keys from .env
gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
serper_key = os.getenv("SERPER_API_KEY")

# Test Gemini
print("\n--- Testing Gemini API ---")

if not gemini_key:
    print("Gemini key NOT FOUND in environment")
else:
    try:
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent",
            headers={"x-goog-api-key": gemini_key},
            json={
                "contents": [{
                    "parts": [{"text": "Reply with OK"}]
                }]
            },
            timeout=30
        )
        print("HTTP Status:", response.status_code)
        if response.ok:
            print("Gemini API WORKING")
            print(response.json()["candidates"][0]["content"]["parts"][0]["text"])
        else:
            print("Gemini API ERROR:", response.text[:500])
    except Exception as e:
        print("Gemini connection error:", str(e))

# Test Serper
print("\n--- Testing Serper API ---")

if not serper_key:
    print("Serper key NOT FOUND in environment")
else:
    try:
        response = requests.post(
            "https://google.serper.dev/search",
            headers={
                "X-API-KEY": serper_key,
                "Content-Type": "application/json"
            },
            json={"q": "MUTHOOTFIN stock"},
            timeout=30
        )
        print("HTTP Status:", response.status_code)
        if response.ok:
            print("Serper API WORKING")
            print("Search results received:", len(response.json().get("organic", [])))
        else:
            print("Serper API ERROR:", response.text[:500])
    except Exception as e:
        print("Serper connection error:", str(e))
