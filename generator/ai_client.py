"""Unified AI client (zero extra dependencies) supporting Native Google Gemini AND OpenAI-compatible APIs."""

import base64
from io import BytesIO
import json
import os
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from PIL import Image, ImageOps
import random
import time


CAPTION_VIBES: dict[str, dict[str, str]] = {
    "wongkarwai": {
        "label": "王家卫电影独白",
        "instruction": "模仿王家卫电影风格（如《花样年华》《重庆森林》），带有一点时间感、都市孤独与克制的浪漫，句式简短有画面感。",
    },
    "songci": {
        "label": "宋词水墨题跋",
        "instruction": "采用典雅极简的中国宋词/画作题跋风格，留白克制，意境悠远，像挂在美术馆水墨画旁的题诗。",
    },
    "cyberpunk": {
        "label": "赛博科幻微小说",
        "instruction": "采用冷静、迷人的赛博朋克/硬科幻旁白口吻，仿佛来自 2099 年的观测日志或银翼杀手台词。",
    },
    "healing": {
        "label": "日系治愈散文",
        "instruction": "模仿岩井俊二电影或日系生活散文风格，温柔、细腻、捕捉平凡日常里的微光。",
    },
    "witty": {
        "label": "冷幽默毒舌梗",
        "instruction": "用机智、高级的冷幽默一句话点评画面，带一点反转和松弛感，绝不低俗。",
    },
}

AI_ART_STYLES: dict[str, dict[str, str]] = {
    "ukiyoe": {
        "label": "浮世绘黑白版画",
        "prompt": (
            "traditional Japanese Ukiyo-e monochrome woodblock print style inspired by Hokusai, "
            "bold carved black ink outlines, stylized waves and clouds, crisp high contrast black and white, "
            "clean negative space, strictly monochrome black and white ink, no text, no watermark"
        ),
    },
    "ghibli": {
        "label": "吉卜力钢笔手绘",
        "prompt": (
            "Studio Ghibli inspired monochrome ink pen and wash illustration, "
            "delicate hand-drawn linework, nostalgic whimsical atmosphere, soft ink shading on crisp white paper, "
            "strictly black and white monochrome, no text, no watermark"
        ),
    },
    "cyberpunk_manga": {
        "label": "赛博朋克黑白漫",
        "prompt": (
            "highly detailed Japanese seinen cyberpunk manga art style inspired by Akira and Ghost in the Shell, "
            "dramatic black ink shadows, screentone shading, intricate futuristic mechanical details, "
            "crisp monochrome black and white, no speech bubbles, no text"
        ),
    },
    "song_ink": {
        "label": "宋代禅意水墨",
        "prompt": (
            "minimalist Song Dynasty Chinese Zen sumi-e ink wash painting on rice paper, "
            "expressive dry-brush strokes, dramatic misty negative space, poetic tranquility, "
            "pure black and grayscale ink only, no red seal, no text, no calligraphy"
        ),
    },
    "dark_engraving": {
        "label": "史诗暗黑铜版画",
        "prompt": (
            "intricate 19th-century copperplate etching and Gustave Dore style dark fantasy engraving, "
            "dense fine cross-hatching, monumental dramatic chiaroscuro lighting, crisp monochrome black and white, "
            "museum print quality, no text"
        ),
    },
    "pixel_1bit": {
        "label": "复古 1-bit 像素画",
        "prompt": (
            "crisp 1-bit retro Macintosh and classic GameBoy monochrome pixel art illustration, "
            "handcrafted pixel dithering patterns, charming editorial composition, "
            "pure black and white pixels, ultra sharp, no text"
        ),
    },
    "film_noir": {
        "label": "黑色电影光影海报",
        "prompt": (
            "dramatic classic 1940s film noir monochrome cinematography poster, "
            "razor-sharp Venetian blind shadows, high-contrast silhouette lighting, rain-slicked reflections, "
            "pure black and white photography look, no text, no letters"
        ),
    },
    "storybook": {
        "label": "北欧木刻童话绘本",
        "prompt": (
            "charming Nordic folk-tale linocut storybook illustration, handcrafted block-print texture, "
            "playful geometric foliage and cozy magic, clean crisp black and white print, no text"
        ),
    },
}


def load_env_into_os(env_path: Path, override: bool = False) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and (override or key not in os.environ):
            os.environ[key] = val


