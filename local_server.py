"""Local HTTP server + Kindle 8 Ultimate AI Art & Photo Studio (/studio)."""

import base64
import http.server
import json
import os
from pathlib import Path
import socket
import socketserver
import sys

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from convert_photo import convert_image_bytes
from generator.ai_client import AI_ART_STYLES, AIClient, CAPTION_VIBES, load_env_into_os
from generator.eink_render import save_kindle_png

DOCS_DIR = ROOT_DIR / "docs"
ENV_PATH = ROOT_DIR / ".env"
PORT = 8000

# Load .env on startup
load_env_into_os(ENV_PATH, override=True)


def _save_env_config(updates: dict[str, str]) -> None:
    existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    kept: list[str] = []
    seen: set[str] = set()
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            kept.append(line)
            continue
        k = stripped.split("=", 1)[0].strip()
        if k in updates:
            val = updates[k].strip()
            kept.append(f"{k}={val}")
            os.environ[k] = val
            seen.add(k)
        else:
            kept.append(line)
    for k, v in updates.items():
        if k not in seen:
            val = v.strip()
            kept.append(f"{k}={val}")
            os.environ[k] = val
    ENV_PATH.write_text("\n".join(kept) + "\n", encoding="utf-8")


STUDIO_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Kindle 8 AI 墨水屏艺术工坊</title>
<style>
  * { box-sizing: border-box; }
  body { font-family: system-ui, -apple-system, sans-serif; background: #0d0d10; color: #f4f4f6; margin: 0; padding: 18px; }
  .wrap { max-width: 1080px; margin: 0 auto; display: grid; grid-template-columns: 1fr 355px; gap: 22px; }
  @media (max-width: 860px) { .wrap { grid-template-columns: 1fr; } }
  .card { background: #19191f; border: 1px solid #2e2e38; border-radius: 15px; padding: 20px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
  h1 { margin: 0; font-size: 21px; }
  .badge { font-size: 12px; padding: 5px 10px; border-radius: 999px; font-weight: 700; cursor: pointer; border: 1px solid #3f3f46; background: #23232c; color: #e4e4e7; }
  .badge.ok { border-color: #22c55e; color: #86efac; background: #0f2918; }
  .badge.warn { border-color: #f59e0b; color: #fde68a; background: #2b1f09; }
  p.sub { margin: 0 0 14px; color: #a1a1aa; font-size: 13px; }
  .drawer { background: #121217; border: 1px solid #383846; border-radius: 12px; padding: 16px; margin-bottom: 16px; display: none; }
  .drawer.open { display: block; }
  .tabs { display: flex; gap: 8px; margin-bottom: 16px; background: #111115; padding: 5px; border-radius: 10px; border: 1px solid #2c2c35; }
  .tab { flex: 1; padding: 9px 10px; border-radius: 7px; text-align: center; font-size: 14px; font-weight: 700; cursor: pointer; color: #a1a1aa; }
  .tab.active { background: #fff; color: #111; }
  label { display: block; font-size: 13px; font-weight: 600; margin: 12px 0 6px; color: #e4e4e7; }
  input[type="file"], input[type="text"], input[type="password"], textarea, select {
    width: 100%; padding: 9px 10px; border-radius: 8px; border: 1px solid #3f3f46;
    background: #111115; color: #fff; font-size: 14px; font-family: inherit;
  }
  textarea { resize: vertical; min-height: 68px; }
  .pill-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; }
  .pill-grid.cols3 { grid-template-columns: repeat(3, 1fr); }
  @media (max-width: 540px) { .pill-grid { grid-template-columns: repeat(2, 1fr); } }
  .pill {
    padding: 8px 6px; border-radius: 8px; border: 1px solid #383842; background: #131318;
    color: #d4d4d8; font-size: 12px; font-weight: 600; cursor: pointer; text-align: center;
  }
  .pill.active { background: #fff; color: #111; border-color: #fff; }
  .ai-box {
    margin-top: 14px; padding: 14px; border-radius: 12px;
    background: linear-gradient(135deg, #1b1830 0%, #15222c 100%);
    border: 1px solid #3b3763;
  }
  .ai-box-title { font-size: 14px; font-weight: 700; margin-bottom: 8px; color: #e9d5ff; }
  .row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 540px) { .row2 { grid-template-columns: 1fr; } }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
  .chip { font-size: 12px; padding: 4px 9px; border-radius: 999px; background: #23232e; border: 1px solid #3c3c4c; color: #d4d4d8; cursor: pointer; }
  .chip:hover { background: #323244; color: #fff; }
  input[type="range"] { width: 100%; }
  .checks { display: flex; gap: 16px; margin-top: 10px; font-size: 13px; flex-wrap: wrap; }
  .checks label { display: inline-flex; align-items: center; gap: 6px; margin: 0; font-weight: normal; }
  .btns { display: flex; gap: 9px; margin-top: 14px; flex-wrap: wrap; }
  button, a.btn {
    flex: 1; min-width: 135px; text-align: center; text-decoration: none;
    padding: 10px 12px; border-radius: 9px; font-size: 13px; font-weight: 700; cursor: pointer; border: none;
  }
  .primary { background: #fff; color: #111; }
  .magic { background: linear-gradient(135deg, #a855f7, #3b82f6); color: #fff; }
  .magic2 { background: linear-gradient(135deg, #ec4899, #8b5cf6); color: #fff; }
  .secondary { background: #292933; color: #fff; border: 1px solid #424252; }
  button:disabled { opacity: 0.55; cursor: wait; }
  .preview-box { text-align: center; position: sticky; top: 18px; align-self: start; }
  .kindle-bezel {
    display: inline-block; background: #0a0a0c; padding: 16px 14px 28px;
    border-radius: 18px; border: 2px solid #333; box-shadow: 0 14px 40px rgba(0,0,0,.6);
  }
  .kindle-bezel img { width: 291px; height: 388px; display: block; background: #fff; }
  #status { margin-top: 12px; font-size: 13px; color: #86efac; min-height: 22px; line-height: 1.5; }
  .hidden { display: none !important; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="topbar">
      <h1>✨ Kindle 8 AI 艺术工坊</h1>
      <button class="badge warn" id="aiConfigToggle" onclick="toggleDrawer()">⚙️ 配置 AI 接口</button>
    </div>
    <p class="sub">集齐「AI 看图写台词」「AI 风格重绘」「一句话 AI 绘图」+ 6 大大师滤镜 × 6 套电影/美术馆海报模板！</p>

    <!-- Collapsible AI API Setup Drawer -->
    <div class="drawer" id="aiDrawer">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
        <b style="font-size:14px;">⚙️ AI API 设置（保存在本地 .env，立刻生效）</b>
        <div class="chips" style="margin:0;">
          <span class="chip" onclick="applyPreset('gemini_free')">✨ 零元白嫖（Gemini看图 + 免费FLUX画图）</span>
          <span class="chip" onclick="applyPreset('gemini')">Gemini 付费满血版</span>
          <span class="chip" onclick="applyPreset('openai')">OpenAI 兼容</span>
        </div>
      </div>
      <div class="row2">
        <div>
          <label>AI_API_KEY（Gemini Key：AIza...）</label>
          <input type="password" id="cfgApiKey" placeholder="AIzaSy..." />
        </div>
        <div>
          <label>AI_BASE_URL</label>
          <input type="text" id="cfgBaseUrl" placeholder="https://generativelanguage.googleapis.com/v1beta" />
        </div>
      </div>
      <div class="row2">
        <div>
          <label>视觉看图模型 (AI_VISION_MODEL)</label>
          <input type="text" id="cfgVisionModel" placeholder="gemini-2.5-flash" />
        </div>
        <div>
          <label>生图/重绘模型 (AI_IMAGE_MODEL)</label>
          <input type="text" id="cfgImageModel" placeholder="gemini-2.5-flash-image" />
        </div>
      </div>
      <div class="row2">
        <div>
          <label>文字模型 (AI_TEXT_MODEL)</label>
          <input type="text" id="cfgTextModel" placeholder="gemini-2.5-flash" />
        </div>
        <div style="display:flex; align-items:flex-end;">
          <button class="primary" onclick="saveAiConfig()">保存 AI 配置并生效</button>
        </div>
      </div>
    </div>

    <!-- Mode Switch Tabs -->
    <div class="tabs">
      <div class="tab active" id="tabPhoto" onclick="switchTab('photo')">📷 照片美化 + AI 看图配词 / 风格重绘</div>
      <div class="tab" id="tabImagine" onclick="switchTab('imagine')">🎨 一句话 AI 实时绘图</div>
    </div>

    <!-- TAB 1: Photo Upload + AI Vision Caption + AI Repaint -->
    <div id="panelPhoto">
      <label>1. 上传你的照片（JPG / PNG / WebP）</label>
      <input type="file" id="fileInput" accept="image/*" />

      <div class="ai-box">
        <div class="ai-box-title">🤖 AI 双核魔法引擎（看图写台词 + 风格重绘）</div>
        <div class="row2">
          <div>
            <label style="margin-top:4px;">文案气质（给 AI 看图写台词用）</label>
            <select id="captionVibe">
              <option value="wongkarwai">🎬 王家卫电影独白</option>
              <option value="songci">🖌️ 宋词水墨题跋</option>
              <option value="cyberpunk">🤖 赛博科幻微小说</option>
              <option value="healing">🌿 日系治愈散文</option>
              <option value="witty">😼 冷幽默毒舌梗</option>
            </select>
          </div>
          <div>
            <label style="margin-top:4px;">重绘补充指令（可选）</label>
            <input type="text" id="repaintHint" placeholder="例如：保留猫咪动作，背景换成雨夜东京" />
          </div>
        </div>

        <label style="margin-top:10px;">选择 AI 风格重绘流派（8 大史诗黑白艺术流派）</label>
        <div class="pill-grid" id="aiStylePills">
          <div class="pill active" data-val="ukiyoe">🏯 浮世绘版画</div>
          <div class="pill" data-val="ghibli">🌿 吉卜力钢笔</div>
          <div class="pill" data-val="cyberpunk_manga">🤖 赛博黑白漫</div>
          <div class="pill" data-val="song_ink">🖌️ 宋代禅意水墨</div>
          <div class="pill" data-val="dark_engraving">⚔️ 暗黑铜版画</div>
          <div class="pill" data-val="pixel_1bit">👾 1-bit 像素</div>
          <div class="pill" data-val="film_noir">🎬 黑色电影海报</div>
          <div class="pill" data-val="storybook">🦊 北欧木刻童话</div>
        </div>

        <div class="btns" style="margin-top:12px;">
          <button class="magic" id="btnAiCaption" onclick="runAiCaption()">✨ AI 看图写标题与台词</button>
          <button class="magic2" id="btnAiRepaint" onclick="runAiRepaint(false)">🪄 AI 风格重绘这张照片</button>
        </div>
      </div>
    </div>

    <!-- TAB 2: Text-to-Art Imagine -->
    <div id="panelImagine" class="hidden">
      <div class="ai-box" style="margin-top:0;">
        <div class="ai-box-title">🎨 输入任意脑洞，AI 实时画成黑白艺术海报上屏！</div>
        <label style="margin-top:4px;">描述你想让 Kindle 展示的画面</label>
        <textarea id="imagineIdea" placeholder="例如：一只戴着复古墨镜、坐在月球表面喝珍珠奶茶的胖橘猫，远方是地球升起"></textarea>
        <div class="chips">
          <span class="chip" onclick="fillIdea('一只戴墨镜在月球上喝奶茶的胖橘猫，远处地平线升起地球')">🌕 月球奶茶猫</span>
          <span class="chip" onclick="fillIdea('雨夜的赛博朋克老书店，霓虹倒影里站着打伞的旅人')">🌧️ 赛博雨夜书店</span>
          <span class="chip" onclick="fillIdea('巨浪翻涌中的孤岛灯塔与划过夜空的流星')">🗼 孤岛灯塔流星</span>
          <span class="chip" onclick="fillIdea('宋代山间竹林小筑，一人独坐品茶，远处云海翻腾')">🍵 竹林云海品茶</span>
        </div>

        <label style="margin-top:10px;">选择 AI 艺术流派</label>
        <div class="pill-grid" id="imagineStylePills">
          <div class="pill active" data-val="ukiyoe">🏯 浮世绘版画</div>
          <div class="pill" data-val="ghibli">🌿 吉卜力钢笔</div>
          <div class="pill" data-val="cyberpunk_manga">🤖 赛博黑白漫</div>
          <div class="pill" data-val="song_ink">🖌️ 宋代禅意水墨</div>
          <div class="pill" data-val="dark_engraving">⚔️ 暗黑铜版画</div>
          <div class="pill" data-val="pixel_1bit">👾 1-bit 像素</div>
          <div class="pill" data-val="film_noir">🎬 黑色电影海报</div>
          <div class="pill" data-val="storybook">🦊 北欧木刻童话</div>
        </div>

        <div class="btns" style="margin-top:12px;">
          <button class="magic2" id="btnImagine" onclick="runAiRepaint(true)">🚀 一句话 AI 实时绘图 + 自动配诗</button>
        </div>
      </div>
    </div>

    <!-- Shared E-Ink Finishing Controls (Zero API cost, instant re-frame!) -->
    <label style="margin-top:16px;">墨水屏本地精修滤镜（可叠加在原图或 AI 重绘图上，零消耗实时切换）</label>
    <div class="pill-grid cols3" id="filterPills">
      <div class="pill active" data-val="natural">自然抖动</div>
      <div class="pill" data-val="leica">徕卡胶片</div>
      <div class="pill" data-val="sketch">日漫素描</div>
      <div class="pill" data-val="woodcut">木刻版画</div>
      <div class="pill" data-val="halftone">复古网点</div>
      <div class="pill" data-val="ink_wash">水墨留白</div>
    </div>

    <label>海报装裱模板（AI 画完后可随意换模板，不重复扣费！）</label>
    <div class="pill-grid cols3" id="templatePills">
      <div class="pill active" data-val="gallery">美术馆画框</div>
      <div class="pill" data-val="cinema">电影宽银幕</div>
      <div class="pill" data-val="polaroid">复古拍立得</div>
      <div class="pill" data-val="magazine">杂志封面</div>
      <div class="pill" data-val="cover">全屏无边</div>
      <div class="pill" data-val="contain">完整留白</div>
    </div>

    <div class="row2">
      <div>
        <label>作品标题 / 刊头 / 电影名</label>
        <input type="text" id="titleInput" placeholder="可手动写，或点上方 AI 自动生成" />
      </div>
      <div>
        <label>底部台词 / 题诗</label>
        <input type="text" id="captionInput" placeholder="可手动写，或点上方 AI 自动生成" />
      </div>
    </div>

    <div class="row2">
      <div>
        <label>对比度：<span id="contrastVal">1.25</span></label>
        <input type="range" id="contrast" min="0.8" max="2.0" step="0.05" value="1.25" />
      </div>
      <div>
        <label>亮度：<span id="brightnessVal">1.00</span></label>
        <input type="range" id="brightness" min="0.6" max="1.6" step="0.05" value="1.00" />
      </div>
    </div>

    <div class="checks">
      <label><input type="checkbox" id="dither" checked /> 16 级墨水屏抖动</label>
      <label><input type="checkbox" id="autoRotate" /> 横屏照片自动旋转 90°</label>
      <label id="revertWrap" class="hidden"><a href="javascript:void(0)" onclick="revertOriginal()" style="color:#93c5fd;">↩ 切回原始上传照片</a></label>
    </div>

    <div class="btns">
      <button class="secondary" onclick="runConvert(false)">刷新排版预览</button>
      <button class="primary" onclick="runConvert(true)">应用为 Kindle 当前画面</button>
      <a class="btn secondary" id="downloadBtn" href="/display.png" download="kindle_ai_600x800.png">下载 PNG</a>
    </div>
    <div id="status"></div>
  </div>

  <div class="card preview-box">
    <h1 style="font-size:16px; margin-bottom:14px;">Kindle 8 真机比例预览 (600×800)</h1>
    <div class="kindle-bezel">
      <img id="previewImg" src="/display.png" alt="Kindle Preview" />
    </div>
    <p class="sub" style="margin-top:12px;">
      点 <b>「应用为 Kindle 当前画面」</b> 后，在 Kindle 点 <b>Refresh Once</b> 即可瞬间上屏！
    </p>
  </div>
</div>

<script>
let originalDataUrl = "";
let activeDataUrl = "";
let selectedFilter = "natural";
let selectedTemplate = "gallery";
let selectedAiStyle = "ukiyoe";

function setStatus(msg, isError = false) {
  const el = document.getElementById("status");
  el.style.color = isError ? "#fca5a5" : "#86efac";
  el.textContent = msg;
}

function toggleDrawer() {
  document.getElementById("aiDrawer").classList.toggle("open");
}

function switchTab(tab) {
  document.getElementById("tabPhoto").classList.toggle("active", tab === "photo");
  document.getElementById("tabImagine").classList.toggle("active", tab === "imagine");
  document.getElementById("panelPhoto").classList.toggle("hidden", tab !== "photo");
  document.getElementById("panelImagine").classList.toggle("hidden", tab !== "imagine");
}

function fillIdea(txt) {
  document.getElementById("imagineIdea").value = txt;
}

function applyPreset(kind) {
  if (kind === "gemini_free") {
    document.getElementById("cfgBaseUrl").value = "https://generativelanguage.googleapis.com/v1beta";
    document.getElementById("cfgVisionModel").value = "gemini-2.5-flash";
    document.getElementById("cfgImageModel").value = "pollinations";
    document.getElementById("cfgTextModel").value = "gemini-2.5-flash";
  } else if (kind === "gemini") {
    document.getElementById("cfgBaseUrl").value = "https://generativelanguage.googleapis.com/v1beta";
    document.getElementById("cfgVisionModel").value = "gemini-2.5-flash";
    document.getElementById("cfgImageModel").value = "gemini-2.5-flash-image";
    document.getElementById("cfgTextModel").value = "gemini-2.5-flash";
  } else {
    document.getElementById("cfgBaseUrl").value = "https://api.openai.com/v1";
    document.getElementById("cfgVisionModel").value = "gpt-4o-mini";
    document.getElementById("cfgImageModel").value = "dall-e-3";
    document.getElementById("cfgTextModel").value = "gpt-4o-mini";
  }
}

async function loadAiConfig() {
  try {
    const resp = await fetch("/api/config");
    const cfg = await resp.json();
    document.getElementById("cfgBaseUrl").value = cfg.AI_BASE_URL || "";
    document.getElementById("cfgVisionModel").value = cfg.AI_VISION_MODEL || "";
    document.getElementById("cfgImageModel").value = cfg.AI_IMAGE_MODEL || "";
    document.getElementById("cfgTextModel").value = cfg.AI_TEXT_MODEL || "";
    const badge = document.getElementById("aiConfigToggle");
    if (cfg.has_key) {
      badge.className = "badge ok";
      badge.textContent = "⚙️ AI 已就绪（点击修改）";
      document.getElementById("cfgApiKey").placeholder = "已配置 (" + cfg.masked_key + ")，留空则保持不变";
    } else {
      badge.className = "badge warn";
      badge.textContent = "⚙️ 点此填 AI Key 解锁双核 AI";
    }
  } catch (e) {}
}

async function saveAiConfig() {
  const payload = {
    AI_BASE_URL: document.getElementById("cfgBaseUrl").value.trim(),
    AI_VISION_MODEL: document.getElementById("cfgVisionModel").value.trim(),
    AI_IMAGE_MODEL: document.getElementById("cfgImageModel").value.trim(),
    AI_TEXT_MODEL: document.getElementById("cfgTextModel").value.trim(),
  };
  const keyVal = document.getElementById("cfgApiKey").value.trim();
  if (keyVal) payload.AI_API_KEY = keyVal;
  const resp = await fetch("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (resp.ok) {
    document.getElementById("cfgApiKey").value = "";
    await loadAiConfig();
    toggleDrawer();
    setStatus("✅ AI 接口配置已保存到本地 .env 并立即生效！");
  } else {
    setStatus("❌ 保存失败", true);
  }
}

function bindPills(containerId, onSelect, autoPreview = true) {
  const el = document.getElementById(containerId);
  el.querySelectorAll(".pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      el.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      onSelect(pill.dataset.val);
      if (autoPreview && activeDataUrl) runConvert(false);
    });
  });
}

bindPills("filterPills", (v) => { selectedFilter = v; }, true);
bindPills("templatePills", (v) => { selectedTemplate = v; }, true);
bindPills("aiStylePills", (v) => {
  selectedAiStyle = v;
  syncStylePills(v);
}, false);
bindPills("imagineStylePills", (v) => {
  selectedAiStyle = v;
  syncStylePills(v);
}, false);

function syncStylePills(val) {
  ["aiStylePills", "imagineStylePills"].forEach((id) => {
    document.getElementById(id).querySelectorAll(".pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.val === val);
    });
  });
}

const contrastEl = document.getElementById("contrast");
const brightnessEl = document.getElementById("brightness");
contrastEl.addEventListener("input", () => { document.getElementById("contrastVal").textContent = contrastEl.value; });
brightnessEl.addEventListener("input", () => { document.getElementById("brightnessVal").textContent = Number(brightnessEl.value).toFixed(2); });

document.getElementById("fileInput").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    originalDataUrl = reader.result;
    activeDataUrl = reader.result;
    document.getElementById("revertWrap").classList.add("hidden");
    runConvert(false);
  };
  reader.readAsDataURL(f);
});

function revertOriginal() {
  if (!originalDataUrl) return;
  activeDataUrl = originalDataUrl;
  document.getElementById("revertWrap").classList.add("hidden");
  runConvert(false);
}

async function runConvert(setAsDisplay) {
  if (!activeDataUrl) {
    setStatus("请先上传一张照片，或用「一句话 AI 实时绘图」生成一张画！", true);
    return;
  }
  setStatus("正在渲染 600×800 墨水屏效果...");
  try {
    const resp = await fetch("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_data: activeDataUrl,
        template: selectedTemplate,
        filter_name: selectedFilter,
        contrast: parseFloat(contrastEl.value),
        brightness: parseFloat(brightnessEl.value),
        dither: document.getElementById("dither").checked,
        auto_rotate: document.getElementById("autoRotate").checked,
        title: document.getElementById("titleInput").value,
        caption: document.getElementById("captionInput").value,
        set_as_display: setAsDisplay
      })
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "渲染失败");
    const url = data.url + "?t=" + Date.now();
    document.getElementById("previewImg").src = url;
    document.getElementById("downloadBtn").href = url;
    setStatus(setAsDisplay
      ? "✅ 已设为 Kindle 当前画面 (display.png)！去 Kindle 点 Refresh Once 立刻上屏！"
      : "✅ 预览已更新！可随时换滤镜/模板，不重复调用 AI。"
    );
  } catch (err) {
    setStatus("❌ " + err.message, true);
  }
}

async function runAiCaption() {
  if (!activeDataUrl) {
    setStatus("请先选择一张照片再让 AI 看图写台词！", true);
    return;
  }
  const btn = document.getElementById("btnAiCaption");
  btn.disabled = true;
  setStatus("🧠 视觉大模型正在欣赏你的照片并构思电影台词...");
  try {
    const resp = await fetch("/api/ai-caption", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_data: activeDataUrl,
        vibe: document.getElementById("captionVibe").value,
        extra_hint: document.getElementById("repaintHint").value
      })
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "AI 看图失败");
    document.getElementById("titleInput").value = data.title || "";
    document.getElementById("captionInput").value = data.caption || "";
    setStatus("✨ AI 已写好标题和台词！正在套入当前海报模板...");
    await runConvert(false);
  } catch (err) {
    setStatus("❌ " + err.message, true);
    if (err.message.includes("AI_API_KEY")) document.getElementById("aiDrawer").classList.add("open");
  } finally {
    btn.disabled = false;
  }
}

async function runAiRepaint(isTextOnly) {
  if (!isTextOnly && !originalDataUrl) {
    setStatus("请先上传一张照片，或切到「一句话 AI 实时绘图」标签！", true);
    return;
  }
  const btn = document.getElementById(isTextOnly ? "btnImagine" : "btnAiRepaint");
  btn.disabled = true;
  setStatus(isTextOnly
    ? "🎨 AI 正在把你的脑洞绘制成史诗黑白艺术作品（约 10~20 秒）..."
    : "🪄 AI 正在解析照片并重绘成所选黑白艺术流派（约 12~25 秒）..."
  );
  try {
    const resp = await fetch("/api/ai-repaint", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_data: isTextOnly ? "" : originalDataUrl,
        style_key: selectedAiStyle,
        vibe: document.getElementById("captionVibe").value,
        user_idea: isTextOnly
          ? document.getElementById("imagineIdea").value
          : document.getElementById("repaintHint").value,
        template: selectedTemplate,
        filter_name: selectedFilter,
        contrast: parseFloat(contrastEl.value),
        brightness: parseFloat(brightnessEl.value),
        dither: document.getElementById("dither").checked
      })
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "AI 绘图失败");

    activeDataUrl = data.raw_data_url;
    if (originalDataUrl && !isTextOnly) {
      document.getElementById("revertWrap").classList.remove("hidden");
    }
    if (data.title) document.getElementById("titleInput").value = data.title;
    if (data.caption) document.getElementById("captionInput").value = data.caption;

    const url = data.url + "?t=" + Date.now();
    document.getElementById("previewImg").src = url;
    document.getElementById("downloadBtn").href = url;
    setStatus("🔥 AI 艺术大作已完成！现在可以零消耗随意切换下方海报模板/滤镜，满意后点「应用为 Kindle 当前画面」！");
  } catch (err) {
    setStatus("❌ " + err.message, true);
    if (err.message.includes("AI_API_KEY") || err.message.includes("AI_IMAGE_MODEL")) {
      document.getElementById("aiDrawer").classList.add("open");
    }
  } finally {
    btn.disabled = false;
  }
}

loadAiConfig();
</script>
</body>
</html>
"""


def get_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    ips.sort(key=lambda x: (0 if x.startswith("192.168.") else 1, x))
    return ips or ["127.0.0.1"]


def _decode_data_url(image_data: str) -> bytes:
    if "," in image_data:
        image_data = image_data.split(",", 1)[1]
    return base64.b64decode(image_data)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DOCS_DIR), **kwargs)

    def _send_json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path in ("/studio", "/studio/"):
            body = STUDIO_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/api/config":
            load_env_into_os(ENV_PATH, override=True)
            key = (os.getenv("AI_API_KEY") or "").strip()
            masked = f"{key[:5]}...{key[-4:]}" if len(key) > 10 else ("***" if key else "")
            self._send_json(
                200,
                {
                    "has_key": bool(key),
                    "masked_key": masked,
                    "AI_BASE_URL": os.getenv("AI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta",
                    "AI_TEXT_MODEL": os.getenv("AI_TEXT_MODEL") or "gemini-2.5-flash",
                    "AI_VISION_MODEL": os.getenv("AI_VISION_MODEL") or "gemini-2.5-flash",
                    "AI_IMAGE_MODEL": os.getenv("AI_IMAGE_MODEL") or "gemini-2.5-flash-image",
                },
            )
            return

        super().do_GET()

    def do_POST(self):
        if self.path == "/api/config":
            try:
                payload = self._read_json()
                allowed = {"AI_API_KEY", "AI_BASE_URL", "AI_TEXT_MODEL", "AI_VISION_MODEL", "AI_IMAGE_MODEL"}
                updates = {k: str(v) for k, v in payload.items() if k in allowed}
                _save_env_config(updates)
                self._send_json(200, {"ok": True})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if self.path == "/api/convert":
            try:
                payload = self._read_json()
                raw_bytes = _decode_data_url(payload.get("image_data", ""))
                converted = convert_image_bytes(
                    raw_bytes,
                    template=payload.get("template", payload.get("fit_mode", "gallery")),
                    filter_name=payload.get("filter_name", "natural"),
                    contrast=float(payload.get("contrast", 1.25)),
                    brightness=float(payload.get("brightness", 1.0)),
                    dither=bool(payload.get("dither", True)),
                    auto_rotate=bool(payload.get("auto_rotate", False)),
                    title=str(payload.get("title", "")),
                    caption=str(payload.get("caption", "")),
                )
                target_name = "display.png" if payload.get("set_as_display") else "photo_preview.png"
                save_kindle_png(converted, DOCS_DIR / target_name)
                self._send_json(200, {"ok": True, "url": f"/{target_name}"})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if self.path == "/api/ai-caption":
            try:
                load_env_into_os(ENV_PATH, override=True)
                payload = self._read_json()
                raw_bytes = _decode_data_url(payload.get("image_data", ""))
                ai = AIClient()
                res = ai.analyze_image_caption(
                    raw_bytes,
                    vibe=str(payload.get("vibe", "wongkarwai")),
                    extra_hint=str(payload.get("extra_hint", "")),
                )
                self._send_json(200, {"ok": True, **res})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if self.path == "/api/ai-repaint":
            try:
                load_env_into_os(ENV_PATH, override=True)
                payload = self._read_json()
                img_str = payload.get("image_data", "")
                ref_bytes = _decode_data_url(img_str) if img_str else None
                ai = AIClient()
                res = ai.repaint_or_imagine(
                    style_key=str(payload.get("style_key", "ukiyoe")),
                    user_idea=str(payload.get("user_idea", "")),
                    vibe=str(payload.get("vibe", "wongkarwai")),
                    ref_image_bytes=ref_bytes,
                )
                art_bytes = res["image_bytes"]
                converted = convert_image_bytes(
                    art_bytes,
                    template=payload.get("template", "gallery"),
                    filter_name=payload.get("filter_name", "natural"),
                    contrast=float(payload.get("contrast", 1.25)),
                    brightness=float(payload.get("brightness", 1.0)),
                    dither=bool(payload.get("dither", True)),
                    title=res["title"],
                    caption=res["caption"],
                )
                save_kindle_png(converted, DOCS_DIR / "photo_preview.png")
                raw_b64 = base64.b64encode(art_bytes).decode("ascii")
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "url": "/photo_preview.png",
                        "title": res["title"],
                        "caption": res["caption"],
                        "raw_data_url": f"data:image/png;base64,{raw_b64}",
                    },
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        self.send_error(404)


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    DOCS_DIR.mkdir(exist_ok=True)
    ips = get_lan_ips()
    print("=" * 66)
    print("✨ Kindle 8 AI 艺术工坊（双核 AI 视觉配词 + AI 风格重绘）已启动！")
    print(f"💻 电脑浏览器打开：http://127.0.0.1:{PORT}/studio")
    for ip in ips:
        if ip.startswith("192.168."):
            print(f"📱 手机浏览器打开：http://{ip}:{PORT}/studio")
    print("-" * 66)
    print("🖼️ Kindle 拉取地址（优先 192.168.x.x）：")
    for ip in ips:
        tag = "  <-- 推荐（家庭路由器局域网）" if ip.startswith("192.168.") else "  (可能是虚拟网卡/VPN)"
        print(f"   http://{ip}:{PORT}/display.png{tag}")
    print("   (按 Ctrl+C 停止)")
    print("=" * 66)
    with ReusableTCPServer(("0.0.0.0", PORT), Handler) as httpd:
        httpd.serve_forever()
