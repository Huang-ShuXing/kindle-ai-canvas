# Guide 2: Installing the 4-Page Deck Plugin, Touch Flipper & Port 8888 Phone Remote

> **Language / 语言**：[🇨🇳 中文](../02-kindle-web-control.md) | 🇺🇸 **English** | [🏠 Home](../../README.en.md)

After jailbreaking and installing KUAL, you only need to copy `kindle-extension/aicanvas` to your Kindle once. From then on, Kindle batch-downloads the 4-page AI magazine into local storage on schedule, defaults to Page 1, lets you **tap the screen to flip pages offline**, toggle **offline slideshow**, and control everything from your **phone browser on port 8888**.

---

## 1. Architecture (v3.0): Cloud Sync + Offline Cache + Exclusive Touch Flipper

```mermaid
flowchart LR
    subgraph Cloud["GitHub Pages / Local PC"]
        M["deck.txt manifest"]
        P1["deck_1.png (Daily Brief)"]
        P2["deck_2.png (Deep Dive)"]
        P3["deck_3.png (AI Art Frame)"]
        P4["deck_4.png (Literary Clock)"]
    end

    subgraph Kindle["Kindle 8 (5.16.2.1.1 armel)"]
        K["KUAL Menu: AI Canvas"]
        W["Port 8888 Web Remote (BusyBox httpd + CGI)"]
        T["touch_flip (36KB EVIOCGRAB touch grabber)"]
        S["aicanvas.sh Controller"]
        C["Local cache/ Offline Deck"]
        E["eips -f -g Ghost-Free Full Refresh"]
    end

    Phone["📱 Phone / PC Browser"] -- "Flip / Slideshow / Config" --> W
    W --> S
    K --> S
    T -- "Right=Next / Left=Prev / Center=Slide / Top=Exit" --> S
    Cloud -- "Periodic batch sync (Wi-Fi OFF right after)" --> C
    C -- "Instant offline flip (<0.5s)" --> S --> E
```

---

## 2. Install the Plugin on Kindle

1. Connect Kindle via USB.
2. Copy the entire `kindle-extension/aicanvas` folder into `KindleRoot/extensions/` (do **not** double-nest the folder):
   ```text
   Kindle Root/
   └── extensions/
       └── aicanvas/
           ├── config.xml          ← KUAL manifest (must be 1 level under extensions/)
           ├── menu.json           ← KUAL menu definition
           ├── config.txt          ← Persistent settings file
           ├── cache/              ← Offline cache (auto-populated with deck_1~4.png)
           ├── bin/
           │   ├── aicanvas.sh     ← Main controller script (Unix LF line endings)
           │   ├── touch_flip      ← 36KB static armel exclusive touchscreen flipper
           │   └── busybox         ← Static ARM BusyBox (with httpd)
           └── web/
               ├── index.html
               └── cgi-bin/
                   └── config.cgi  ← Port 8888 Phone Remote & Settings UI
   ```
3. Safely eject and unplug.
4. Open **Library → KUAL → `AI Canvas`**.

---

## 3. KUAL Menu Reference

| Menu Item | What It Does | Best For |
| :--- | :--- | :--- |
| **`Start 4-Page Deck (Battery + Touch Flip)`** | **Recommended!** Batch-downloads all 4 pages to local `cache/`, displays **Page 1**, turns **Wi-Fi OFF** to save battery, and starts exclusive touchscreen page-flipping | Cordless desk display with hands-on flipping |
| **`Start 4-Page Deck (Plugged + Touch Flip)`** | Same 4-page deck + touch flipping while keeping Wi-Fi online | Plugged-in desk frame with always-on phone remote |
| **`Sync 4-Page Deck Now (Cache + Page 1)`** | One-shot sync of all 4 pages + display Page 1 | Quick manual refresh test |
| **`Local Page Controls`** | `Next Page`, `Previous Page`, `Toggle Local Slideshow (ON/OFF)`, or start/stop Touch Flip standalone | Manual fine-grained control |
| **`Stop All (Sync + Touch + Slideshow)`** | Stops background loop, releases touch grab, restores screen saver | Switching back to normal book reading |
| **`Config Portal & Phone Remote (Port 8888)`** | Start/Stop Port 8888 Web Remote, or display Wi-Fi IP, battery, and gesture cheat sheet | Remote page turns & editing settings from phone |
| **`Settings`** | Quick switches for Source (`github` / `local`), Sync Interval (`30 / 60m`), and Slideshow Interval (`3 / 5 / 10m`) | No-typing parameter tweaks |

---

## 4. Touchscreen Gestures & Offline Slideshow

* **Defaults**: `TOUCH_FLIP=1` (**Touch flipping ON by default**), `SLIDESHOW_ENABLED=0` (**Auto-slideshow OFF by default** so it rests calmly on Page 1 after each sync).
* **On-screen gestures**:
  * **Tap Right Half** (or swipe left) → **Next page** (`1 → 2 → 3 → 4 → 1`, offline)
  * **Tap Left Half** (or swipe right) → **Previous page**
  * **Tap Center** → Toggle **Offline Auto-Slideshow** ON / OFF (cycles local cached pages every 5 min with Wi-Fi OFF; shows bottom toast)
  * **Tap Top Status Bar Strip** → Safely exit Deck Mode and release `EVIOCGRAB` back to normal Kindle touch (the physical Power button always works normally too)

---

## 5. Port 8888 Phone Web Remote & Config Portal

1. Make sure Kindle is connected to your Wi-Fi.
2. In KUAL: `AI Canvas → Config Portal & Phone Remote (Port 8888) → Start Web Remote & Open Browser`.
3. On your phone or PC on the same Wi-Fi, open `http://<KindleIP>:8888/cgi-bin/config.cgi` (check `Show Current Status & Gestures` if you don't know the IP):
   * **Top Remote Card**: Shows current page (`1 / 4`), slideshow state, and touch-flip state, with one-tap **`◀ Prev` / `Next ▶`**, direct **`1 / 2 / 3 / 4`** page buttons, **`⏯ Toggle Slideshow`**, **`🔄 Sync 4 Pages Now`**, and **`✋ Toggle Touch Flip`**.
   * **Bottom Settings Card**: Edit source, sync interval, default slideshow toggle & interval, GitHub username/repo, LAN URL, or custom URL.

---

## 6. Engineering Notes & Built-in Kindle 8 Fixes

1. **Zero Home-Screen Bleed (`EVIOCGRAB`)**: `touch_flip` grabs only the touchscreen `/dev/input/event*` exclusively via `EVIOCGRAB`, so taps never leak to `lab126_gui`. It is compiled statically with `zig cc -target arm-linux-musleabi -static` so it runs cleanly on Kindle 8's soft-float `armel` Linux `3.0.35` kernel without `FATAL: kernel too old`.
2. **FAT32 Execution Fix**: `/mnt/us` does not support `+x`, so `aicanvas.sh` copies `busybox` (preserving its exact filename for BusyBox multicall) and `touch_flip` to `/tmp/aicanvas_bin/` with `chmod 755` at runtime.
3. **Firewall Auto-Rule**: Starting the web server inserts an `iptables` ACCEPT rule for TCP port `8888` and removes it cleanly when stopped.
4. **Zero White-Screen / Freeze**: Avoids `stop lab126_gui` and raw `rtcwake -m mem` (both cause freezes/white screens on FW `5.16.2.1.1`), instead keeping system UI intact with `preventScreenSaver 1` and turning Wi-Fi off between syncs.
5. **Logs**: Every sync, detected touch device, and gesture is logged to `extensions/aicanvas/aicanvas.log` (auto-trimmed at 300 lines).