def _compress_jpeg_b64(raw_bytes: bytes, max_side: int = 896) -> str:
    img = Image.open(BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _parse_json_block(raw: str) -> Optional[dict]:
    if not raw:
        return None
    cleaned = raw.strip()
    if "```" in cleaned:
        parts = cleaned.split("```")
        for part in parts:
            cand = part.strip()
            if cand.startswith("json"):
                cand = cand[4:].strip()
            if cand.startswith("{") and cand.endswith("}"):
                cleaned = cand
                break
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    try:
        return json.loads(cleaned)
    except Exception:
        return None


class AIClient:
    def __init__(self) -> None:
        self.api_key = (os.getenv("AI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
        self.base_url = (
            os.getenv("AI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta"
        ).strip().rstrip("/")
        default_text = "gemini-2.5-flash" if self.is_gemini else "gpt-4o-mini"
        default_vision = "gemini-2.5-flash" if self.is_gemini else "gpt-4o-mini"
        default_image = "gemini-2.5-flash-image" if self.is_gemini else "dall-e-3"
        self.text_model = (os.getenv("AI_TEXT_MODEL") or default_text).strip()
        self.vision_model = (os.getenv("AI_VISION_MODEL") or default_vision).strip()
        self.image_model = (os.getenv("AI_IMAGE_MODEL") or default_image).strip()

    @property
    def is_vertex_express(self) -> bool:
        return "aiplatform.googleapis.com" in self.base_url.lower()

    @property
    def is_gemini(self) -> bool:
        b = self.base_url.lower()
        return self.is_vertex_express or "generativelanguage.googleapis.com" in b or "gemini" in b

    @property
    def has_text(self) -> bool:
        return bool(self.api_key and self.text_model)

    @property
    def has_vision(self) -> bool:
        return bool(self.api_key and (self.vision_model or self.text_model))

    @property
    def has_image(self) -> bool:
        if self.image_model.lower().startswith("pollinations"):
            return True
        return bool(self.api_key and self.image_model)

    def _pollinations_generate(self, prompt: str, width: int = 600, height: int = 800) -> bytes:
        """100% free, zero-billing, zero-key FLUX image generation via Pollinations.ai."""
        preferred = "flux"
        if ":" in self.image_model:
            preferred = self.image_model.split(":", 1)[1].strip() or "flux"
        short_prompt = " ".join(prompt.split())[:380]
        last_err: Optional[Exception] = None

        for model in dict.fromkeys([preferred, "turbo"]):
            try:
                seed = random.randint(1, 999999)
                params = urlencode(
                    {
                        "width": width,
                        "height": height,
                        "model": model,
                        "nologo": "true",
                        "seed": seed,
                    }
                )
                url = f"https://image.pollinations.ai/prompt/{quote(short_prompt)}?{params}"
                req = Request(url, headers={"User-Agent": "KindleAICanvas/2.2"})
                with urlopen(req, timeout=45) as resp:
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    data = resp.read()
                    if not ctype.startswith("image/") or len(data) < 2000:
                        raise RuntimeError(f"Pollinations returned non-image response ({ctype or 'unknown'})")
                    return data
            except Exception as exc:
                last_err = exc
                print(f"[Pollinations WARN] model={model} failed: {exc}")
        raise last_err or RuntimeError("Pollinations image generation failed")

    def _http_post_json(self, url: str, headers: dict, payload: dict, timeout: int = 60) -> dict:
        body = json.dumps(payload).encode("utf-8")
        req = Request(url, data=body, headers=headers, method="POST")
        try:
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            detail = ""
            try:
                detail = err.read().decode("utf-8", errors="ignore")[:350]
            except Exception:
                pass
            raise RuntimeError(f"HTTP {err.code}: {detail or err.reason}") from err

    def _gemini_model_url(self, model: str, action: str) -> str:
        clean_model = model.removeprefix("models/")
        if self.is_vertex_express:
            base = self.base_url
            if "aiplatform.googleapis.com" not in base.lower():
                base = "https://aiplatform.googleapis.com/v1/publishers/google"
            if not base.endswith("/publishers/google"):
                base = base.rstrip("/") + "/publishers/google"
            return f"{base}/models/{clean_model}:{action}"
        return f"{self.base_url}/models/{clean_model}:{action}"

    # ---------------- Native Google Gemini / Vertex Express REST helpers ----------------
    def _gemini_generate(
        self,
        model: str,
        parts: list[dict],
        system_instruction: str = "",
        want_image: bool = False,
        json_mode: bool = False,
        temperature: float = 0.85,
        timeout: int = 90,
    ) -> dict:
        url = self._gemini_model_url(model, "generateContent")
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
            "User-Agent": "KindleAICanvas/3.5",
        }
        payload: dict = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": temperature},
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if json_mode and not want_image:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        if want_image:
            payload["generationConfig"]["responseModalities"] = ["TEXT", "IMAGE"]
        return self._http_post_json(url, headers, payload, timeout=timeout)

    def _extract_gemini_text_and_image(self, data: dict) -> tuple[str, Optional[bytes]]:
        texts: list[str] = []
        img_bytes: Optional[bytes] = None
        for cand in data.get("candidates") or []:
            content = cand.get("content") or {}
            for part in content.get("parts") or []:
                if part.get("text"):
                    texts.append(part["text"])
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data") and img_bytes is None:
                    img_bytes = base64.b64decode(inline["data"])
        return "\n".join(texts).strip(), img_bytes

    def _gemini_imagen_predict(self, model: str, prompt: str) -> Optional[bytes]:
        url = self._gemini_model_url(model, "predict")
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
            "User-Agent": "KindleAICanvas/2.1",
        }
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": "3:4"},
        }
        data = self._http_post_json(url, headers, payload, timeout=90)
        preds = data.get("predictions") or []
        if preds and preds[0].get("bytesBase64Encoded"):
            return base64.b64decode(preds[0]["bytesBase64Encoded"])
        return None

    # ---------------- OpenAI-compatible helpers ----------------
    def _openai_post(self, endpoint: str, payload: dict, timeout: int = 60) -> dict:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "KindleAICanvas/2.1",
        }
        return self._http_post_json(f"{self.base_url}{endpoint}", headers, payload, timeout=timeout)

    # ---------------- Public Unified API ----------------
    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.85,
        json_mode: bool = False,
    ) -> Optional[str]:
        if not self.has_text:
            return None
        try:
            if self.is_gemini:
                # Live-verified 2026 fallback chain (retired 2.5-flash-lite & 2.0-flash removed)
                candidates = list(
                    dict.fromkeys(
                        [
                            self.text_model,
                            "gemini-3.5-flash-lite",
                            "gemini-3.1-flash-lite",
                            "gemini-3.8-flash",
                        ]
                    )
                )
                last_err: Optional[Exception] = None
                for idx, cand_model in enumerate(candidates):
                    for attempt in range(2):
                        try:
                            data = self._gemini_generate(
                                cand_model,
                                parts=[{"text": user_prompt}],
                                system_instruction=system_prompt,
                                json_mode=json_mode,
                                temperature=temperature,
                                timeout=60,
                            )
                            txt, _ = self._extract_gemini_text_and_image(data)
                            if txt:
                                if idx > 0:
                                    print(f"[AI Text INFO] Switched to fallback model: {cand_model}")
                                return txt
                        except Exception as exc:
                            last_err = exc
                            msg = str(exc)
                            # Retry transient 429/500/502/503/504/timeout once before falling back
                            is_transient = any(
                                code in msg
                                for code in ("HTTP 429", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504", "timed out", "timeout")
                            )
                            is_missing = "HTTP 404" in msg
                            if is_missing:
                                break
                            if is_transient and attempt == 0:
                                wait_s = 3.0 if "HTTP 429" in msg else 2.0
                                print(f"[AI Text WARN] {cand_model} transient error ({msg[:90]}), retrying in {wait_s:.0f}s...")
                                time.sleep(wait_s)
                                continue
                            if is_transient:
                                print(f"[AI Text WARN] {cand_model} unavailable, trying next fallback model...")
                                break
                            raise
                if last_err:
                    print(f"[AI Text WARN] All Gemini models failed: {last_err}")
                return None

            data = self._openai_post(
                "/chat/completions",
                {
                    "model": self.text_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": 1800,
                },
                timeout=45,
            )
            return data["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            print(f"[AI Text WARN] Fallback to built-in text: {exc}")
            return None

    def generate_json(self, system_prompt: str, user_prompt: str) -> Optional[dict]:
        raw = self.generate_text(
            system_prompt + "\n请严格只输出合法的 JSON 对象，不要包含 Markdown 代码块或任何多余说明。",
            user_prompt,
            json_mode=True,
        )
        return _parse_json_block(raw or "")

    def analyze_image_caption(
        self,
        raw_image_bytes: bytes,
        vibe: str = "wongkarwai",
        extra_hint: str = "",
    ) -> dict:
        """Use Vision LLM (Gemini or OpenAI-compatible) to inspect a photo and craft title + caption."""
        if not self.has_vision:
            raise RuntimeError("请先在上方「AI 接口设置」中填入 Gemini API Key (AI_API_KEY)！")

        vibe_cfg = CAPTION_VIBES.get(vibe, CAPTION_VIBES["wongkarwai"])
        jpeg_b64 = _compress_jpeg_b64(raw_image_bytes, max_side=896)
        hint_line = f"\n用户补充意图：{extra_hint}" if extra_hint.strip() else ""

        prompt = (
            f"请仔细观察这张照片的构图、主体、人物/宠物神态、光影和氛围。{hint_line}\n"
            f"文案风格要求：{vibe_cfg['instruction']}\n"
            "请严格只输出一个合法的 JSON 对象（不要 Markdown 代码块），包含以下 3 个字段：\n"
            '1. "title": 极简作品标题（4-10字，中文或极简英文均可）\n'
            '2. "caption": 配在墨水屏海报底部的金句/电影台词/短诗（14-36字，紧扣照片画面细节）\n'
            '3. "visual_description": 用英文详细客观描述画面主体、姿态、构图、服饰/细节与背景（50-90词，用于后续 AI 风格重绘）'
        )

        model = self.vision_model or self.text_model
        if self.is_gemini:
            last_err: Optional[Exception] = None
            data = None
            for cand_model in dict.fromkeys([model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]):
                try:
                    data = self._gemini_generate(
                        cand_model,
                        parts=[
                            {"text": prompt},
                            {"inlineData": {"mimeType": "image/jpeg", "data": jpeg_b64}},
                        ],
                        temperature=0.85,
                        timeout=60,
                    )
                    break
                except Exception as exc:
                    last_err = exc
                    if "HTTP 429" not in str(exc) and "HTTP 404" not in str(exc):
                        raise
            if data is None:
                raise last_err or RuntimeError("Gemini vision request failed")
            raw, _ = self._extract_gemini_text_and_image(data)
        else:
            data = self._openai_post(
                "/chat/completions",
                {
                    "model": model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{jpeg_b64}"}},
                            ],
                        }
                    ],
                    "temperature": 0.85,
                    "max_tokens": 500,
                },
                timeout=60,
            )
            raw = data["choices"][0]["message"]["content"].strip()

        parsed = _parse_json_block(raw)
        if not parsed:
            return {
                "title": "光影瞬间",
                "caption": (raw or "定格此刻的光影")[:48],
                "visual_description": "a poetic artistic scene",
            }
        return {
            "title": str(parsed.get("title", "光影瞬间")).strip(),
            "caption": str(parsed.get("caption", "")).strip(),
            "visual_description": str(parsed.get("visual_description", "")).strip(),
        }

    def generate_image(
        self,
        prompt: str,
        size: str = "768x1024",
        ref_image_bytes: Optional[bytes] = None,
    ) -> Optional[bytes]:
        if not self.has_image:
            return None

        if self.image_model.lower().startswith("pollinations"):
            return self._pollinations_generate(prompt, width=600, height=800)

        if self.is_gemini:
            try:
                # Support both Gemini native image models (gemini-2.5-flash-image) and Imagen models (imagen-*)
                if self.image_model.lower().startswith("imagen"):
                    return self._gemini_imagen_predict(self.image_model, prompt)

                parts: list[dict] = []
                if ref_image_bytes:
                    jpeg_b64 = _compress_jpeg_b64(ref_image_bytes, max_side=896)
                    parts.append({"inlineData": {"mimeType": "image/jpeg", "data": jpeg_b64}})
                    parts.append(
                        {
                            "text": (
                                "Transform and repaint the provided photo faithfully into a vertical 3:4 portrait artwork. "
                                "Keep the main subject, pose, facial expression, and composition recognizable, "
                                f"while completely re-rendering it in this exact artistic style: {prompt}"
                            )
                        }
                    )
                else:
                    parts.append({"text": f"Generate a vertical 3:4 portrait artwork in this style: {prompt}"})

                data = self._gemini_generate(
                    self.image_model,
                    parts=parts,
                    want_image=True,
                    temperature=0.9,
                    timeout=120,
                )
                _, img_bytes = self._extract_gemini_text_and_image(data)
                if img_bytes:
                    return img_bytes
            except Exception as exc:
                # Auto-fallback to free Pollinations FLUX if Gemini free-tier image quota is 0 (HTTP 429)
                if "HTTP 429" in str(exc) or "quota" in str(exc).lower():
                    print(f"[AI Image INFO] Gemini image quota limited ({exc}), auto-switching to free Pollinations FLUX!")
                    return self._pollinations_generate(prompt, width=600, height=800)
                raise

        # OpenAI-compatible image generation
        def _call_gen(include_ref: bool) -> Optional[bytes]:
            body: dict = {"model": self.image_model, "prompt": prompt, "n": 1}
            if "siliconflow" in self.base_url.lower():
                body["image_size"] = size
            else:
                body["size"] = size
            if include_ref and ref_image_bytes:
                body["image"] = f"data:image/jpeg;base64,{_compress_jpeg_b64(ref_image_bytes, max_side=768)}"

            data = self._openai_post("/images/generations", body, timeout=120)
            items = data.get("images") or data.get("data") or []
            if not items:
                return None
            first = items[0]
            if first.get("b64_json"):
                return base64.b64decode(first["b64_json"])
            if first.get("url"):
                req = Request(first["url"], headers={"User-Agent": "KindleAICanvas/2.1"})
                with urlopen(req, timeout=60) as img_resp:
                    return img_resp.read()
            return None

        if ref_image_bytes:
            try:
                res = _call_gen(include_ref=True)
                if res:
                    return res
            except Exception as exc:
                print(f"[AI Img2Img INFO] Falling back to prompt-guided repaint: {exc}")

        return _call_gen(include_ref=False)

    def repaint_or_imagine(
        self,
        style_key: str = "ukiyoe",
        user_idea: str = "",
        vibe: str = "wongkarwai",
        ref_image_bytes: Optional[bytes] = None,
    ) -> dict:
        """End-to-end AI stylization: native photo-to-art repaint OR brand-new text-to-art."""
        if not self.has_image:
            raise RuntimeError("请先在上方「AI 接口设置」中填入 AI_API_KEY 和生图模型 (AI_IMAGE_MODEL)！")

        style_cfg = AI_ART_STYLES.get(style_key, AI_ART_STYLES["ukiyoe"])
        title = ""
        caption = ""
        subject_en = ""

        if ref_image_bytes and self.has_vision:
            analyzed = self.analyze_image_caption(ref_image_bytes, vibe=vibe, extra_hint=user_idea)
            title = analyzed["title"]
            caption = analyzed["caption"]
            subject_en = analyzed["visual_description"]
            extra_en = f"Additional user instruction: {user_idea}. " if user_idea.strip() else ""
            final_prompt = f"{extra_en}{subject_en}, {style_cfg['prompt']}"
        else:
            idea = user_idea.strip() or "一座海边孤寂的灯塔与划过夜空的流星"
            vibe_cfg = CAPTION_VIBES.get(vibe, CAPTION_VIBES["wongkarwai"])
            brief = self.generate_json(
                system_prompt="你是顶级黑白艺术画框总监，擅长把简短中文灵感扩展为极具张力的英文绘画提示词和诗意中文文案。",
                user_prompt=(
                    f"用户灵感：{idea}\n"
                    f"目标艺术风格：{style_cfg['label']}\n"
                    f"文案风格：{vibe_cfg['instruction']}\n"
                    "请返回 JSON，包含：\n"
                    '1. "title": 极简中文标题（4-10字）\n'
                    '2. "caption": 底部诗意台词/题跋（14-34字）\n'
                    '3. "subject_en": 极具画面感的英文主体与构图描述（40-70词，不要包含文字要求）'
                ),
            )
            if brief:
                title = str(brief.get("title", idea[:8])).strip()
                caption = str(brief.get("caption", "")).strip()
                subject_en = str(brief.get("subject_en", idea)).strip()
            else:
                title = idea[:8]
                caption = idea
                subject_en = idea
            final_prompt = f"{subject_en}, {style_cfg['prompt']}"

        img_bytes = self.generate_image(
            prompt=final_prompt,
            size="768x1024",
            ref_image_bytes=ref_image_bytes,
        )
        if not img_bytes:
            raise RuntimeError("生图接口未返回有效图片，请检查 API Key、代理网络和 AI_IMAGE_MODEL 设置。")

        return {
            "image_bytes": img_bytes,
            "title": title,
            "caption": caption,
            "prompt": final_prompt,
        }
