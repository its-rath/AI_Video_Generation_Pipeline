"""
AI Video Generation Pipeline
=============================
Input: A topic (e.g., "5 Amazing Facts About Space")
Output: A YouTube-ready .mp4 video with voiceover, stock visuals, and subtitles.

Pipeline Steps:
  1. Gemini AI generates a video script
  2. Edge TTS converts script to voiceover audio
  3. Pexels API fetches relevant stock video clips
  4. MoviePy combines everything into a final .mp4
"""

import os
import re
import json
import asyncio
import textwrap
import requests
from pathlib import Path
from dotenv import load_dotenv
import google.generativeai as genai
import edge_tts
from moviepy import (
    VideoFileClip, AudioFileClip, TextClip, CompositeVideoClip,
    concatenate_videoclips, ColorClip, ImageClip
)
from PIL import Image, ImageDraw, ImageFont

# ─── CONFIG ────────────────────────────────────────────────────────────────────
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
FPS = 24


# ═══════════════════════════════════════════════════════════════════════════════
# STEP 1: GENERATE SCRIPT WITH GEMINI AI
# ═══════════════════════════════════════════════════════════════════════════════
def generate_script(topic: str) -> dict:
    """
    Uses Google Gemini to generate a video script.
    Returns a dict with 'title', 'scenes' (list of {narration, visual_keyword}),
    'description', and 'tags'.
    """
    print("\n🧠 Step 1: Generating script with Gemini AI...")

    genai.configure(api_key=GEMINI_API_KEY)
    # Using 'gemini-flash-latest' to avoid 2.0 quota limits
    model = genai.GenerativeModel("gemini-flash-latest")

    prompt = f"""You are a YouTube video script writer. Create a short engaging video script about: "{topic}"

Return ONLY valid JSON (no markdown, no code fences) in this exact format:
{{
  "title": "Catchy YouTube title",
  "description": "YouTube video description (2-3 sentences for SEO)",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "scenes": [
    {{
      "narration": "What the voiceover says for this scene (2-3 sentences max)",
      "visual_keyword": "one or two word search term for stock video (e.g., 'ocean waves', 'city night')"
    }}
  ]
}}

Rules:
- Create exactly 5 scenes
- Each narration should be 2-3 sentences, engaging and informative
- visual_keyword should be generic enough to find stock videos on Pexels
- Keep total narration under 60 seconds when read aloud
- Make it sound natural, not robotic
"""

    try:
        response = model.generate_content(prompt)
    except Exception as e:
        print(f"\n❌ Error calling Gemini API: {e}")
        # Check if API key is invalid or quota exceeded
        if "400" in str(e):
            print("   👉 Check your API key in .env file")
        elif "429" in str(e):
            print("   👉 Quota exceeded. Try again later.")
        return None

    if not response.parts:
        print("\n❌ Error: Empty response from Gemini. Possible safety filter trigger.")
        print(f"   Feedback: {response.prompt_feedback}")
        return None

    raw_text = response.text.strip()

    # Clean up response (remove markdown code fences if present)
    raw_text = re.sub(r"```json\s*", "", raw_text)
    raw_text = re.sub(r"```\s*", "", raw_text)

    script_data = json.loads(raw_text)

    print(f"   ✅ Script generated: \"{script_data['title']}\"")
    print(f"   📋 {len(script_data['scenes'])} scenes created")

    # Save script for reference
    with open(OUTPUT_DIR / "script.json", "w", encoding="utf-8") as f:
        json.dump(script_data, f, indent=2, ensure_ascii=False)

    return script_data


# ═══════════════════════════════════════════════════════════════════════════════
# STEP 2: GENERATE VOICEOVER WITH EDGE TTS
# ═══════════════════════════════════════════════════════════════════════════════
async def generate_voiceover_async(script_data: dict) -> list:
    """
    Converts each scene's narration text into an .mp3 audio file using Edge TTS.
    Returns a list of audio file paths.
    """
    print("\n🎙️ Step 2: Generating voiceover with Edge TTS...")

    audio_files = []
    voice = "en-US-ChristopherNeural"  # Natural male voice

    for i, scene in enumerate(script_data["scenes"]):
        audio_path = str(OUTPUT_DIR / f"voiceover_{i}.mp3")

        communicate = edge_tts.Communicate(scene["narration"], voice, rate="+0%")
        await communicate.save(audio_path)

        audio_files.append(audio_path)
        print(f"   ✅ Scene {i+1} voiceover saved")

    print(f"   🎙️ All {len(audio_files)} voiceovers generated!")
    return audio_files


def generate_voiceover(script_data: dict) -> list:
    """Synchronous wrapper for the async TTS function."""
    return asyncio.run(generate_voiceover_async(script_data))


