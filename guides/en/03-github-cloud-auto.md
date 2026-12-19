# Guide 3: $0 GitHub Cloud Automation — Serverless 4-Page AI Magazine

> **Language / 语言**：[🇨🇳 中文](../03-github-cloud-auto.md) | 🇺🇸 **English** | [🏠 Home](../../README.en.md)

Using **GitHub Actions (free scheduled compute) + GitHub Pages (free static hosting) + free Gemini 2.5 Flash & Pollinations FLUX**, your Kindle receives a freshly curated **4-page E-Ink magazine every hour during the day** (and sleeps silently overnight) with **zero server cost and your PC completely powered off**.

---

## 1. Automated Cloud Pipeline

```mermaid
flowchart TD
    T["⏰ Hourly Daytime Cron<br/>(06:00–00:00 UTC+8; Silent 01:00–05:59)"] --> F1["Live Weather<br/>(Open-Meteo, free & keyless)"]
    T --> F2["Live Trending News<br/>(Interleaved RSS + Hacker News)"]
    F1 & F2 --> AI["🧠 Free Gemini 2.5 Flash + Free FLUX<br/>10 curated stories + Trend Radar + Ink Art + Micro-Prose"]
    AI --> R["🖼️ 2x Headless Chrome + 16-Level E-Ink Dithering<br/>Outputs deck_1.png ~ deck_4.png + deck.txt"]
    R --> P["☁️ Auto-commit to docs/ & Publish via GitHub Pages"]
    P --> K["📖 Kindle 8 Batch-Caches Locally & Shows Page 1"]
```

### Generated 4-Page Deck Files

| Page | Output Filenames | Rendering Engine & Content |
| :--- | :--- | :--- |
| **Page 1 (Default Cover)** | `deck_1.png`, `dashboard.png`, `display.png` | 2x Chrome Bento layout: 40px top safe-zone + date card + high-contrast light-gray weather card + Top 5 curated headlines + editorial quote |
| **Page 2 (Deep-Dive Extra)** | `deck_2.png`, `news2.png` | 2x Chrome Bento extra: AI Trend Radar keyword card + 5 distinct stories (`#06–#10`) + closing thought |
| **Page 3 (AI Art Frame)** | `deck_3.png`, `art.png` | Free Pollinations FLUX artwork inspired by live weather/time + 16-level Floyd-Steinberg dithering + AI poem (procedural ink-landscape fallback) |
| **Page 4 (Literary Clock)** | `deck_4.png`, `clock.png` | 2x Chrome editorial poster: oversized Georgia serif time + atmosphere tag + AI prose + epigraph |

---

## 2. 4-Step Setup (5 Minutes)

### Step 1: Get a Free Gemini API Key (No Billing Required)
1. Visit **[Google AI Studio](https://aistudio.google.com/apikey)** and click **Create API Key**.
   > 💡 Modern AI Studio keys starting with `AQ.` work natively with `https://generativelanguage.googleapis.com/v1beta`.
2. **Zero-Cost Model Pairing**:
   * **Text / Vision / Clock**: Free `gemini-2.5-flash` (with automatic fallback to `gemini-2.5-flash-lite` and `gemini-2.0-flash`).
   * **Image Generation**: Free, keyless `pollinations` (`flux` → `turbo` automatic retry), avoiding paid image-generation quotas.

### Step 2: Fork or Push to a Public GitHub Repository
1. Fork this repository (or create a public repo named `kindle-ai-canvas` and push).
2. `.gitignore` already excludes `.env` — **never commit your API key**.

### Step 3: Configure Repository Secrets & GitHub Pages
1. Go to **`Settings → Secrets and variables → Actions → New repository secret`** and add:
   | Secret | Value | Required |
   | :--- | :--- | :--- |
   | `AI_API_KEY` | Your Google AI Studio key (`AQ....`) | ✅ Recommended (gracefully falls back to raw feeds if omitted) |
   | `CITY` | Your city name (e.g., `Guangzhou`, `Tokyo`, `San Francisco`) | ✅ Recommended |
   | `SCENE` | `dashboard` (default) or `auto` | Optional |
   | `ART_STYLE` | Custom style prompt for Page 3 AI Art Frame | Optional |

2. **Enable GitHub Pages**:
   Go to **`Settings → Pages`** → Source: **`Deploy from a branch`** → Branch: **`main`**, Folder: **`/docs`** → **Save**.
   Your live URLs will be:
   * Deck Manifest: `https://<username>.github.io/kindle-ai-canvas/deck.txt`
   * Pages 1–4: `https://<username>.github.io/kindle-ai-canvas/deck_1.png` … `deck_4.png`

3. **Run Your First Build**:
   Open **`Actions`** → **`Update Kindle AI Weather & Hot News`** → **`Run workflow`**. In ~45 seconds, all 4 pages go live!

   > 💡 **Bonus Workflow (`Build Kindle ARM Touch Helper`)**: Editing `kindle-extension/aicanvas/src/touch_flip.c` automatically cross-compiles a fresh 36 KB static `armel` binary via `ziglang` and commits it to `kindle-extension/aicanvas/bin/touch_flip` — no local C toolchain required.

### Step 4: Point Kindle to Your Cloud Repo
1. Open Kindle's Port 8888 Web Remote (`http://<KindleIP>:8888/cgi-bin/config.cgi`).
2. Set **Source** = `GitHub Pages`, enter your **GitHub Username** and **Repo Name**, set **Sync Interval** = `60`, and click **Save & Sync 4 Pages Now**.
3. Launch **`Start 4-Page Deck (Battery + Touch Flip)`** in KUAL — you can now shut down your PC!

---

## 3. Customization & Self-Hosting

* **Change Schedule**: Edit the `cron` expression in `.github/workflows/update-kindle.yml` (currently `0 0-16,22,23 * * *` = hourly `06:00–00:00` UTC+8, silent overnight).
* **Self-Hosted Linux VPS**: Run `chmod +x deploy_vps.sh && ./deploy_vps.sh` to install an hourly cron job + static HTTP server automatically.
* **Add a 5th Page in 5 Minutes**:
  1. Create a new scene renderer in `generator/scenes/` returning a `600×800` `PIL.Image`.
  2. Register it in `generator/scenes/__init__.py` (`SCENES`) and `generator/main.py` (`DECK_ORDER`). Push to GitHub — Kindle automatically picks up the extra page via `deck.txt`!
