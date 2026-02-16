# AI Video Generation Pipeline 🎥

This project is an automated pipeline that takes a **Topic** as input and generates a complete **YouTube-ready video** as output. It uses AI for scripting, voiceover, and stock footage selection.

## 🛠️ Tools Used (Free Tier Only)

| Component | Tool | Why I Chose It |
|-----------|------|----------------|
| **Scripting** | **Google Gemini 1.5 Flash** | Fast, free, and generates structured JSON output perfectly. |
| **Voiceover** | **Edge TTS** | High-quality "Christopher" neural voice, completely free (no API key needed). |
| **Visuals** | **Pexels API** | Best free stock video library with a simple API. |
| **Editing** | **MoviePy + FFmpeg** | Powerful Python library to programmatically edit and combine clips. |

## 🚀 How It Works (4 Steps)

1. **Script Gen**: Gemini creates a 5-scene script with narration and visual keywords.
2. **Audio Gen**: Edge TTS converts each scene's text into an `.mp3` file.
3. **Visual Fetch**: The pipeline searches Pexels for stock videos matching the keywords.
4. **Assembly**: MoviePy combines the video clips + audio + subtitles into a final `.mp4`.

**Bonus Features built:**
- ✅ **Auto-Thumbnail**: Generates a catchy title card using Pillow.
- ✅ **SEO Metadata**: Saves title, description, and tags for YouTube upload.
- ✅ **Subtitles**: Overlays text on the video automatically.

## 💡 Biggest Challenge & Improvement

**The Challenge:**
Syncing the audio duration with video clips was tricky. Step 4 originally failed because I added padding to the video but the audio file was shorter, causing MoviePy to crash when reading past the end of the audio file. I fixed it by matching the video clip duration exactly to the audio duration and handling missing stock videos with a fallback color clip.

**Future Improvements:**
- **Dynamic Transitions**: Add fade-in/out effects between scenes.
- **Background Music**: Mix in a low-volume background track using `CompositeAudioClip`.
- **Better Visual Matching**: Use a more advanced LLM to pick better search keywords for Pexels.