# ═══════════════════════════════════════════════════════════════════════════════
# STEP 3: FETCH STOCK VIDEOS FROM PEXELS
# ═══════════════════════════════════════════════════════════════════════════════
def fetch_stock_videos(script_data: dict) -> list:
    """
    Fetches stock video clips from Pexels for each scene's visual_keyword.
    Downloads them and returns a list of video file paths.
    """
    print("\n🖼️ Step 3: Fetching stock videos from Pexels...")

    video_files = []
    headers = {"Authorization": PEXELS_API_KEY}

    for i, scene in enumerate(script_data["scenes"]):
        keyword = scene["visual_keyword"]
        video_path = str(OUTPUT_DIR / f"stock_{i}.mp4")

        # Search Pexels for videos matching the keyword
        url = f"https://api.pexels.com/videos/search?query={keyword}&per_page=1&size=medium"
        response = requests.get(url, headers=headers)

        if response.status_code == 200:
            data = response.json()
            if data["videos"]:
                # Get the best quality video file (HD preferred)
                video_data = data["videos"][0]["video_files"]
                # Prefer HD quality
                best_file = None
                for vf in video_data:
                    if vf.get("width", 0) >= 1280:
                        best_file = vf
                        break
                if not best_file:
                    best_file = video_data[0]

                # Download the video
                video_url = best_file["link"]
                vid_response = requests.get(video_url)
                with open(video_path, "wb") as f:
                    f.write(vid_response.content)

                video_files.append(video_path)
                print(f"   ✅ Scene {i+1}: Downloaded video for '{keyword}'")
            else:
                print(f"   ⚠️ Scene {i+1}: No video found for '{keyword}', using fallback")
                video_files.append(None)
        else:
            print(f"   ❌ Scene {i+1}: Pexels API error: {response.status_code}")
            video_files.append(None)

    return video_files


# ═══════════════════════════════════════════════════════════════════════════════
# STEP 4: COMBINE INTO FINAL VIDEO WITH MOVIEPY
# ═══════════════════════════════════════════════════════════════════════════════
def create_color_clip(duration: float, color=(30, 30, 60)) -> VideoFileClip:
    """Creates a solid color background clip as fallback."""
    return ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=color, duration=duration)


