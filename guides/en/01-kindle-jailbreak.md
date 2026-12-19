# Guide 1: Kindle 8 (FW 5.16.2.1.1) Offline Jailbreak & KUAL Setup

> **Language / 语言**：[🇨🇳 中文](../01-kindle-jailbreak.md) | 🇺🇸 **English** | [🏠 Home](../../README.en.md)

> Target Device: **Kindle 8th Generation (2016 Basic, codename KT3, `600 × 800`)**  
> Target Firmware: **`5.14.3` – `5.16.2.1.1`** (`5.16.2.1.1` is the final official firmware for Kindle 8)

---

## 1. Before You Start: Architecture & Package Compatibility

### Soft-Float (`armel`) vs. Hard-Float (`armhf` / `khf`)
Amazon switched Kindle Linux ABI starting at firmware `5.16.3`:

| Firmware Range | Architecture | Correct Package Choice |
| :--- | :--- | :--- |
| **`≤ 5.16.2.1.1` (Kindle 8)** | Soft-float (`armel`) | Standard builds (`mrinstaller-1.7.N`, KOReader `kindlepw2`, `PEKI`) |
| `≥ 5.16.3` | Hard-float (`armhf` / `khf`) | ❌ **NEVER install `khf` / `kindlehf` packages** on `5.16.2.1.1` — they crash silently with empty logs! |

### Choosing a Jailbreak Method
* **No active Amazon Store account / offline setup** → Use **`LanguageBreak`** (100% offline, covered below).
* **Active US/JP Amazon account with Store access** → You can use [WinterBreak](https://kindlemodding.org/jailbreaking/WinterBreak/) (no factory reset required).

### Checklist & Downloads
* Charge Kindle above **80%** and enable **Airplane Mode**.
* Use a **data-capable Micro-USB cable** plugged directly into your PC's native USB port (avoid USB hubs).
* Back up any important books from `documents/` (`LanguageBreak` factory-resets the device).
* Download:
  1. [LanguageBreak](https://kindlemodding.org/jailbreaking/LanguageBreak/): `LanguageBreak.tar.gz`
  2. [Universal Hotfix](https://github.com/KindleModding/Hotfix/releases/latest): `Update_hotfix_universal.bin`
  3. [PEKI](https://github.com/KindleTweaks/PEKI/releases): `PEKI.zip` (contains `KUAL.sh` and `KUAL.jar`)

---

## 2. Step-by-Step: LanguageBreak Offline Jailbreak

### Prep on Your PC
1. Extract `LanguageBreak.tar.gz` completely (on Windows, extract `.tar.gz` → `.tar` → folder).
2. Enable **"Hidden items"** and **"File name extensions"** in File Explorer.
3. Inside the extracted `LanguageBreak` folder (where `.demo`, `documents`, `jb`, `patchedUks.sqsh` live), create **two completely empty, extensionless files** (no `.txt`!):
   * `DISABLE_CORE_DUMP`
   * `DISABLE_CORE_DUMP_ALERT`
   > 💡 Prevents endless `Collecting debug info / Generating Core Dumpfile` popups during Demo Mode.
4. Select **all items inside** `LanguageBreak` (not the outer folder) and press **`Ctrl+C`** so they are ready in your clipboard.

### Phase 1: Enter Demo Mode
1. On Kindle: `Settings → Device Options → Reset`.
2. Choose `English` on setup; skip Wi-Fi (**stay completely offline**).
3. On Home screen, type **`;enter_demo`** in the search bar and press Enter → hold Power and tap **Restart**.
4. Step through the Demo wizard: skip Wi-Fi → enter dummy store info → skip searching for demo content → pick **Standard** → tap **Done** on `Sideload Content`.
5. Exit the demo lock screen using the **secret gesture**:
   > ⚠️ **Gesture Tip**: **Tap the bottom-right corner with two fingers (1–2 cm apart) and lift immediately → then swipe straight horizontally from right to left with ONE finger.**  
   > Do not drag with two fingers or swipe diagonally, or you will trigger debug log popups.

### Phase 2: First Copy of Jailbreak Files
1. On Home screen, search **`;demo`** → tap **`Sideload Content`**.
2. Connect USB, open the Kindle root drive, and press **`Ctrl+V`** (merge/replace all).
3. Safely eject and unplug.
   > ⚠️ If an `Application Error` popup appears, tap `Close`. If the screen freezes white, hold Power for 15 seconds to reboot → do the secret gesture → search `;demo` and jump straight to **Phase 3**.

### Phase 3: Trigger `Resell Device` + 3-Second Re-Copy Window
1. Hold the USB plug ready right at the Kindle port with `Ctrl+C` still in your clipboard.
2. In `;demo`, tap **`Resell Device`** → **`Yes / Resell Now`**.
3. The instant **"Press the Power Button"** appears on screen, **plug in USB within 1–2 seconds**.
4. When the Kindle drive mounts, press **`Ctrl+V`** again to overwrite → safely eject and unplug.

### Phase 4: Trigger the Jailbreak
1. Press the Power button to reboot into the special language picker.
2. Verify **`pseudot`** appears at the bottom of the right column, then tap **`中文` (Chinese)** directly above `pseudot`.
3. Kindle will reboot, scroll jailbreak logs, and boot into the normal home screen — **jailbreak complete!**

### Phase 5: Install Universal Hotfix & PEKI (KUAL in 30 Seconds)
> ⚠️ **Two Crucial Tips**:
> 1. Searching `;uzb` gives **no UI feedback** — that is normal! Just plug in USB afterward.
> 2. Older `update_hotfix_languagebreak.bin` lacks modern `.sh` Scriptlet support; you **must** install **`Update_hotfix_universal.bin`** so `KUAL.sh` appears in your Library.

1. Connect Kindle to PC (if it doesn't mount, search `;uzb` on Kindle first, then plug in).
2. Copy **`Update_hotfix_universal.bin`** to the **Kindle root directory**.
3. Extract `PEKI.zip` and copy **`KUAL.sh`** and **`KUAL.jar`** into **`Kindle/documents/`**.
4. Safely eject and unplug.
5. On Kindle: **`Settings → ⋮ → Update Your Kindle`**, wait for `Update Successful` and reboot.
6. Open **Library (Filter: All)**:
   * Tap **`Run Hotfix`** once to persist the jailbreak.
   * Tap **`KUAL`** — your KUAL menu opens! 🎉

---

## 3. Emergency Recovery (Unbrickable Hard Reset)

If Kindle ever freezes on a white screen or gets stuck on *"Restarting..."*:
1. Plug into a charger.
2. **Hold the Power button firmly for a full 40 seconds without letting go** (ignore a brief flash around 10s; wait until the LED turns off and the device cold-boots).
3. Wait 30–60 seconds for the boot tree logo to appear.
