# Kindle 8 AI E-Ink Canvas (5-Page Flipping Magazine · A-Share Board · Touch Controls · $0 Cloud)

> **Language / 语言**：[🇨🇳 中文](README.md) | 🇺🇸 **English**

Turn an idle **Kindle 8th Generation (2016 Basic / KT3, `600×800`, Firmware `5.16.2.1.1`)** into an **always-fresh, $0 cloud-powered 4-page AI E-Ink magazine & art display** with **local offline caching, direct touchscreen page-flipping, manual/auto offline slideshow, and a built-in phone web remote** — no PC left running required!

---

## 🖼️ Live Rendered Showcase (Updated Automatically in the Cloud)

All 5 images below are **real `600×800` 8-bit grayscale E-Ink PNGs** rendered directly by this project via **2x Headless Chrome Bento rendering + 16-level Floyd-Steinberg dithering** (featuring a dedicated 40px top safe-zone for Kindle's native clock/battery status bar and ink-bleed-free contrast tuning for 167ppi E-Ink):

| P1 · Daily Brief Cover (`deck_1.png`) | P2 · Deep-Dive Extra (`deck_2.png`) | P3 · AI Art Frame (`deck_3.png`) | P4 · AI Literary Clock (`deck_4.png`) | P5 · China A-Share Board (`deck_5.png`) |
| :---: | :---: | :---: | :---: | :---: |
| ![Page 1 Daily Brief](docs/deck_1.png) | ![Page 2 Deep Dive](docs/deck_2.png) | ![Page 3 AI Art Frame](docs/deck_3.png) | ![Page 4 Literary Clock](docs/deck_4.png) | ![Page 5 A-Share Board](docs/deck_5.png) |
| Crisp light-gray weather card + Top 5 AI-curated headlines | AI Trend Radar + 5 extra stories (`#06–#10`) | Free FLUX ink-wash/woodcut art + original AI poem | Editorial serif clock + real-time atmospheric micro-prose | SSE 20-day sparkline + core indices + custom watchlist + AI market note |

<details>
<summary>🎨 Expand: Local AI Photo Studio & 5 Editorial Layout Explorations</summary>

| Photo Studio (`photo_studio.png`) | Swiss Grid (`style_A`) | Vintage NYT (`style_B`) | Oriental Editorial (`style_D`) | Split Noir (`style_E`) |
| :---: | :---: | :---: | :---: | :---: |
| ![Photo Studio](docs/showcase/photo_studio.png) | ![Style A](docs/showcase/style_A_swiss.png) | ![Style B](docs/showcase/style_B_nyt.png) | ![Style D](docs/showcase/style_D_oriental.png) | ![Style E](docs/showcase/style_E_splitnoir.png) |

</details>

---

## ✨ Key Features (v3.0)

* **📖 Multi-Page E-Ink Magazine + 3 Dynamic Serial Columns (1–5 Pages Each)**: Every cloud run renders 5 core pages (Daily Brief, Deep-Dive Extra, AI Art Frame, Literary Clock, China A-Share Board) plus **3 multi-page long-read columns**: (1) **Trending Topic Deep Read** (`deep_*.png`), (2) **GitHub AI Breakout Repo Teardown** (`gh_*.png`), and (3) **AI Commercial Product Analysis & Builder Playbook** (`biz_*.png`). Each column persists its own metadata — **updating automatically when a worthy new topic/repo appears, and preserving the prior edition otherwise**. Kindle batch-caches `deck.txt` offline in seconds.
* **👆 Exclusive Touchscreen Page-Flipper (Zero Home-Screen Bleed)**: Bundles a 36 KB static ARM (`armel` soft-float, Linux 3.0.35 compatible) C helper (`touch_flip`) using Linux `EVIOCGRAB` to capture touchscreen taps exclusively — preventing accidental taps from reaching `lab126_gui` underneath while keeping the physical Power button working normally.
* **⏯ On-Demand Offline Slideshow**: Stays calmly on Page 1 by default until you want a slideshow. Tap the **center of the Kindle screen** (or toggle on the phone remote) to start/pause offline local cycling every 5 minutes (configurable, zero Wi-Fi).
* **📱 Built-in Port 8888 Phone & On-Kindle Web Remote**: Powered by a bundled static ARM `busybox httpd` + pure POSIX CGI with automatic `iptables` port-8888 management. Open `http://<KindleIP>:8888/cgi-bin/config.cgi` from your phone to flip pages, jump directly to pages `1 / 2 / 3 / 4`, toggle slideshow, force cloud sync, or edit settings.
* **☁️ $0 Forever Serverless Stack**: GitHub Actions (hourly daytime `06:00–00:00`, silent night `01:00–05:59` UTC+8) + GitHub Pages hosting + free Open-Meteo weather + free multi-source RSS + free Gemini 2.5 Flash + free Pollinations FLUX.

### 👆 Kindle Touchscreen Gestures

Once you launch **KUAL → AI Canvas → `Start 4-Page Deck (Battery + Touch Flip)`**:

| Gesture | Action |
| :--- | :--- |
| **Tap Right Half** / **Swipe Left** | Next page (`1 → 2 → 3 → 4 → 1`, instant & offline) |
| **Tap Left Half** / **Swipe Right** | Previous page |
| **Tap Center** | Toggle **Offline Auto-Slideshow** ON / OFF (bottom toast feedback) |
| **Tap Top Status Bar Strip** | Safely exit Deck Mode & release touchscreen grab back to normal Kindle UI |

---

## 📚 Step-by-Step Documentation

Follow these 4 guides in order (every real-world pitfall on Kindle 8 FW `5.16.2.1.1` is documented):

1. **[Guide 1: Kindle 8 (FW 5.16.2.1.1) Offline Jailbreak & KUAL Setup](guides/en/01-kindle-jailbreak.md)** ([中文](guides/01-kindle-jailbreak.md))  
   *Covers `armel` soft-float pitfalls, `LanguageBreak` offline jailbreak, `DISABLE_CORE_DUMP` fix, `Universal Hotfix` + `PEKI` KUAL installation, and 40-second hard reset recovery.*
2. **[Guide 2: Installing the 4-Page Deck Plugin, Touch Flipper & Port 8888 Phone Remote](guides/en/02-kindle-web-control.md)** ([中文](guides/02-kindle-web-control.md))  
   *Covers local cache architecture, `touch_flip` (`EVIOCGRAB`) exclusive touch handling, offline slideshow, KUAL menu, static ARM `busybox` web server, and zero-white-screen battery saver.*
3. **[Guide 3: $0 GitHub Cloud Automation — Serverless 4-Page AI Magazine](guides/en/03-github-cloud-auto.md)** ([中文](guides/03-github-cloud-auto.md))  
   *Covers GitHub Actions + GitHub Pages deployment, daytime hourly / night silent scheduling, free Gemini (`AQ.` keys) + free FLUX, automatic ARM `touch_flip` cross-compilation, and self-hosted VPS option.*
4. **[Bonus Guide: Local AI E-Ink Photo Studio (`/studio`)](guides/en/04-ai-photo-studio.md)** ([中文](guides/04-ai-photo-studio.md))  
   *Covers 6 E-Ink dithering/art filters × 6 poster templates, AI vision captioning, 8-style AI photo repaint, one-sentence text-to-art, and batch album conversion.*

---

## ⚡ Project Structure

```text
kindle-ai-canvas/
├── README.md / README.en.md           # Bilingual README & live rendered showcase
├── guides/                            # Chinese step-by-step guides
│   └── en/                            # English step-by-step guides
├── kindle-extension/aicanvas/         # Kindle KUAL extension (copy to extensions/)
│   ├── bin/
│   │   ├── aicanvas.sh                # Sync, local cache, slideshow & web controller
│   │   ├── touch_flip                 # 36KB static armel touchscreen flipper binary
│   │   └── busybox                    # Static ARM BusyBox (with httpd)
│   ├── src/touch_flip.c               # Touchscreen flipper C source (EVIOCGRAB)
│   └── web/cgi-bin/config.cgi         # Port 8888 Phone Web Remote & Config UI
├── generator/                         # Modular AI content & 2x Chrome E-Ink renderer
│   └── scenes/                        # dashboard / news_more / art_frame / literary_clock
├── .github/workflows/
│   ├── update-kindle.yml              # Scheduled cloud 4-page deck generator
│   └── build-kindle-helper.yml        # Automatic Zig armel cross-compiler for touch_flip
├── docs/                              # GitHub Pages output (deck_1~4.png + deck.txt)
├── convert_photo.py                   # CLI & library for photo -> 600×800 E-Ink PNG
├── local_server.py                    # Local LAN server + /studio AI Photo Studio UI
└── deploy_vps.sh                      # One-click self-hosted Linux VPS deployment script
```