def create_subtitle_image(text: str, width: int = 1920, height: int = 200) -> str:
    """Creates a subtitle text as an image using Pillow (more reliable than TextClip)."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Use a clean font size
    font_size = 40
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except (OSError, IOError):
        font = ImageFont.load_default()

    # Wrap text
    wrapped = textwrap.fill(text, width=60)

    # Get text bounding box
    bbox = draw.textbbox((0, 0), wrapped, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    # Center text
    x = (width - text_width) // 2
    y = (height - text_height) // 2

    # Draw shadow
    draw.text((x + 2, y + 2), wrapped, font=font, fill=(0, 0, 0, 200))
    # Draw white text
    draw.text((x, y), wrapped, font=font, fill=(255, 255, 255, 255))

    subtitle_path = str(OUTPUT_DIR / "temp_subtitle.png")
    img.save(subtitle_path)
    return subtitle_path


def assemble_video(script_data: dict, audio_files: list, video_files: list) -> str:
    """
    Combines stock videos + voiceover audio + subtitles into the final .mp4.
    Returns the path to the final video.
    """
    print("\n🎬 Step 4: Assembling final video with MoviePy...")

    scene_clips = []

    for i, scene in enumerate(script_data["scenes"]):
        print(f"   🔧 Processing scene {i+1}/{len(script_data['scenes'])}...")

        # Load voiceover audio to get the scene duration
        audio_clip = AudioFileClip(audio_files[i])
        scene_duration = audio_clip.duration


        # Load or create video background
        if video_files[i] and os.path.exists(video_files[i]):
            try:
                bg_clip = VideoFileClip(video_files[i])
                # Resize to fill the frame
                bg_clip = bg_clip.resized(height=VIDEO_HEIGHT)
                if bg_clip.w < VIDEO_WIDTH:
                    bg_clip = bg_clip.resized(width=VIDEO_WIDTH)
                # Crop to exact dimensions
                bg_clip = bg_clip.cropped(
                    x_center=bg_clip.w / 2, y_center=bg_clip.h / 2,
                    width=VIDEO_WIDTH, height=VIDEO_HEIGHT
                )
                # Loop or trim to match audio duration
                if bg_clip.duration < scene_duration:
                    bg_clip = bg_clip.with_effects([
                        __import__('moviepy').video.fx.Loop(duration=scene_duration)
                    ])
                bg_clip = bg_clip.subclipped(0, scene_duration)
            except Exception as e:
                print(f"   ⚠️ Error loading video clip: {e}, using color fallback")
                bg_clip = create_color_clip(scene_duration)
        else:
            bg_clip = create_color_clip(scene_duration)

        # Create subtitle image overlay
        subtitle_path = create_subtitle_image(scene["narration"])
        subtitle_overlay = (
            ImageClip(subtitle_path)
            .with_duration(scene_duration)
            .with_position(("center", VIDEO_HEIGHT - 220))
        )

        # Composite: background video + subtitle text
        scene_clip = CompositeVideoClip(
            [bg_clip, subtitle_overlay],
            size=(VIDEO_WIDTH, VIDEO_HEIGHT)
        )

        # Attach the voiceover audio
        scene_clip = scene_clip.with_audio(audio_clip)
        scene_clip = scene_clip.with_duration(scene_duration)

        scene_clips.append(scene_clip)

    # Concatenate all scenes
    print("   🔗 Joining all scenes together...")
    final_video = concatenate_videoclips(scene_clips, method="compose")

    # Write final output
    output_path = str(OUTPUT_DIR / "final_video.mp4")
    print("   💾 Rendering final video (this may take a minute)...")
    final_video.write_videofile(
        output_path,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        logger="bar"
    )

    print(f"\n   ✅ Final video saved to: {output_path}")
    return output_path


# ═══════════════════════════════════════════════════════════════════════════════
# BONUS: GENERATE THUMBNAIL
# ═══════════════════════════════════════════════════════════════════════════════
def generate_thumbnail(title: str) -> str:
    """Creates a simple but eye-catching thumbnail image."""
    print("\n🎨 Bonus: Generating thumbnail...")

    width, height = 1280, 720
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    # Background gradient (dark blue to purple)
    for y in range(height):
        r = int(20 + (y / height) * 40)
        g = int(10 + (y / height) * 20)
        b = int(80 + (y / height) * 100)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Title text
    font_size = 64
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
        font_small = ImageFont.truetype("arial.ttf", 30)
    except (OSError, IOError):
        font = ImageFont.load_default()
        font_small = font

    # Wrap title
    wrapped_title = textwrap.fill(title, width=25)

    # Draw title with shadow
    bbox = draw.textbbox((0, 0), wrapped_title, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (width - text_w) // 2
    y = (height - text_h) // 2 - 30

    # Shadow
    draw.text((x + 3, y + 3), wrapped_title, font=font, fill=(0, 0, 0))
    # Main text
    draw.text((x, y), wrapped_title, font=font, fill=(255, 255, 255))

    # "AI Generated" badge
    draw.rounded_rectangle(
        [(width - 220, height - 60), (width - 20, height - 20)],
        radius=10, fill=(255, 50, 50)
    )
    draw.text((width - 210, height - 55), "🤖 AI Generated", font=font_small, fill=(255, 255, 255))

    thumb_path = str(OUTPUT_DIR / "thumbnail.png")
    img.save(thumb_path)
    print(f"   ✅ Thumbnail saved to: {thumb_path}")
    return thumb_path


# ═══════════════════════════════════════════════════════════════════════════════
# BONUS: SAVE SEO METADATA
# ═══════════════════════════════════════════════════════════════════════════════
def save_seo_metadata(script_data: dict) -> str:
    """Saves YouTube-ready metadata (title, description, tags)."""
    print("\n📊 Bonus: Saving SEO metadata...")

    metadata = {
        "title": script_data["title"],
        "description": script_data["description"],
        "tags": script_data["tags"],
        "category": "Education",
        "visibility": "public"
    }

    meta_path = str(OUTPUT_DIR / "seo_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"   ✅ SEO metadata saved to: {meta_path}")
    return meta_path


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN PIPELINE
# ═══════════════════════════════════════════════════════════════════════════════
def run_pipeline(topic: str):
    """
    Runs the complete AI Video Generation Pipeline.
    Input: A topic string
    Output: A YouTube-ready .mp4 video in the output/ folder
    """
    print("=" * 60)
    print("🚀 AI VIDEO GENERATION PIPELINE")
    print(f"📌 Topic: {topic}")
    print("=" * 60)

    # Step 1: Generate Script
    script_data = generate_script(topic)
    if not script_data:
        print("\n❌ Pipeline stopped: Script generation failed.")
        return None

    # Step 2: Generate Voiceover
    audio_files = generate_voiceover(script_data)

    # Step 3: Fetch Stock Videos
    video_files = fetch_stock_videos(script_data)

    # Step 4: Assemble Final Video
    final_video_path = assemble_video(script_data, audio_files, video_files)

    # Bonus: Generate Thumbnail
    thumbnail_path = generate_thumbnail(script_data["title"])

    # Bonus: Save SEO Metadata
    seo_path = save_seo_metadata(script_data)

    # ── Summary ──
    print("\n" + "=" * 60)
    print("🎉 PIPELINE COMPLETE!")
    print("=" * 60)
    print(f"   📹 Video:      {final_video_path}")
    print(f"   🖼️ Thumbnail:  {thumbnail_path}")
    print(f"   📋 Script:     {OUTPUT_DIR / 'script.json'}")
    print(f"   📊 SEO:        {seo_path}")
    print("=" * 60)

    return final_video_path


# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # ─── Change this topic to whatever you want! ───
    TOPIC = "5 Mind-Blowing Facts About the Ocean That Will Amaze You"

    run_pipeline(TOPIC)
