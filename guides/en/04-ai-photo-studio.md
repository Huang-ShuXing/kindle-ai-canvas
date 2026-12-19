# Bonus Guide: Local AI E-Ink Photo Studio (`/studio`)

> **Language / 语言**：[🇨🇳 中文](../04-ai-photo-studio.md) | 🇺🇸 **English** | [🏠 Home](../../README.en.md)

Alongside the cloud 4-page magazine, this project includes a **local visual AI Photo Studio (`/studio`)** that you can open from your PC or phone over Wi-Fi to turn any photo into a museum-grade E-Ink print, cinema still, or AI-repainted monochrome artwork!

<p align="center">
  <img src="../../docs/showcase/photo_studio.png" alt="Kindle AI Photo Studio Preview" width="320" />
</p>

---

## 1. Launch the Local Studio

```powershell
python local_server.py
```

* **On PC**: `http://127.0.0.1:8000/studio`
* **On Phone** (same Wi-Fi — upload straight from your camera roll!): `http://<Your-PC-LAN-IP>:8000/studio`

---

## 2. Studio Features

### 1. 📷 Instant Local E-Ink Photo Grading (Zero API Cost)
Automatically fixes mobile EXIF rotation, crops/scales cleanly to exact `600×800` 8-bit grayscale (`mode='L'`, non-interlaced), applies 16-level Floyd-Steinberg dithering, and gives you:
* **6 E-Ink Master Filters**: Natural Dither · Leica Monochrome · Manga Sketch · Woodcut Print · Vintage Halftone · Ink Wash
* **6 Designer Poster Templates**: Gallery Frame · Widescreen Cinema · Retro Polaroid · Magazine Cover · Full-Bleed Cover · Clean Contain
* **Live Brightness & Contrast Sliders**

### 2. ✨ Dual-Core AI Magic (Click `⚙️` to Save Your Key Locally)
* **✨ AI Vision Captioning**: Upload any photo and pick a literary mood (Wong Kar-wai cinema monologue / Classical Ink Poem / Cyberpunk / Japanese Minimalist / Dry Humor) — free Gemini Vision reads the photo and writes a matching title & subtitle onto the poster.
* **🪄 AI Style Repaint (8 Monochrome Art Styles)**: Transform pets, portraits, or landscapes into Ukiyo-e Woodblock, Ghibli Ink Pen, Cyberpunk Manga, Song Dynasty Ink Wash, Dark Copper Engraving, 1-Bit Pixel Art, Film Noir Poster, or Nordic Woodcut — then freely swap any of the 6 poster templates with zero extra API calls.
* **🎨 One-Sentence Text-to-Art**: Switch to the second tab, type any idea, and generate a framed E-Ink artwork + poem in ~15 seconds.

### 3. 📂 Batch Convert an Entire Photo Album via CLI
```powershell
# Convert a single photo into docs/display.png
python convert_photo.py "photo.jpg" --template cinema --filter leica --title "WINTER FRAGMENTS" --caption "Some moments deserve to be held quietly in ink."

# Batch convert a folder into 600x800 Kindle PNGs
python convert_photo.py "D:\MyTravelAlbum" --template gallery --filter natural
```
