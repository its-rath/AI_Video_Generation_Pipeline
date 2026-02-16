
import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
KEY = os.getenv("GEMINI_API_KEY")

if not KEY:
    print("❌ No API key found!")
else:
    print(f"✅ API Key found: {KEY[:5]}...")
    genai.configure(api_key=KEY)
    try:
        print("🔍 Listing models...")
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"   - {m.name}")
    except Exception as e:
        print(f"❌ Error listing models: {e}")
