import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import random
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from quality import refine, regional_guidance, structural_anchor
import studio
import retouch

from anima_presets import (
    ACTIONS, ANIME_CHARACTERS, ANIME_SERIES, DEFAULT_HOSIERY, EXPRESSIONS, EXTRA_CHARACTERS, FACIAL_DETAILS,
    HOSIERY, KYOANI_CHARACTERS, KYOANI_SERIES, OUTFITS, SCENES, STYLES,
)


ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "local.json"
BINDINGS = ROOT / "bindings.json"
settings = json.loads(CONFIG.read_text(encoding="utf-8-sig")) if CONFIG.exists() else {}
INSTALL = Path(settings.get("comfy", ROOT / "ComfyUI"))
OUTPUT = Path(settings.get("output", ROOT / "generated" / "anima"))
LOG = OUTPUT / "comfyui.log"
REFERENCE_INPUT = OUTPUT.parent / ".anima-reference-input"
CHARACTER_LIBRARY = Path(__file__).resolve().with_name("anima-characters.json")
PORT = int(settings.get("port", 8192))
EXTERNAL_COMFY = bool(settings.get("external_comfy", False))
COMFY_URL = str(settings.get("comfy_url") or "").strip().rstrip("/")
ADDRESS = COMFY_URL if EXTERNAL_COMFY and COMFY_URL else f"http://127.0.0.1:{PORT}"
TRANSLATOR = INSTALL / "prompt-translation" / "opus-mt-zh-en"


def ai_dir():
    """Return writable NekoCanvas-AI directory even when connected to an external ComfyUI."""
    if not EXTERNAL_COMFY and INSTALL.is_dir():
        return INSTALL / "NekoCanvas-AI"
    return OUTPUT.parent / "NekoCanvas-AI"


def resolve_comfy_python(install=None, cfg=None):
    """Locate the Python executable for a local ComfyUI install (.venv or python_embeded)."""
    base = Path(install) if install is not None else INSTALL
    conf = settings if cfg is None else cfg
    candidates = []
    explicit = str((conf or {}).get("comfy_python") or "").strip()
    if explicit:
        candidates.append(Path(explicit))
    candidates.extend([
        base / ".venv" / "Scripts" / "python.exe",
        base.parent / "python_embeded" / "python.exe",
        base / "python_embeded" / "python.exe",
    ])
    for cand in candidates:
        if cand.is_file():
            return cand
    raise RuntimeError(
        "未找到 ComfyUI 的 Python 解释器（已检查 comfy_python、.venv 和 python_embeded），"
        "请重新接入或在 local.json 中指定 comfy_python。"
    )


def upload_image(path, subfolder="nekocanvas"):
    """Upload an image to ComfyUI's /upload/image endpoint (for external ComfyUI instances)."""
    import uuid

    path = Path(path)
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in (("subfolder", subfolder), ("overwrite", "true"), ("type", "input")):
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8")
        )
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{path.name}"\r\n'
        f"Content-Type: image/png\r\n\r\n".encode("utf-8")
        + path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    req = Request(
        f"{ADDRESS}/upload/image",
        data=b"".join(parts),
        method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urlopen(req, timeout=30) as response:
        info = json.loads(response.read().decode("utf-8"))
    sub = info.get("subfolder") or ""
    return f"{sub}/{info['name']}" if sub else info["name"]


def model_available(kind, name):
    """Inspect the server that will actually run this workflow."""
    if not EXTERNAL_COMFY:
        return (INSTALL / "models" / kind / name).is_file()
    route_map = {
        "diffusion_models": ("/object_info/UNETLoader", "UNETLoader", "unet_name"),
        "loras": ("/object_info/LoraLoader", "LoraLoader", "lora_name"),
        "text_encoders": ("/object_info/CLIPLoader", "CLIPLoader", "clip_name"),
        "vae": ("/object_info/VAELoader", "VAELoader", "vae_name"),
    }
    spec = route_map.get(kind)
    if not spec:
        return False
    route, cls, field = spec
    try:
        info = request(route)
        names = info[cls]["input"]["required"][field][0]
        return name in names
    except (OSError, KeyError, ValueError, TypeError, IndexError, RuntimeError):
        return False
FAST_MODEL = "anima-turbo-v1.1.safetensors"
FINE_MODEL = "anima-aesthetic-v1.1.safetensors"
REFERENCE_MODEL = "anima-base-v1.0.safetensors"
REFERENCE_ADAPTER = "snapref_v2s_pre1_fp8.safetensors"
FIDELITY = {"自由发挥": 0.45, "均衡": 0.8, "紧跟参考": 1.0}
REFERENCE_MODES = {"角色": "char", "角色和画风": "cs", "仅画风": "style"}
POSITIVE_DEFAULT = (
    "masterpiece, best quality, score_9, score_8, score_7, year 2025, newest, highres, "
    "absurdres, very aesthetic, scenery"
)
NEGATIVE_DEFAULT = (
    "worst quality, low quality, early, old, score_1, score_2, score_3, cartoon, graphic, "
    "painting, crayon, graphite, abstract, glitch, deformed, mutated, ugly, disfigured, "
    "long body, bad anatomy, bad hands, missing fingers, extra fingers, extra digits, "
    "fewer digits, cropped, very displeasing, artist name, blurry, jpeg artifacts, lowres, censor"
)
FAST = "快速预览"
FINE = "精细插画"
RECOMMENDED = "Anima 推荐"
CUSTOM = "我的原有预设"
CHARACTER_QUALIFIERS = {
    ("rem", "re:zero"): "re:zero",
    ("ram", "re:zero"): "re:zero",
    ("emilia", "re:zero"): "re:zero",
    ("violet evergarden", "violet evergarden"): "character",
    ("tooru", "kobayashi-san chi no maidragon"): "maidragon",
    ("kobayashi", "kobayashi-san chi no maidragon"): "maidragon",
    ("elma", "kobayashi-san chi no maidragon"): "maidragon",
    ("power", "chainsaw man"): "chainsaw man",
    ("makima", "chainsaw man"): "chainsaw man",
    ("denji", "chainsaw man"): "chainsaw man",
    ("rupa", "girls band cry"): "girls band cry",
}
MALE_CHARACTERS = frozenset({
    "jiyan", "oreki houtarou", "fukube satoshi", "oouji mochizou",
    "gilbert bougainvillea", "nanase haruka", "tachibana makoto",
    "ishida shouya", "mlynar", "silverash", "logos", "gojou wakana",
    "kirigaya kazuto", "ikari shinji", "gojou satoru", "itadori yuuji",
    "fushiguro megumi", "denji", "hoshino aquamarine", "kamado tanjirou",
    "tomioka giyuu", "shirogane miyuki", "loid forger",
})
ASPECT_SIZES = {
    "square": ((1152, 1152), (960, 960)),
    "landscape": ((1440, 960), (1152, 768)),
    "wide": ((1536, 864), (1280, 720)),
    "portrait": ((960, 1440), (768, 1152)),
    "tall": ((864, 1536), (720, 1280)),
}
STYLE_CONFLICT_RE = re.compile(
    r"\b(?:cel shading|monochrome|manga|watercolor|retro anime|gouache|storybook|"
    r"sketch|oil painting|pixel art|flat color|linework|painterly|cinematic anime)\b",
    re.I,
)


def _is_male(name, features=""):
    return name in MALE_CHARACTERS or bool(re.search(r"\b(?:tall |young )?(?:man|boy)\b", features, re.I))


def _count_tags(characters):
    """Return Danbooru subject-count tags matching character genders."""
    if not characters:
        return []
    boys = sum(1 for row in characters if _is_male(row[0], row[2] if len(row) > 2 else ""))
    girls = len(characters) - boys
    tags = []
    if girls:
        tags.append(f"{girls}girl" if girls == 1 else f"{girls}girls")
    if boys:
        tags.append(f"{boys}boy" if boys == 1 else f"{boys}boys")
    return tags


def _has_explicit_style(text):
    lower = text.lower()
    if STYLE_CONFLICT_RE.search(lower) or _has_artist_tag(text):
        return True
    return any(val.lower() in lower for val in STYLES.values())


ARTIST_TAG_RE = re.compile(r"(?:^|[\s,(])(@[a-z0-9_]+(?:\([a-z0-9_]+\))?)", re.I)
_LORA_META_CACHE = {}


def _has_artist_tag(text):
    return bool(ARTIST_TAG_RE.search(text or ""))


def _style_lora_active(loras):
    for item in loras or ():
        kind = str(item.get("kind") or item.get("category") or "").lower()
        name = str(item.get("name") or "").lower()
        if kind in ("style", "画风"):
            return True
        if any(tok in name for tok in ("style", "aniart", "watercolor", "hiroki", "meion", "zzz", "tcg", "lokr")):
            return True
    return False


def _lora_needs_clip(name):
    path = INSTALL / "models" / "loras" / name
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        return False
    key = (str(path), stamp)
    if key in _LORA_META_CACHE:
        return _LORA_META_CACHE[key]
    try:
        import catalog
        needs = bool(catalog.inspect_lora(path).get("needs_clip"))
    except Exception:
        needs = False
    if len(_LORA_META_CACHE) > 64:
        _LORA_META_CACHE.clear()
    _LORA_META_CACHE[key] = needs
    return needs


def _normalize_loras(loras, lora="", strength=0.65, trigger=""):
    items = []
    for raw in loras or ():
        if not isinstance(raw, dict) or not raw.get("name"):
            continue
        items.append({
            "name": str(raw["name"]),
            "strength": float(raw.get("strength", 0.65)),
            "trigger": str(raw.get("trigger") or "").strip(),
            "kind": str(raw.get("kind") or raw.get("category") or ""),
        })
    if not items and lora:
        items.append({"name": str(lora), "strength": float(strength), "trigger": str(trigger or "").strip(), "kind": ""})
    # Deduplicate keeping order, cap at 3 stacked LoRAs; apply detail/style first, character last.
    dedup, seen = [], set()
    for it in items:
        if it["name"] not in seen:
            seen.add(it["name"])
            dedup.append(it)
    order = {"增强": 0, "detail": 0, "画风": 1, "style": 1, "": 2, "角色": 3, "character": 3}
    dedup.sort(key=lambda it: order.get(it["kind"].lower(), 2))
    return dedup[:3]


def _merge_unique_terms(*groups):
    seen = set()
    merged = []
    for group in groups:
        if not group:
            continue
        for item in re.split(r",\s*", group):
            cleaned = item.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                merged.append(cleaned)
    return ", ".join(merged)

CHARACTERS = (
    ("togawa sakiko", "bang dream!", ("丰川祥子", "豐川祥子", "sakiko togawa"),
     "long pale blue hair, side braids, low black hair ribbons, amber eyes"),
    ("chihaya anon", "bang dream!", ("千早爱音", "千早愛音", "anon chihaya"),
     "long pastel pink hair, light gray eyes"),
    ("nagasaki soyo", "bang dream!", ("长崎素世", "長崎素世", "長崎そよ", "soyo nagasaki"),
     "long light brown hair, blue eyes"),
    ("wakaba mutsumi", "bang dream!", ("若叶睦", "若葉睦", "mutsumi wakaba"),
     "long pale mint-green hair, golden eyes"),
    ("misumi uika", "bang dream!", ("三角初华", "三角初華", "uika misumi"),
     "shoulder-length blonde hair with pink tips, violet eyes"),
    ("yahata umiri", "bang dream!", ("八幡海铃", "八幡海鈴", "巴潘海玲", "八幡海玲", "umiri yahata"),
     "shoulder-length black hair with outward tips, side-swept bangs, sharp turquoise eyes"),
    ("shiina taki", "bang dream!", ("椎名立希", "追名丽西", "追名立希", "taki shiina"),
     "long dark hair with a purple tint, violet eyes, beauty mark under her left eye"),
    ("takamatsu tomori", "bang dream!", ("高松灯", "高松燈", "tomori takamatsu"),
     "short ash-gray bob, long side bangs, muted rose-gold eyes"),
    ("amiya", "arknights", ("阿米娅", "阿米婭", "阿米亚", "アーミヤ"),
     "long brown hair, blue eyes, two tall upright brown rabbit-like ears with dark tips"),
    ("exusiai", "arknights", ("能天使", "蕾缪乐", "蕾繆樂", "エクシア"),
     "short red hair, amber eyes, floating luminous halo, detached angular luminous wings"),
    ("lemuen", "arknights", ("蕾缪安", "蕾繆安", "雷妙安", "雷缪安", "レミュアン"),
     "long pale pink hair, rose-colored eyes, floating halo"),
) + EXTRA_CHARACTERS + KYOANI_CHARACTERS + ANIME_CHARACTERS
VISUAL_TERMS = (
    ("振袖", "日本长袖和服", "long-sleeved furisode kimono"),
    ("巫女服", "日本神社的白色上衣和红色长裙", "shrine maiden outfit, white kosode and red hakama"),
    ("正面全身", "从正面看到整个人，包括脚", "front view, full body, feet fully in frame"),
    ("脚下留空", "脚下留空", "visible ground below both feet"),
    ("紫藤", "紫藤", "wisteria blossoms"),
    ("折扇", "可以折叠的扇子", "folding fan"),
    ("斑驳光影", "树叶间的阳光和阴影", "dappled sunlight"),
)
SHORT_PHRASES = {
    "正面全身": "front view, full body",
    "鞋子完整入镜": "both shoes fully visible",
    "脚下留空": "visible ground below both feet",
    "深蓝色风衣": "navy trench coat",
    "棕色短靴": "brown ankle boots",
    "左手垂握收拢的黄伞": "her left hand grips a closed yellow umbrella pointed toward the ground",
    "右手把红书抱在胸前": "her right hand holds a red book against her chest",
    "雨后石板街": "wet cobblestone street after rain",
}


@lru_cache(maxsize=1)
def load_translator():
    from transformers import MarianMTModel, MarianTokenizer

    tokenizer = MarianTokenizer.from_pretrained(TRANSLATOR, local_files_only=True)
    model = MarianMTModel.from_pretrained(TRANSLATOR, local_files_only=True)
    return tokenizer, model


def tidy_prompt(text, protected=(), multi=False):
    """Expand only exact, unambiguous labels. Leave free prose and preset lines intact."""
    mapping = {"全身": "full body, feet visible", "半身": "upper body", "特写": "close-up",
               "自然光": "natural light", "黄昏": "at sunset", "逆光": "backlighting",
               "正面": "front view", "平视": "eye level", "柔光": "soft lighting",
               "看向镜头": "looking at viewer", "头摆正": "head upright",
               "双脚完整": "both feet fully visible", **SHORT_PHRASES}
    aliases = {}
    for catalog in ((SCENES, STYLES) if multi else
                    (SCENES, STYLES, OUTFITS, ACTIONS, EXPRESSIONS, FACIAL_DETAILS, HOSIERY)):
        for label, fragment in catalog.items():
            for key in {label, label.split(" · ")[-1]}:
                aliases.setdefault(key, set()).add(fragment)
    mapping.update({key: next(iter(items)) for key, items in aliases.items() if len(items) == 1})
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line not in protected:
            pieces = [word.strip() for word in re.split("[，、；]", line) if word.strip()]
            if pieces and all(word in mapping for word in pieces):
                lines.extend(mapping[word] for word in pieces)
                continue
        lines.append(line)
    return "\n".join(dict.fromkeys(lines))


def translate_caption(text, report):
    if not re.search(r"[\u3400-\u9fff]", text):
        return text
    try:
        import torch
        report("正在本地整理中文提示词…")
        tokenizer, model = load_translator()
    except ImportError as exc:
        raise ValueError(
            "当前轻量运行环境未安装本地翻译组件（torch/transformers），"
            "请使用对话里的本地千问助手或直接输入英文描述。"
        ) from exc
    tokens = tokenizer(text, return_tensors="pt")
    if tokens.input_ids.shape[-1] > 512:
        raise ValueError("提示词太长，请把人物、服装、动作和场景浓缩为几句。")
    with torch.inference_mode():
        output = model.generate(**tokens)
    return tokenizer.decode(output[0], skip_special_tokens=True)


def load_character_library():
    try:
        return json.loads(CHARACTER_LIBRARY.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save_character(name, english, series, features):
    if not all((name, english, series, features)):
        raise ValueError("请填写角色名、英文名、作品和辨识特征。")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._'’\-]*", english):
        raise ValueError("英文名请填拉丁字母拼写，例如 Shiina Taki。")
    library = load_character_library()
    library[name] = {"english": " ".join(english.lower().replace("_", " ").split()),
                     "series": series, "features": features}
    pending = CHARACTER_LIBRARY.with_suffix(".json.tmp")
    pending.write_text(json.dumps(library, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.replace(CHARACTER_LIBRARY)


def character_tag(name, series):
    qualifier = series if series in ("arknights", "wuthering waves") else CHARACTER_QUALIFIERS.get((name, series))
    # ComfyUI otherwise reads parentheses as prompt weighting syntax.
    return rf"{name} \({qualifier}\)" if qualifier else name


def prepare_prompt(prompt, mode, report, reference_mode=None, preset=RECOMMENDED, selected_role=None, style_active=False):
    matched_characters = {}
    descriptions = []
    profiles = {}
    for name, profile in load_character_library().items():
        profiles.setdefault(profile["english"], (profile["series"], [], profile["features"]))[1].append(name)
    for character, series, aliases, features in CHARACTERS:
        if character in profiles:
            profiles[character][1].extend(aliases)
        else:
            profiles[character] = (series, aliases, features)
    if selected_role:
        if selected_role not in profiles:
            raise ValueError("角色资料已变化，请重新选择角色")
        series,aliases,features=profiles[selected_role]
        profiles={selected_role:(series,aliases,features)}
        matched_characters[selected_role]=(selected_role,series,features)
    alias_index = {}
    for character, (series, aliases, features) in profiles.items():
        for name in (character, *aliases):
            alias_index.setdefault(name.casefold(), (character, series, features))
    variants = []
    for name in sorted(alias_index, key=len, reverse=True):
        escaped = re.escape(name)
        if name == "power":
            escaped = r"(?m:^[ \t]*power(?=[ \t]*(?:$|,|，)))"
        elif name.isascii():
            escaped = rf"(?a:(?<![a-z0-9]){escaped}(?![a-z0-9]))"
        elif len(name) == 1:
            escaped = rf"(?<!\w){escaped}(?!\w)"
        variants.append(escaped)

    def replace_alias(match):
        profile = alias_index.get(match[0].strip().casefold())
        if profile is None:
            return match[0]
        character = profile[0]
        matched_characters.setdefault(character, profile)
        return character.title()

    # Match each mention once so an alter name cannot also select its base operator.
    prompt = re.sub("|".join(variants), replace_alias, prompt, flags=re.IGNORECASE)
    characters = list(matched_characters.values())
    prompt = prompt.replace("明日方舟", "Arknights").replace("邦邦", "BanG Dream!").replace("鸣潮", "Wuthering Waves")
    if re.search(r"[\u3400-\u9fff]", prompt):
        lines = [line.strip() for line in prompt.splitlines() if line.strip()]
        english_lines = [line for line in lines if not re.search(r"[\u3400-\u9fff]", line)]
        chinese_text = "\n".join(line for line in lines if re.search(r"[\u3400-\u9fff]", line))
        clauses = [part.strip() for part in re.split(r"[，。；\n]+", chinese_text) if part.strip()]
        exact = []
        remaining = []
        for part in clauses:
            if part in SHORT_PHRASES:
                exact.append(SHORT_PHRASES[part])
            else:
                remaining.append(part)
        prompt = "，".join(remaining)
        descriptions.extend(exact)
        for term, phrasing, description in VISUAL_TERMS:
            if term in prompt and not re.search(r"(?:不要|不穿|不拿|没有|避免)[^，。；,.;]{0,8}" + term, prompt):
                descriptions.append(description)
                prompt = prompt.replace(term, phrasing)
        prompt = ", ".join(filter(None, (*english_lines, translate_caption(prompt, report))))
    active_style = style_active or _has_artist_tag(prompt)
    if mode == FINE and reference_mode not in ("cs", "style") and preset == CUSTOM and not active_style:
        if not _has_explicit_style(prompt):
            descriptions.append(
                "painterly anime illustration, softly blended shadows, subtle reflected colors, "
                "fine fabric textures, soft edges in the background, atmospheric depth"
            )
    if active_style and preset == CUSTOM:
        quality = "masterpiece, best quality, highres, absurdres"
    else:
        quality = POSITIVE_DEFAULT if preset == CUSTOM else (
            "masterpiece, best quality" if mode == FINE and not reference_mode else "masterpiece, best quality, score_7"
        )
    tags = [quality, "safe"]
    has_count_in_prompt = bool(re.search(r"\b[1-9](?:girl|boy)s?\b", prompt, re.I))
    if len(characters) == 1 and not re.search(
            r"\b(?:couple|group|duo|crowd|people|friends|together|[2-9](?:girls|boys))\b", prompt, re.I):
        if not has_count_in_prompt:
            tags.extend(_count_tags(characters))
        tags.append("solo")
    if "full body" in prompt.lower() or any("full body" in term for term in descriptions):
        tags.extend(["full body", "feet in frame"])
    if (re.search(r"\b(?:close[- ]?up|upper body|portrait|head and shoulders)\b", prompt, re.I)
            and not re.search(r"\b(?:back to viewer|from behind|back view)\b", prompt, re.I)):
        if not re.search(r"\b(?:closed eyes|eyes closed)\b", prompt, re.I):
            descriptions.append("expressive detailed eyes")
        descriptions.append("delicate facial features, fine hair strands, soft bokeh background, subject focus")
    if characters and reference_mode not in ("cs", "char"):
        characters = [(name, translate_caption(series, report).strip(".。").lower(),
                       translate_caption(features, report).strip(".。")) for name, series, features in characters]
        tags.extend(character_tag(name, series) for name, series, _ in characters)
        tags.extend(dict.fromkeys(series for _, series, _ in characters))
        if len(characters) == 1:
            tags.append(characters[0][2])
    tags.append("anime illustration")
    tags.extend(dict.fromkeys(descriptions))
    caption_lines = []
    for line in prompt.splitlines():
        item = line.strip(" ,，.。")
        if not item:
            continue
        if selected_role and len(characters) == 1 and item.casefold() == characters[0][0].casefold():
            continue
        caption_lines.append(item)
    caption = ", ".join(dict.fromkeys(caption_lines))
    caption = re.sub(r"\.{2,}", ".", caption).strip(" ,，.。")
    if len(characters) > 1 and reference_mode not in ("cs", "char"):
        profiles = [f"{name.title()} has {features}." for name, _, features in characters]
        caption = " ".join([*profiles, caption]).strip()
    return ", ".join(tags) + (f". {caption}" if caption else "") + ". No text, logo, or watermark."


def negative_prompt(mode, reference_mode, preset):
    if preset == CUSTOM:
        return NEGATIVE_DEFAULT
    terms = "worst quality, low quality, blurry, jpeg artifacts, chromatic aberration, bad anatomy, text, watermark"
    if mode == FINE and not reference_mode:
        return terms
    return terms + ", score_1, score_2, score_3"


def request(route, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = Request(ADDRESS + route, body, {"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=5) as response:
            return json.load(response)
    except HTTPError as error:
        if route != "/prompt":
            raise
        details = json.load(error)
        fault = details.get("error", {})
        messages = [issue.get("message", "") + " " + issue.get("details", "")
                    for node in details.get("node_errors", {}).values()
                    for issue in node.get("errors", [])]
        bad = set(details.get("node_errors") or {})
        if (error.code == 400 and bad and bad <= {"620","621","622","623","624","625","626","630","631","632","633","634","635","636","637"}
                and "622" in (data or {}).get("prompt", {})):
            from duet_control import ControlRejected
            raise ControlRejected("\n".join(messages)) from error
        raise RuntimeError("\n".join([fault.get("message", "生成任务提交失败"), *messages])) from error


def start_comfy(report):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    REFERENCE_INPUT.mkdir(parents=True, exist_ok=True)
    try:
        request("/system_stats")
        return
    except URLError:
        pass
    if EXTERNAL_COMFY:
        raise RuntimeError(f"未检测到外部 ComfyUI 服务（{ADDRESS}），请先启动你的 ComfyUI 后重试。")
    report("正在启动本地 ComfyUI…")
    python = resolve_comfy_python()
    cmd = [
        str(python),
        "-u", "main.py", "--listen", "127.0.0.1", "--port", str(PORT),
        "--offline", "--disable-all-custom-nodes", "--disable-auto-launch",
        "--whitelist-custom-nodes", "snapref",
        "--output-directory", str(OUTPUT),
        "--input-directory", str(REFERENCE_INPUT),
    ]
    extra_args = settings.get("comfy_args")
    if isinstance(extra_args, list) and all(isinstance(x, str) and x.strip() for x in extra_args):
        cmd.extend(extra_args)
    env = os.environ.copy()
    extra_env = settings.get("comfy_env")
    if isinstance(extra_env, dict):
        env.update({str(k): str(v) for k, v in extra_env.items()})
    with LOG.open("ab") as log:
        process = subprocess.Popen(
            cmd,
            cwd=INSTALL, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    for _ in range(180):
        if process.poll() is not None:
            raise RuntimeError(f"ComfyUI 启动失败，请查看日志\n{LOG}")
        try:
            request("/system_stats")
            return
        except URLError:
            time.sleep(1)
    raise RuntimeError(f"ComfyUI 启动超时，请查看日志\n{LOG}")


POSITIONS = {
    2: ("left", "right"),
    3: ("left", "center", "right"),
    4: ("far left", "center left", "center right", "far right"),
}
INTERACTIONS = {
    "各自动作": "",
    "并肩散步": "walk side by side toward the viewer, full body, feet visible mid-stride on a quiet path",
    "相视而笑": "turn toward each other and exchange smiles",
    "一起比耶": "pose together for a photo, each making a peace sign",
    "合影搭肩": "stand close together with arms around each other's shoulders",
    "围桌喝茶": "sit together around a small table, each holding a teacup",
    "一起看书": "lean in to read the same open book together",
    "共赏烟花": "look up together at fireworks in the night sky",
    "乐队合奏": "perform together on the same stage",
    "一起奔跑": "run toward the viewer in a full-body shot, feet visible mid-stride",
    "一起赏樱": "watch cherry blossom petals drift down together",
    "双人 · 拥抱": "embrace closely in the center, arms wrapped around each other",
    "双人 · 背靠背": "stand back to back in the center with shoulders touching",
    "双人 · 干杯碰杯": "raise cups toward the center and clink them together",
    "双人 · 靠肩小憩": "sit close side by side with one head resting on the other shoulder",
    "双人 · 牵手奔跑": "run forward together holding hands, full body, feet visible mid-stride",
    "双人 · 一起自拍": "lean close together to take a selfie with a smartphone",
    "双人 · 亲吻": "stand pressed closely together in the center, embracing gently and kissing on the lips with eyes closed",
}
PAIR_ACTIONS = {
    "双人 · 牵手散步": ("walking and holding the other person's hand", "walking hand in hand with the other person"),
    "双人 · 击掌": ("raising one palm toward the right", "meeting the raised palm in a high five"),
    "双人 · 递花": ("offering a bouquet to the person on the right", "reaching out to accept the bouquet"),
    "双人 · 共撑一把伞": ("holding an open umbrella over both people", "walking close under the shared umbrella"),
    "双人 · 钢琴伴唱": ("playing a grand piano", "singing beside the piano into a microphone"),
    "双人 · 拍照": ("aiming a camera at the person on the right", "posing for the photographer on the left"),
    "双人 · 送礼物": ("presenting a wrapped gift with both hands", "accepting the gift with both hands"),
    "双人 · 整理围巾": ("adjusting the other person's scarf", "standing still while the scarf is adjusted"),
    "双人 · 拥抱": ("wrapping her arms around the other person in a warm hug", "hugging the other person back with arms wrapped around her"),
    "双人 · 背靠背": ("standing back to back facing left, glancing over her shoulder", "standing back to back facing right, glancing over her shoulder"),
    "双人 · 干杯碰杯": ("raising a cup toward the center to toast", "raising a cup toward the center to clink glasses"),
    "双人 · 靠肩小憩": ("leaning gently and resting her head on the other person's shoulder", "sitting closely side by side supporting the other person's head on her shoulder"),
    "双人 · 牵手奔跑": ("running forward mid-stride while holding the other person's hand", "running forward mid-stride hand in hand with the other person"),
    "双人 · 一起自拍": ("leaning close shoulder to shoulder and smiling toward the camera", "holding up a smartphone to take a selfie together while smiling"),
    "双人 · 亲吻": ("leaning in closely with eyes closed, embracing and kissing the other person", "embracing back with eyes closed and sharing a gentle kiss"),
}


# A contact or shared prop belongs to the whole frame, not to either crop.
# (visual tags, joint action, competing visual cues)
DUET_FOCUS = {
    "双人 · 击掌": ("high five, facing each other, raised hands, palm-to-palm",
        "They high-five each other. Each raises one arm. Their open palms touch flat together at the center between their faces, fingers pointing up",
        "waving at viewer, separated hands, clapping alone, praying, hands on head"),
    "双人 · 共撑一把伞": ("sharing umbrella, single umbrella, standing close",
        "They share one open umbrella. One wide canopy covers both heads. The person on the left holds its single handle between them",
        "multiple umbrellas, separate umbrellas, duplicate handles"),
    "一起看书": ("reading together, open book, looking down, leaning together",
        "They lean shoulder to shoulder over one open book centered between them. Both look down at the same page",
        "separate books in hands, looking at viewer"),
    "双人 · 牵手散步": ("holding hands, walking together, side by side",
        "They walk side by side with their inner hands clasped together between them", "separated hands"),
    "双人 · 递花": ("giving flowers, facing each other, bouquet",
        "The person on the left hands a single bouquet to the person on the right. Both hold the same stems during the handover", "multiple bouquets"),
    "双人 · 送礼物": ("giving present, facing each other, gift box",
        "The person on the left passes one wrapped box to the person on the right. Their hands support opposite ends of the same box", "multiple gift boxes"),
    "双人 · 拥抱": ("hugging, embrace, arms wrapped around each other, heads close together",
        "They embrace closely in the center, arms wrapped around each other's shoulders and waist, heads leaning close together",
        "separated, standing apart, distant, extra arms, fused limbs, split screen"),
    "双人 · 背靠背": ("back to back, standing back to back, shoulders touching, facing opposite directions",
        "They stand back to back in the center with their backs and shoulders lightly touching, turning their heads slightly toward the viewer",
        "facing each other, hugging, separated, wide gap between them, split screen"),
    "双人 · 干杯碰杯": ("clinking cups, toasting, raising cups together, facing each other",
        "They sit facing each other across the table and raise their cups toward the center, clinking their cups together with cheerful smiles",
        "separate tables, distant, extra cups, spilled drink, fused hands, vertical divider"),
    "双人 · 靠肩小憩": ("head on shoulder, leaning together, sitting close",
        "They sit closely side by side; the person on the left rests her head gently on the right person's shoulder, relaxed and peaceful",
        "separated, wide gap, facing away, standing, vertical divider, split screen"),
    "双人 · 牵手奔跑": ("holding hands, running together, dynamic motion, full body, wide shot, feet in frame",
        "They run forward together side by side with their inner hands clasped, hair and clothes streaming back in motion, full body with feet visible mid-stride",
        "standing still, walking slowly, separated hands, close-up, upper body, cropped legs, cut off feet"),
    "双人 · 一起自拍": ("taking a selfie together, leaning cheeks close, holding a smartphone",
        "They lean closely shoulder to shoulder toward the camera to take a selfie together; one holds up a smartphone in front while both smile",
        "distant, separated, looking away, vertical divider, split screen, extra phones"),
    "双人 · 亲吻": ("kiss, kissing, lips touching, standing close together, embracing, eyes closed, side profile",
        "They stand pressed closely together in the center, gently embracing and sharing a tender kiss on the lips in side profile with eyes closed",
        "separated, standing apart, distant, wide gap between them, facing viewer, looking at viewer, open eyes, hands on lips, holding mouth, covering mouth, split screen, vertical divider"),
}


def group_prompt(prompt, cast, interaction, mode, report, preset, regions=None, subject_details=None, style_active=False):
    profiles = {name: (series, features) for name, series, _, features in CHARACTERS}
    for profile in load_character_library().values():
        profiles[profile["english"]] = (profile["series"], profile["features"])
    count = len(cast)
    active_style = style_active or _has_artist_tag(prompt)
    if active_style and preset == CUSTOM:
        quality = "masterpiece, best quality, highres, absurdres"
    else:
        quality = POSITIVE_DEFAULT if preset == CUSTOM else (
            "masterpiece, best quality" if mode == FINE else "masterpiece, best quality, score_7"
        )
    tags = [quality, "safe"]
    cast_for_count = [(row[0], profiles[row[0]][0], profiles[row[0]][1]) for row in cast if row[0] in profiles]
    if not re.search(r"\b[1-9](?:girl|boy)s?\b", prompt, re.I):
        tags.extend(_count_tags(cast_for_count))
    back_view = bool(re.search(r"\b(?:back to viewer|from behind|back view)\b", prompt, re.I))
    focus = DUET_FOCUS.get(interaction) if count == 2 else None
    is_full_body = (
        bool(re.search(r"\bfull[- ]body\b|feet in frame|feet visible|head to toe", prompt, re.I))
        and not re.search(r"\b(?:upper body|close[- ]?up)\b", prompt, re.I)
    )
    side_contact = interaction == "双人 · 亲吻" or bool(
        re.search(r"\bkiss(?:ing)?\b|forehead kiss|cheek kiss", " ".join((prompt, focus[0] if focus else "")), re.I)
    )
    descriptions = [
        f"Exactly {count} distinct people in one continuous wide scene"
        + ("." if (back_view or side_contact) else ", all faces visible.")
    ]
    if interaction in ("并肩散步", "一起奔跑", "双人 · 牵手奔跑"):
        motion = "walking" if interaction == "并肩散步" else "running"
        tags.extend(["full body", "wide shot", motion, "feet in frame", "outdoors"])
    elif is_full_body:
        tags.extend(["full body", "wide shot", "entire body from head to toe", "feet in frame"])
        if not re.search(r"\b(?:running|jumping|mid-air|sitting|seated|crouching|squatting|kneeling|walking)\b", prompt, re.I):
            tags.append("standing")
    if focus:
        focus_tags, focus_desc = focus[0], focus[1]
        if interaction == "双人 · 亲吻":
            low_prompt = prompt.lower()
            if re.search(r"\bcheek kiss\b|\bon the cheeks?\b|\bkiss(?:ing)? [^.]*\bcheeks?\b", low_prompt):
                focus_tags = "cheek kiss, kissing on the cheek, standing close together, embracing"
                focus_desc = "They stand closely together in the center; one gently presses her lips to the other's cheek while embracing"
            elif re.search(r"\bforehead kiss\b|\bon the forehead\b|\bkiss(?:ing)? [^.]*\bforehead\b", low_prompt):
                focus_tags = "forehead kiss, kissing on the forehead, standing close together, embracing"
                focus_desc = "They stand closely together in the center; one gently presses her lips to the other's forehead with eyes closed"
        tags.append(focus_tags)
        both_looking_viewer = (
            interaction == "双人 · 背靠背"
            and all(re.search(r"\blooking back\b|\blooking at (?:the )?viewer\b", row[1] or "", re.I) for row in cast)
        )
        if interaction == "双人 · 击掌" and "high five overhead" in prompt:
            tags.extend(["arms up", "hands above head"])
            descriptions.append("They give each other an energetic high five above their heads. Their raised palms make contact high in the air.")
        elif both_looking_viewer:
            tags.append("both looking at viewer, eye contact")
            descriptions.append(
                "They stand back to back in the center with their backs and shoulders lightly touching, "
                "both turning their heads over their shoulders to look directly at the viewer with clear eye contact."
            )
        else:
            descriptions.append(focus_desc + ".")
    elif INTERACTIONS.get(interaction):
        descriptions.append("They " + INTERACTIONS[interaction] + ".")
    series_tags = []
    for index, (name, action, expression, outfit) in enumerate(cast):
        series, features = profiles[name]
        series = translate_caption(series, report).strip(".。").lower()
        tags.append(character_tag(name, series))
        series_tags.append(series)
        details = [translate_caption(features, report), outfit, expression]
        raw_action = action
        if interaction in PAIR_ACTIONS:
            action = PAIR_ACTIONS[interaction][index]
        if not focus and not INTERACTIONS.get(interaction):
            details.append(action)
        elif raw_action:
            gaze_hits = re.findall(
                r"\b(?:looking back(?: over[^.,;]*shoulder)?(?: at (?:the )?viewer)?|looking at (?:the )?viewer|looking at each other|looking down|looking away|looking up)\b",
                raw_action, re.I,
            )
            if gaze_hits:
                details.extend(dict.fromkeys(g.strip() for g in gaze_hits))
        extra = subject_details[index] if subject_details and index < len(subject_details) else ""
        if extra:
            details.append(extra)
        details = [d.strip().rstrip(".。") for d in details if d and d.strip().rstrip(".。")]
        position = POSITIONS[count][index]
        if regions is not None:
            regions.append(", ".join(filter(None, (character_tag(name, series), series, *details))))
        descriptions.append(f"On the {position}, {name.title()}: " + ", ".join(details) + ".")
    if is_full_body:
        descriptions.append("Full-length wide shot capturing both characters completely from head to feet, with clear ground space visible beneath their feet.")
    if count >= 3 and re.search(r"\bupper body\b", prompt, re.I):
        descriptions.append("medium shot, balanced wide framing with space on left and right margins, all hands inside frame.")
    for line in prompt.splitlines():
        cleaned = line.strip().rstrip(".。")
        if cleaned:
            descriptions.append(translate_caption(cleaned, report).rstrip(".。") + ".")
    tags.extend(dict.fromkeys(series_tags))
    tags.append("anime illustration")
    if mode == FINE and preset == CUSTOM and not active_style and not _has_explicit_style(prompt):
        tags.append("refined anime illustration, cohesive lighting, softly blended shadows, fine fabric textures, atmospheric depth")
    joined_desc = re.sub(r"\.{2,}", ".", " ".join(descriptions))
    return ", ".join(tags) + ". " + joined_desc + " No text or watermark."


def render(workflow, report, repairs, descriptions, bindings, on_original):
    scale_after = bool(repairs and "15" in workflow)
    if scale_after:
        workflow["9"]["inputs"]["images"] = ["8", 0]
    original = run_workflow(workflow, report)
    if not repairs:
        return original
    if on_original:
        on_original(original)
    from detailer import detect, local_pass
    from PIL import Image
    import shutil

    report(f"已保存原图 {original.name}，正在检测修复区域…")
    with Image.open(original) as image:
        detections = []
        for kind in repairs:
            limit = len(descriptions) * (2 if kind == "hand" else 1)
            detections.extend((kind, box) for box in detect(image, kind, limit))
        if not detections:
            report("未检测到符合条件的区域，保留原图。")
            if scale_after:
                workflow["9"]["inputs"]["images"] = ["15", 0]
                return run_workflow(workflow, report)
            return original
        report(f"正在局部重绘 {len(detections)} 处，原图已保留…")
        with TemporaryDirectory(prefix="detail-", dir=REFERENCE_INPUT) as folder:
            source = Path(folder) / "base.png"
            shutil.copyfile(original, source)
            image_ref = (
                upload_image(source, "neko-detail")
                if EXTERNAL_COMFY
                else source.relative_to(REFERENCE_INPUT).as_posix()
            )
            workflow["100"] = {"class_type": "LoadImage", "inputs": {"image": image_ref}}
            local_pass(workflow, image, detections, descriptions, workflow["7"]["inputs"]["seed"], bindings)
            if scale_after:
                workflow["15"]["inputs"]["image"] = workflow["9"]["inputs"]["images"]
                workflow["9"]["inputs"]["images"] = ["15", 0]
            return run_workflow(workflow, report)


def compile_prompt(prompt, report, mode=FAST, reference=None, reference_mode="char",
                   preset=RECOMMENDED, cast=(), interaction="各自动作", regional=False,
                   repairs=(), compiled=False, trigger="", patch=None, selected_role=None, extra_negative="",
                   blueprint=None, style_active=False):
    active_reference = reference_mode if reference else None
    regions = [] if (regional or repairs or (blueprint and blueprint.get("soft_regions"))) and cast else None
    bp_extras = None
    active_style = bool(style_active or _has_artist_tag(prompt))
    if blueprint and cast and len(blueprint.get("subjects") or ()) == len(cast):
        subjects=blueprint["subjects"]
        bp_extras = [s.get("extra", "") for s in subjects]
        if all(s.get('tag')==row[0] for s,row in zip(subjects,cast)):
            cast=[(row[0],s.get('pose',row[1]),s.get('expression',row[2]),s.get('outfit',row[3]))
                  for row,s in zip(cast,subjects)]
    if cast:
        if blueprint and blueprint.get('layout'):
            prompt=blueprint['layout']+'\n'+prompt
        positive = group_prompt(prompt, cast, interaction, mode, report, preset, regions,
                                subject_details=bp_extras, style_active=active_style)
        if regions is not None and blueprint and len(blueprint.get("region_prompts") or ()) == len(cast):
            regions[:] = list(blueprint["region_prompts"])
    elif patch:
        positive = translate_caption(prompt, report)
    elif compiled:
        positive = prompt
    else:
        positive = prepare_prompt(prompt, mode, report, active_reference, preset, selected_role,
                                  style_active=active_style)
    if trigger:
        positive = trigger + ", " + positive
    neg_extras = []
    if extra_negative:
        neg_extras.append(extra_negative)
    if (re.search(r"\bfull[- ]body\b|feet in frame|feet visible|head to toe", positive, re.I)
            and not re.search(r"\b(?:close[- ]?up|upper body|head and shoulders)\b", positive, re.I)):
        neg_extras.append("upper body, cowboy shot, half body, waist up, knee up, thigh up, medium shot, bust shot, close-up, portrait crop, cropped legs, cut off feet, cropped shoes, cropped ankles, out of frame feet, extra shoes, loose shoes, empty shoes")
    if not cast and re.search(r"\b(?:closed eyes|eyes closed)\b", positive, re.I):
        neg_extras.append("open eyes, staring at viewer")
    if not cast and re.search(r"\b(?:looking away|looking out the window|back to viewer|from behind)\b", positive, re.I):
        neg_extras.append("looking at viewer")
    close_contact = interaction in ("双人 · 亲吻", "双人 · 拥抱", "双人 · 靠肩小憩") or bool(
        re.search(r"\b(?:kiss(?:ing)?|hugging|embrace|embracing)\b", positive, re.I)
    )
    if cast:
        if close_contact:
            neg_extras.append("solo, identical twins, duplicate person, extra people, 3girls, 4girls, extra limbs, merged heads, fused faces, split screen, diptych, two panels, multiple views, collage, letterbox bars")
        else:
            neg_extras.append("solo, identical twins, duplicate person, extra people, fused bodies, split screen, collage, letterbox bars")
    if len(cast) >= 3:
        neg_extras.append("vertical divider, triptych, split screen, three panels, cropped hand, cut off fingers, cropped arm, edge crop")
    if cast and blueprint and blueprint.get('layout'):
        neg_extras.append('multiple views, comic panels, diptych, vertical divider, black border, separate tables')
    if cast and re.search(r"\b(?:looking down|eyes focused down|reading together)\b", positive, re.I) and not re.search(r"\b(?:looking at viewer|friendly wave|waving)\b", positive, re.I):
        neg_extras.append("looking at viewer, staring at camera")
    if re.search(r"\b(?:raising one open hand|friendly wave)\b", positive, re.I) and not re.search(r"\b(?:both hands|double)\b", positive, re.I):
        neg_extras.append("both hands raised, waving both hands, cropped hand, extra arms")
    elif blueprint and len(cast)>=3:
        # Holding a bouquet with both hands is compatible with a neighbour
        # waving one hand. Only discourage a double wave, not two-handed props.
        waves=[s.get('pose','') for s in blueprint.get('subjects',())
               if re.search(r'\b(?:friendly wave|waving)\b',s.get('pose',''),re.I)]
        if waves and all(re.search(r'\b(?:single raised hand|one open hand)\b',v,re.I)
                         and not re.search(r'\b(?:both hands|two hands|both arms|double)\b',v,re.I) for v in waves):
            neg_extras.append("waving both hands")
    if re.search(r"\b(?:holding a cup|holding a book|peace sign|high[- ]?five|friendly wave)\b", positive, re.I):
        neg_extras.append("fused fingers, malformed hands")
    if len(cast)==2 and interaction in DUET_FOCUS:
        neg_extras.append(DUET_FOCUS[interaction][2])
        if interaction == "双人 · 亲吻" and re.search(r"\bcheek kiss\b|\bforehead kiss\b|\bon the cheeks?\b|\bon the forehead\b", positive, re.I):
            neg_extras.append("kiss on lips, mouth to mouth, lips touching, french kiss")
    if len(cast)==2 and interaction == "双人 · 背靠背" and re.search(r"\bboth looking at viewer\b|\blooking back at (?:the )?viewer\b", positive, re.I):
        neg_extras.append("side profile, pure profile, looking sideways, looking away")
    if len(cast)==2 and interaction == "双人 · 击掌" and not re.search(r"\b(?:crowd|bystanders)\b", positive, re.I):
        neg_extras.append("third person, background people, bystanders, extra figure between them")
    if len(cast)==2 and 'palms pressed flat' in prompt.lower():
        neg_extras.append("splayed fingers, gap between palms")
    if len(cast)==2 and 'looking at each other' in prompt.lower():
        neg_extras.append("looking at viewer")
    if re.search(r"\b(?:mid-air jump|jumping)\b|both feet.*off the ground", positive, re.I):
        neg_extras.append("standing on ground, feet on floor, static standing pose")
    if re.search(r"\blooking back over.*shoulder\b", positive, re.I):
        neg_extras.append("facing straight forward, rigid front view")
    if re.search(r"\bplaying (?:a )?(?:violin|guitar|cello|flute|piano)\b", positive, re.I):
        neg_extras.append("floating instrument, distorted instrument, extra fingers, malformed hands")
    if re.search(r"\b(?:hugging|embrace)\b", positive, re.I):
        neg_extras.append("extra arms, fused limbs, tangled fingers")
    if re.search(r"\b(?:crouching|squatting|kneeling)\b", positive, re.I):
        neg_extras.append("standing upright, straight legs")
    negative = _merge_unique_terms(negative_prompt(mode, active_reference, preset), *neg_extras)
    return positive, negative, regions


def generate(prompt, report, mode=FAST, seed=None, reference=None, reference_mode="char",
             preset=RECOMMENDED, on_prompt=None, cast=(), interaction="各自动作",
             regional=False, enhance=False, lora="", strength=0.65, export_size=0, repairs=(), trigger="",
             face_bindings=(), on_original=None, compiled=False, fidelity=0.8, patch=None, focus=None,
             splits=None, selected_role=None, extra_negative="", patch_folder=None, aspect="", blueprint=None,
             loras=(), rescale_cfg=True, cfg_zero_star=None):
    fine = mode == FINE
    model = REFERENCE_MODEL if reference else FINE_MODEL if fine else FAST_MODEL
    if EXTERNAL_COMFY:
        start_comfy(report)
    if not model_available("diffusion_models", model):
        raise RuntimeError(f"模型尚未就绪：{model}")
    if reference and not model_available("loras", REFERENCE_ADAPTER):
        raise RuntimeError(f"参考图模型尚未就绪：{REFERENCE_ADAPTER}")
    active_loras = _normalize_loras(loras, lora, strength, trigger)
    merged_trigger = _merge_unique_terms(*(item["trigger"] for item in active_loras if item["trigger"]))
    style_active = _style_lora_active(active_loras) or _has_artist_tag(prompt)
    positive, negative, regions = compile_prompt(
        prompt, report, mode, reference, reference_mode, preset, cast, interaction,
        regional, repairs, compiled, merged_trigger, patch, selected_role, extra_negative,
        blueprint=blueprint, style_active=style_active)
    duet = (blueprint or {}).get("duet_control") if not patch and not reference else None
    solo = None
    if (not duet and fine and not cast and not patch and not reference and not enhance
            and aspect in ("","portrait") and not splits and (blueprint or {}).get("solo_pose")):
        from duet_control import valid_solo, solo_condition
        if valid_solo(blueprint["solo_pose"]):
            solo = blueprint["solo_pose"]
            positive = solo_condition(solo, positive)
            negative += ', from behind, back view, facing away, hidden face'
            if blueprint.get('anchor'):
                blueprint = dict(blueprint,anchor=solo_condition(solo,blueprint['anchor']))
            aspect = "portrait"
    if duet:
        from duet_control import valid
        if not valid(duet,len(cast)) or aspect not in ("", "landscape") or (splits and splits != [50]):
            duet = None
    if duet:
        from duet_control import condition
        positive, negative, cues = condition(duet, positive, negative)
        if cues:
            regions = cues
            regional = False
            if not aspect:
                aspect = "landscape"
    if on_prompt:
        on_prompt(positive + ("\n\n分区（从左到右）\n" + "\n".join(regions) if regions else ""), negative)
    start_comfy(report)
    report(f"正在生成{mode}，请稍候…")
    if aspect in ASPECT_SIZES:
        width, height = ASPECT_SIZES[aspect][0 if fine else 1]
    elif len(cast) >= 3:
        width, height = ASPECT_SIZES["wide"][0 if fine else 1]
    elif len(cast) == 2:
        is_full = (
            bool(re.search(r"\bfull[- ]body\b|feet in frame|feet visible|head to toe", positive, re.I))
            and not re.search(r"\b(?:upper body|close[- ]?up)\b", positive, re.I)
        )
        tight_contact = interaction in ("双人 · 亲吻", "双人 · 拥抱", "双人 · 背靠背") or bool(
            re.search(r"\b(?:kiss(?:ing)?|hugging|embrace|back to back)\b", positive, re.I)
        )
        if is_full and tight_contact:
            width, height = ASPECT_SIZES["portrait"][0 if fine else 1]
        elif is_full and interaction not in ("并肩散步", "一起奔跑", "双人 · 牵手奔跑"):
            width, height = ASPECT_SIZES["square"][0 if fine else 1]
        else:
            width, height = (1440, 960) if fine else (1152, 768)
    elif cast:
        width, height = (1440, 960) if fine else (1152, 768)
    else:
        width, height = (960, 1440) if fine else (768, 1152)
    sampler_name = "er_sde" if (fine and not reference and not patch) else "euler"
    workflow = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": model, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "qwen_3_06b_base.safetensors", "type": "stable_diffusion", "device": "default",
        }},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {
            "text": positive, "clip": ["2", 0],
        }},
        "5": {"class_type": "CLIPTextEncode", "inputs": {
            "text": negative, "clip": ["2", 0],
        }},
        "6": {"class_type": "EmptyLatentImage", "inputs": {
            "width": width, "height": height, "batch_size": 1,
        }},
        "7": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0],
            "seed": random.randrange(2**48) if seed is None else seed,
            "steps": (30 if fine else 22) if reference else (32 if fine else 10),
            "cfg": 4 if fine or reference else 1, "sampler_name": sampler_name,
            "scheduler": "simple", "denoise": 1,
        }},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "NekoCanvas", "images": ["8", 0]}},
    }
    if duet and duet["kind"] != "hug":
        from quality import soft_regional_anchor
        soft_regional_anchor(workflow, regions, strength=.55 if duet["kind"] == "props" else .45, end=.55)
    elif regions and regional:
        r_strength = blueprint.get("region_strength", 0.38) if blueprint else 0.38
        r_end = blueprint.get("region_end", 1.0) if blueprint else 1.0
        regional_guidance(workflow, regions, splits=splits, strength=r_strength, end=r_end)
    elif regions and not regional and blueprint and blueprint.get("soft_regions") and not patch and not reference:
        from quality import soft_regional_anchor
        soft_regional_anchor(
            workflow, regions,
            strength=blueprint.get("soft_region_strength", 0.45),
            end=blueprint.get("soft_region_end", 0.55),
        )
    if blueprint and blueprint.get("anchor") and not patch and not reference:
        structural_anchor(workflow, blueprint["anchor"], end=blueprint.get("anchor_end", 0.45))
    if active_loras:
        if reference:
            raise ValueError("使用参考图时，请先在「角色增强」里关闭增强包。")
        cur_model, cur_clip = ["1", 0], ["2", 0]
        for nid, item in zip(("14", "16", "17"), active_loras):
            if _lora_needs_clip(item["name"]):
                workflow[nid] = {"class_type": "LoraLoader", "inputs": {
                    "model": cur_model, "clip": cur_clip,
                    "lora_name": item["name"],
                    "strength_model": item["strength"],
                    "strength_clip": item["strength"],
                }}
                cur_model, cur_clip = [nid, 0], [nid, 1]
            else:
                workflow[nid] = {"class_type": "LoraLoaderModelOnly", "inputs": {
                    "model": cur_model, "lora_name": item["name"], "strength_model": item["strength"],
                }}
                cur_model = [nid, 0]
        workflow["7"]["inputs"]["model"] = cur_model
        if cur_clip != ["2", 0]:
            for key, node in workflow.items():
                if node.get("class_type") == "CLIPTextEncode" and key not in ("14", "16", "17"):
                    node["inputs"]["clip"] = cur_clip
    use_cfg_zero = bool(patch) if cfg_zero_star is None else bool(cfg_zero_star)
    if fine and not reference:
        if use_cfg_zero:
            workflow["40"] = {"class_type": "CFGZeroStar", "inputs": {
                "model": workflow["7"]["inputs"]["model"],
            }}
            workflow["7"]["inputs"]["model"] = ["40", 0]
        elif not patch and rescale_cfg:
            workflow["18"] = {"class_type": "RescaleCFG", "inputs": {
                "model": workflow["7"]["inputs"]["model"], "multiplier": 0.7,
            }}
            workflow["7"]["inputs"]["model"] = ["18", 0]
    if patch:
        from detailer import local_pass
        import shutil
        from PIL import Image
        if len(patch) == 4:
            path, box, amount, mask_path = patch
        else:
            path, box, amount = patch
            mask_path = None
        report("正在重绘选中区域，原图将保留…")
        with TemporaryDirectory(prefix="edit-", dir=REFERENCE_INPUT) as directory:
            source = Path(directory) / "base.png"
            shutil.copyfile(path, source)
            source_ref = (
                upload_image(source, "neko-edit")
                if EXTERNAL_COMFY
                else source.relative_to(REFERENCE_INPUT).as_posix()
            )
            workflow["100"] = {"class_type": "LoadImage", "inputs": {"image": source_ref}}
            mask_rel = None
            diff_model = None
            if mask_path and Path(mask_path).is_file():
                mask_file = Path(directory) / "mask.png"
                shutil.copyfile(mask_path, mask_file)
                mask_rel = (
                    upload_image(mask_file, "neko-edit")
                    if EXTERNAL_COMFY
                    else mask_file.relative_to(REFERENCE_INPUT).as_posix()
                )
                workflow["42"] = {"class_type": "DifferentialDiffusion", "inputs": {
                    "model": workflow["7"]["inputs"]["model"], "strength": 1.0,
                }}
                diff_model = ["42", 0]
            with Image.open(source) as base:
                local_pass(workflow, base, [("manual", box)], [positive],
                           workflow["7"]["inputs"]["seed"], (),
                           repaint=(positive, amount), feather=not patch_folder,
                           mask_image=mask_rel, diff_model=diff_model)
            if patch_folder:
                workflow["9"]["inputs"]["filename_prefix"]=patch_folder+"/patch"
            return run_workflow(workflow, report)
    if export_size:
        workflow["15"] = {"class_type": "ImageScale", "inputs": {
            "image": ["8", 0], "upscale_method": "lanczos", "crop": "disabled",
            "width": export_size if width >= height else 0, "height": 0 if width >= height else export_size,
        }}
        workflow["9"]["inputs"]["images"] = ["15", 0]
    if enhance and not reference:
        refine(workflow,splits=splits)
    if solo or (duet and fine and not enhance and width > height):
        from duet_control import render_optional
        uploader = (lambda p: upload_image(p, "neko-pose")) if EXTERNAL_COMFY else None
        return render_optional(workflow, solo or duet, REFERENCE_INPUT, request, report,
            lambda graph: render(graph, report, repairs, regions or [positive], face_bindings, on_original),
            uploader=uploader)
    if not reference:
        return render(workflow, report, repairs, regions or [positive], face_bindings, on_original)

    from PIL import Image, ImageOps

    report("正在根据参考图生成，可能比纯文字更慢…")
    with TemporaryDirectory(prefix="reference-", dir=REFERENCE_INPUT) as directory:
        image_path = Path(directory) / "reference.png"
        with Image.open(reference) as image:
            image = ImageOps.exif_transpose(image)
            if focus:
                cx, cy, side = retouch.square(*image.size, *focus)
                x, y = cx - side//2, cy - side//2
                image = image.crop((x, y, x+side, y+side))
            image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            image.convert("RGB").save(image_path)
        ref_image = (
            upload_image(image_path, "neko-ref")
            if EXTERNAL_COMFY
            else image_path.relative_to(REFERENCE_INPUT).as_posix()
        )
        workflow["10"] = {"class_type": "LoadImage", "inputs": {"image": ref_image}}
        workflow["11"] = {"class_type": "SnapRef", "inputs": {
            "model": ["1", 0], "clip": ["2", 0], "vae": ["3", 0], "image": ["10", 0],
            "adapter": REFERENCE_ADAPTER, "mode": reference_mode, "ref_in_uncond": False,
            "ref_megapixels": 0.55, "fidelity": fidelity,
        }}
        workflow["7"]["inputs"]["model"] = ["11", 0]
        workflow["9"]["inputs"]["filename_prefix"] = "NekoCanvas_Ref"
        if enhance:
            refine(workflow,splits=splits)
        return render(workflow, report, repairs, regions or [positive], (), on_original)


def run_workflow(workflow, report=print):
    from sampling import monitor
    with monitor(ADDRESS, workflow, report) as (client, submitted):
        job = request("/prompt", {"prompt": workflow, "client_id": client})["prompt_id"]
        submitted["prompt_id"] = job
        return await_image(job)


def await_image(job):
    from urllib.parse import urlencode

    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        result = request(f"/history/{job}").get(job)
        if result:
            images = result.get("outputs", {}).get("9", {}).get("images", [])
            if images:
                item = images[0]
                sub = item.get("subfolder") or ""
                name = item["filename"]
                if (not isinstance(name,str) or not isinstance(sub,str) or Path(name).name!=name
                        or ':' in sub+name or Path(sub).anchor or '..' in Path(sub).parts
                        or Path(name).suffix.lower() != '.png'):
                    raise ValueError("Invalid ComfyUI output name")
                saved = OUTPUT / sub / name
                if not saved.resolve().is_relative_to(OUTPUT.resolve()):
                    raise ValueError("Invalid ComfyUI output directory")
                if not EXTERNAL_COMFY and saved.is_file():
                    return saved
                if EXTERNAL_COMFY:
                    # Remote counters may start at 1 every time a server is reset.
                    from uuid import uuid4
                    saved = OUTPUT / ('NekoCanvas_external_' + uuid4().hex + '.png')
                query = urlencode({"filename": name, "subfolder": sub, "type": item.get("type", "output")})
                with urlopen(f"{ADDRESS}/view?{query}", timeout=60) as response:
                    data = response.read(64*1024*1024+1)
                if len(data)>64*1024*1024 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError("Invalid ComfyUI PNG response")
                saved.parent.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=saved.parent) as tmp:
                    part = Path(tmp)/'result.png'
                    part.write_bytes(data)
                    part.replace(saved)
                return saved
            for event, details in result.get("status", {}).get("messages", []):
                if event == "execution_error":
                    raise RuntimeError(details.get("exception_message", "Anima 生成失败"))
            raise RuntimeError(f"本次任务没有保存图片，请查看日志\n{LOG}")
        time.sleep(1)
    raise RuntimeError(f"生成等待超时，请查看日志\n{LOG}")


def draw_header_cat(parent, background):
    canvas = tk.Canvas(parent, width=124, height=64, bg=background, highlightthickness=0, borderwidth=0)
    outline = "#76578c"
    fur = "#fcf0f7"
    canvas.create_oval(9, 46, 115, 61, fill="#d9c5ed", outline="")
    canvas.create_oval(48, 20, 104, 54, fill=fur, outline=outline, width=2)
    tail = (75, 48, 92, 53, 111, 48, 114, 39, 107, 36)
    canvas.create_line(*tail, smooth=True, fill=outline, width=10, capstyle="round")
    canvas.create_line(*tail, smooth=True, fill="#efd9f3", width=6, capstyle="round")
    canvas.create_polygon(23, 34, 23, 17, 26, 15, 39, 26, 48, 26, 60, 15,
                          63, 18, 64, 35, fill=fur, outline=outline, width=2, joinstyle="round")
    canvas.create_polygon(27, 20, 34, 27, 27, 30, fill="#e9aed0", outline="")
    canvas.create_polygon(59, 20, 52, 27, 60, 30, fill="#e9aed0", outline="")
    canvas.create_oval(19, 24, 67, 54, fill=fur, outline="")
    canvas.create_line(25, 28, 17, 39, 24, 50, 35, 54, 50, 54, 62, 49, 70, 39, 62, 28,
                       smooth=True, fill=outline, width=2, capstyle="round")
    for x in (28, 49):
        canvas.create_arc(x, 33, x + 8, 41, start=205, extent=130, style="arc", outline=outline, width=1.5)
    for x in (24, 53):
        canvas.create_oval(x, 41, x + 8, 45, fill="#edb6d2", outline="")
    canvas.create_oval(40, 39, 46, 43, fill="#9b6184", outline="")
    canvas.create_line(43, 43, 43, 46, fill=outline, width=1)
    canvas.create_oval(48, 48, 64, 55, fill=fur, outline=outline, width=1.5)
    for x, y, radius in ((78, 13, 4), (91, 6, 2)):
        canvas.create_polygon(x, y - radius, x + radius, y, x, y + radius, x - radius, y,
                              fill="#a37ab0", outline="")
    def wake(event):
        canvas.delete("awake")
        for x in (32,53):
            canvas.create_oval(x-3,33,x+3,40,fill=outline,outline="",tags="awake")
            canvas.create_oval(x-2,34,x,36,fill="white",outline="",tags="awake")
        canvas.create_text(81,17,text="♥",fill="#db7198",font=("Segoe UI",13),tags="awake")
    canvas.bind("<Enter>",wake)
    canvas.bind("<Leave>",lambda _: canvas.delete("awake"))
    return canvas


def character_catalog():
    character_options = {}
    groups = {"bang dream!": "邦邦", "arknights": "方舟", "wuthering waves": "鸣潮", "genshin impact": "原神"}
    groups.update((series, f"京阿尼/{title}") for series, title in KYOANI_SERIES.items())
    groups.update(ANIME_SERIES)
    order = {series: index for index, series in enumerate(groups)}
    for tag, series, aliases, _ in sorted(CHARACTERS, key=lambda row: order.get(row[1], len(order))):
        character_options[f"{groups.get(series, '动漫')} · {aliases[0]}"] = tag
    try:
        library = load_character_library()
    except (OSError, ValueError):
        library = {}
    character_options.update((f"自定义 · {name}", profile["english"]) for name, profile in library.items())
    return character_options


def open_window():

    background = "#f6f2fa"
    surface = "#fffdfd"
    ink = "#302543"
    muted = "#61516e"
    accent = "#a63f71"
    font = "Microsoft YaHei UI"
    root = tk.Tk()
    root.title("NekoCanvas · v2.8.1 经典版")
    root.geometry(f"{min(1280, root.winfo_screenwidth()-60)}x{min(850, root.winfo_screenheight()-90)}")
    root.minsize(880, 740)
    root.configure(bg=background)

    styles = ttk.Style(root)
    styles.theme_use("clam")
    styles.configure("Studio.TButton", font=(font, 10), padding=(11, 7),
                     background="#ebe7f8", foreground=ink, borderwidth=0)
    styles.map("Studio.TButton", background=[("active", "#ddd5f7")],
               foreground=[("disabled", "#736b82")])
    styles.configure("Generate.TButton", font=(font, 11, "bold"), padding=(16, 9),
                     background=accent, foreground=surface, borderwidth=0)
    styles.map("Generate.TButton", background=[("disabled", "#e4deef"), ("active", "#893058")],
               foreground=[("disabled", muted)])
    styles.configure("Studio.TRadiobutton", background=surface, foreground=ink, font=(font, 11))
    styles.map("Studio.TRadiobutton", background=[("active", "#f5f1ff")])
    styles.configure("Studio.Horizontal.TProgressbar", background=accent, troughcolor="#e9e4f4",
                     borderwidth=0, thickness=4)

    def label(parent, text, size=10, *, color=ink, bg=surface, bold=False, wrap=0):
        return tk.Label(parent, text=text, fg=color, bg=bg, anchor="w", justify="left",
                        font=(font, size, "bold" if bold else "normal"), wraplength=wrap)

    header_color = "#eee4fb"
    header = tk.Frame(root, bg=header_color, padx=26, pady=13)
    header.pack(fill="x")
    draw_header_cat(header, header_color).pack(side="right")
    title = tk.Frame(header, bg=header_color)
    title.pack(side="left")
    label(title, "NekoCanvas", 24, bg=header_color, bold=True).pack(anchor="w")
    seed_text = tk.StringVar()
    face_fix = tk.BooleanVar()
    hand_fix = tk.BooleanVar()
    trigger = tk.StringVar()
    bindings = studio.read_json(BINDINGS, {})
    last_seed = tk.StringVar()
    regional = tk.BooleanVar(value=False)
    enhance = tk.BooleanVar(value=False)
    lora = tk.StringVar(value="关闭")
    strength = tk.DoubleVar(value=0.65)
    sizes = {"原尺寸": 0, "长边 2K": 2048, "长边 4K": 3840}
    export = tk.StringVar(value="原尺寸")

    def load_binding(_event=None):
        name = character_options.get(character_picker.get())
        binding = bindings.get(name, {})
        lora.set(binding.get("lora", "关闭"))
        strength.set(binding.get("strength", 0.65))
        trigger.set(binding.get("trigger", ""))

    def save_binding():
        name = character_options.get(character_picker.get())
        if not name or multi.get():
            messagebox.showinfo("角色绑定", "请在单人模式的角色栏选择一位角色。", parent=root)
            return
        updated = bindings.copy()
        if lora.get() == "关闭":
            updated.pop(name, None)
        else:
            updated[name] = {"lora": lora.get(), "strength": strength.get(), "trigger": trigger.get().strip()}
        pending = BINDINGS.with_suffix(".tmp")
        pending.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
        pending.replace(BINDINGS)
        bindings.clear()
        bindings.update(updated)
        status.set(f"{character_picker.get()} · 已保存角色增强设置")
        return True

    def quality_settings():
        dialog = tk.Toplevel(root, bg=surface, padx=22, pady=18)
        dialog.title("NekoCanvas · 画质与复现")
        dialog.transient(root)
        dialog.grab_set()
        label(dialog, "快速方案", 14, bold=True).pack(anchor="w")
        presets = tk.Frame(dialog, bg=surface)
        presets.pack(fill="x", pady=(6, 12))
        def select_quality(level):
            mode.set(FAST if level == 0 else FINE)
            enhance.set(level == 2)
            regional.set(multi.get() and level > 0)
            export.set("长边 2K" if level == 2 else "原尺寸")
        for index, title in enumerate(("快速试稿", "精细插画", "高清细化 · 2K")):
            ttk.Button(presets, text=title, command=lambda n=index: select_quality(n),
                       style="Studio.TButton").pack(side="left", padx=2)
        fixes = tk.Frame(dialog, bg=surface)
        fixes.pack(fill="x", pady=(0, 4))
        for caption_text, variable in (("面部细化", face_fix), ("手部修复（实验）", hand_fix)):
            tk.Checkbutton(fixes, variable=variable, text=caption_text, font=(font, 10),
                           bg=surface, fg=ink).pack(side="left")
        label(dialog, "多人面部细化会按站位使用各自的角色增强包。", color=muted, size=9).pack(anchor="w")
        label(dialog, "构图与细节", 14, bold=True).pack(anchor="w")
        for variable, caption_text in ((regional, "多人分区引导 · 按左右站位强化角色特征"),
                                       (enhance, "高清细化 · 放大后再次采样，耗时更长")):
            tk.Checkbutton(dialog, variable=variable, text=caption_text, font=(font, 10),
                           bg=surface, fg=ink, activebackground=surface).pack(anchor="w", pady=4)
        label(dialog, "导出尺寸（等比插值）", bold=True).pack(anchor="w", pady=(8, 3))
        ttk.Combobox(dialog, values=tuple(sizes), textvariable=export, state="readonly").pack(fill="x")
        label(dialog, "随机种子 · 留空读取新随机值", bold=True).pack(anchor="w", pady=(12, 3))
        line = tk.Frame(dialog, bg=surface)
        line.pack(fill="x")
        ttk.Entry(line, textvariable=seed_text, width=22).pack(side="left")
        ttk.Button(line, text="用上次种子", command=lambda: seed_text.set(last_seed.get()),
                   state="normal" if last_seed.get() else "disabled").pack(side="left", padx=4)
        ttk.Button(line, text="随机", command=lambda: seed_text.set(""), width=6).pack(side="left")
        ttk.Button(dialog, text="完成", command=dialog.destroy, style="Generate.TButton").pack(anchor="e", pady=(12, 0))

    def character_boost(browse=False):
        import shutil
        dialog = tk.Toplevel(root, bg=surface, padx=24, pady=20)
        dialog.title("角色增强")
        dialog.transient(root)
        dialog.grab_set()
        selected = character_picker.get()
        name = character_options.get(selected)
        label(dialog, "全图增强" if multi.get() else selected if name else "角色增强", 15, bold=True).pack(anchor="w")
        label(dialog, "增强包（LoRA）能帮模型记住某个角色的发型和五官。请选为这个角色制作的包。"
              "没有对应的包，保持关闭就好。", color=muted, wrap=412).pack(anchor="w", pady=(4, 12))
        if multi.get():
            label(dialog, "此处影响整张图。想分别增强，请先在单人模式为各角色记住设置，再开启多人面部细化。",
                  color=accent, wrap=412).pack(anchor="w", pady=(0, 10))
        elif reference:
            label(dialog, "使用参考图时请关闭增强包。", color=accent).pack(anchor="w")
        folder = INSTALL / "models" / "loras"
        choice = tk.StringVar(value=lora.get())
        amount = tk.DoubleVar(value=strength.get())
        words = tk.StringVar(value=trigger.get())
        label(dialog, "选择角色或画风增强包", bold=True).pack(anchor="w")
        line = tk.Frame(dialog, bg=surface)
        line.pack(fill="x", pady=5)
        menu = ttk.Combobox(line, textvariable=choice, state="readonly", width=34)
        menu.pack(side="left", fill="x", expand=True)
        note = label(dialog, "", size=9, color=muted, wrap=410)
        note.pack(anchor="w")

        def scan():
            files = sorted(str(p.relative_to(folder)) for p in folder.rglob("*.safetensors")
                           if p.name != REFERENCE_ADAPTER)
            if name and not multi.get():
                aliases = (selected.split(" · ")[-1], name, " ".join(reversed(name.split())))
                def matches_role(filename):
                    stem = Path(filename).stem.casefold().replace("_", " ").replace("-", " ")
                    return any(len(alias) > 1 and alias.casefold() in stem for alias in aliases)
                files.sort(key=lambda filename: not matches_role(filename))
                if choice.get() == "关闭" and files and matches_role(files[0]):
                    note.configure(text=f"按文件名找到可能匹配的包：{files[0]}。请核对后选择。")
                    menu.configure(values=("关闭", *files))
                    return
            menu.configure(values=("关闭", *files))
            note.configure(text="仅使用作者注明适配 Anima 的文件。导入会复制文件到本地模型目录。"
                           if files else "还没有增强包。可导入 .safetensors 文件，也可以保持关闭。")

        import packs, catalog

        def select_pack(filename):
            choice.set(filename)
            scan()
            reset_words()

        def reset_words(_event=None):
            record = catalog.saved().get(choice.get())
            if record:
                words.set(record["keyword"])
                note.configure(text=record["title"] + " · 已载入保存的触发词，可在下面修改。")
            elif choice.get() == "BACKGWA-Anima (Release 2).safetensors":
                words.set("backgwa")
                note.configure(text="这是 BackGwa 角色专用示例，已填入关键词。画其他角色请关闭或换包。")
            elif choice.get() in packs.PACKS:
                title, keyword = packs.PACKS[choice.get()][:2]
                words.set(keyword)
                note.configure(text=title + " · 影响整张图，建议从均衡开始。")
            else:
                words.set("")
                scan()
            amount.set(0.65)

        def import_pack():
            filename = filedialog.askopenfilename(parent=dialog, filetypes=[("Anima 增强包", "*.safetensors")])
            if not filename:
                return
            source = Path(filename)
            try:
                from safetensors import safe_open
                with safe_open(source, framework="pt") as weights:
                    if not any("lora" in key.lower() for key in weights.keys()) or source.name == REFERENCE_ADAPTER:
                        raise ValueError("未找到角色增强权重，请确认文件是 Anima LoRA。")
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / source.name
                if target.exists() and not target.samefile(source):
                    raise ValueError("已有同名增强包，请先重命名新文件。")
                if not target.exists():
                    with TemporaryDirectory(dir=folder) as tmp:
                        copied = Path(tmp) / "import.part"
                        shutil.copyfile(source, copied)
                        copied.rename(target)
                scan()
                choice.set(target.name)
                reset_words()
            except Exception as error:
                messagebox.showerror("无法导入", str(error), parent=dialog)

        scan()
        if not multi.get():
            def use_picture():
                filename = filedialog.askopenfilename(parent=dialog, title="选择一张角色清晰的图片",
                                                      filetypes=[("图片", "*.png *.jpg *.jpeg *.webp")])
                if filename:
                    if not use_reference(Path(filename)):
                        return
                    ref_mode.set("角色")
                    lora.set("关闭")
                    trigger.set("")
                    update_reference()
                    dialog.destroy()
            ttk.Button(dialog, text="没有增强包？用角色图片做参考", command=use_picture,
                       style="Studio.TButton").pack(anchor="w", pady=(6, 0))
        aliases = {k.split(" · ")[-1]:v for k,v in character_options.items()}
        def browse_packs():
            packs.library(dialog, folder, select_pack, aliases, selected.split(" · ")[-1] if name and not multi.get() else "")
        ttk.Button(dialog, text="在线搜包  /  粘贴链接导入  ›", command=browse_packs,
                   style="Studio.TButton").pack(anchor="w", pady=4)
        if browse:
            dialog.after_idle(browse_packs)
        menu.bind("<<ComboboxSelected>>", reset_words)
        ttk.Button(line, text="导入文件", command=import_pack).pack(side="left", padx=(6, 0))
        label(dialog, "想让效果有多明显？", bold=True).pack(anchor="w", pady=(14, 4))
        levels = tk.Frame(dialog, bg=surface)
        levels.pack(fill="x")
        for title_text, value in (("轻微", 0.4), ("均衡 · 推荐", 0.65), ("明显", 0.9)):
            tk.Radiobutton(levels, variable=amount, value=value, text=title_text, indicatoron=False,
                           bg=background, selectcolor="#efcee1", fg=ink, relief="flat", pady=6,
                           font=(font, 10)).pack(side="left", expand=True, fill="x", padx=2)
        label(dialog, "如果衣服或动作开始跑偏，可以调低一档。", color=muted, size=9).pack(anchor="w", pady=5)
        label(dialog, "专用关键词（作者有提供时再填）", bold=True).pack(anchor="w", pady=(8, 4))
        ttk.Entry(dialog, textvariable=words).pack(fill="x")
        scale = tk.Scale(dialog, from_=0, to=1.5, resolution=0.05, orient="horizontal", variable=amount,
                         label="微调强度", bg=surface, highlightthickness=0)
        def toggle_fine():
            if scale.winfo_manager():
                scale.pack_forget()
            else:
                scale.pack(before=actions, fill="x")
        ttk.Button(dialog, text="高级微调", command=toggle_fine).pack(anchor="w", pady=(6, 0))
        actions = tk.Frame(dialog, bg=surface)
        actions.pack(fill="x", pady=(12, 0))

        def apply(remember=False):
            nonlocal reference
            if choice.get() != "关闭" and reference and not multi.get():
                if not messagebox.askyesno("切换增强方式", "使用增强包需要移除当前参考图，是否切换？", parent=dialog):
                    return
                clear_reference()
            lora.set(choice.get())
            strength.set(amount.get())
            trigger.set(words.get().strip() if choice.get() != "关闭" else "")
            if remember and not save_binding():
                return
            dialog.destroy()

        ttk.Button(actions, text="取消", command=dialog.destroy).pack(side="left")
        if name and not multi.get():
            ttk.Button(actions, text="记住此角色", command=lambda: apply(True),
                       style="Generate.TButton").pack(side="right")
        ttk.Button(actions, text="应用", command=apply, style="Studio.TButton").pack(side="right", padx=6)

    pending = []
    running_job = ""
    recent = []
    queue_caption = tk.StringVar(value="生成队列")

    def update_count():
        queue_caption.set(f"队列 · {len(pending)+1}" if running_job else "生成队列")

    def queue_window():
        panel = tk.Toplevel(root, bg=surface, padx=18, pady=16)
        panel.title("生成队列")
        panel.geometry("610x445")
        label(panel, "生成队列", 16, bold=True).pack(anchor="w")
        state = label(panel, "", color=accent, wrap=535)
        state.pack(anchor="w", pady=6)
        label(panel, "排队时已保存每组的提示词和参数。关闭主程序会清空等待任务。", color=muted).pack(anchor="w")
        waiting = tk.Listbox(panel, height=7, bg="#faf5fc", fg=ink, borderwidth=0, font=(font,10),
                             selectbackground="#a34c7c", exportselection=False)
        waiting.pack(fill="both", expand=True, pady=7)
        actions = tk.Frame(panel, bg=surface)
        actions.pack(fill="x")
        history = label(panel, "", color=muted, wrap=540)
        history.pack(anchor="w", pady=9)
        last = None
        def draw():
            nonlocal last
            now = tuple(pending)
            if now != last:
                last = now
                waiting.delete(0,"end")
                for num,(title,_,_) in enumerate(now,1):
                    waiting.insert("end",f"  {num}    {title}")
            state.configure(text=("正在生成   " + running_job) if running_job else "当前没有正在生成的任务")
            history.configure(text="\n".join(recent[-3:]))
        def change(move):
            if waiting.curselection() and last == tuple(pending):
                index = waiting.curselection()[0]
                job = pending.pop(index)
                if move:
                    pending.insert(0,job)
                update_count()
                draw()
        ttk.Button(actions,text="优先生成",command=lambda: change(True)).pack(side="left")
        ttk.Button(actions,text="取消选中",command=lambda: change(False)).pack(side="left",padx=4)
        def clear():
            if pending and messagebox.askyesno("清空等待", "取消所有排队任务？当前任务会继续。",parent=panel):
                pending.clear()
                update_count()
                draw()
        ttk.Button(actions,text="清空等待",command=clear).pack(side="right")
        def tick():
            draw()
            panel.after(350,tick)
        tick()

    nav = tk.Frame(header, bg=header_color)
    nav.pack(side="right", padx=5)
    for index, (caption_text, command) in enumerate((("灵感库", lambda: open_library("角色")),
                                                    ("历史图库", lambda: open_library("历史")),
                                                    ("增强包库", lambda: character_boost(True)),
                                                    ("角色增强", character_boost), ("画质与种子", quality_settings),
                                                    ("生成队列", queue_window))):
        ttk.Button(nav, text=caption_text, command=command, width=9,
                   **({"textvariable":queue_caption} if index == 5 else {}),
                   style="Generate.TButton" if index == 0 else "Studio.TButton").grid(
                       row=index // 3, column=index % 3, sticky="ew", padx=3, pady=1)
    def check_setup():
        import importlib.util
        models = INSTALL / "models"
        checks = {
            "快速试稿 / 局部重绘": models / "diffusion_models" / FAST_MODEL,
            "精细插画": models / "diffusion_models" / FINE_MODEL,
            "提示词编码": models / "text_encoders" / "qwen_3_06b_base.safetensors",
            "图片解码": models / "vae" / "qwen_image_vae.safetensors",
            "参考图底模": models / "diffusion_models" / REFERENCE_MODEL,
            "参考图适配器": models / "loras" / REFERENCE_ADAPTER,
            "参考图插件": INSTALL / "custom_nodes" / "snapref",
            "中文翻译": TRANSLATOR,
            "人物检测": ROOT / "detectors" / "face.onnx",
            "手部检测": ROOT / "detectors" / "hand.onnx",
        }
        missing = [f"{key}   ·   {path.name}" for key,path in checks.items() if not path.exists()]
        missing.extend("组件   ·   " + module for module in ("requests","send2trash","onnxruntime","transformers","safetensors")
                       if importlib.util.find_spec(module) is None)
        basic = all(checks[key].is_file() for key in ("提示词编码","图片解码")) and any(
            checks[key].is_file() for key in ("快速试稿 / 局部重绘","精细插画"))
        win = tk.Toplevel(root, bg=surface, padx=22, pady=19)
        win.title("本机环境与安装指南")
        label(win, "基础模型已找到" if basic else "请先补齐基础模型", 15, bold=True).pack(anchor="w")
        label(win, str(INSTALL), color=muted, wrap=480).pack(anchor="w",pady=5)
        label(win, "底模任选一种，另需提示词编码和图片解码。其余按需安装。",wrap=490).pack(anchor="w")
        label(win, "未找到  /  可按需补充" if missing else "常用文件及组件均已找到", bold=True,
              color=accent).pack(anchor="w",pady=(12,4))
        for text in missing:
            label(win, "·  "+text, size=9).pack(anchor="w")
        label(win, "仅检查文件与组件是否存在。安装后请重启软件。",color=muted,size=9).pack(anchor="w",pady=9)
        row = tk.Frame(win,bg=surface)
        row.pack(fill="x")
        def guide():
            doc = tk.Toplevel(win, bg=surface, padx=15,pady=12)
            doc.title("NekoCanvas · 安装指南与使用说明")
            from tkinter.scrolledtext import ScrolledText
            body = ScrolledText(doc, width=84, height=29, wrap="word", font=(font,10), fg=ink, padx=14,pady=12)
            body.pack(fill="both",expand=True)
            import webbrowser
            body.tag_configure("heading",font=(font,13,"bold"),foreground=accent,spacing1=12,spacing3=6)
            body.tag_configure("code",font=("Consolas",10),background="#f6effa",spacing1=3,spacing3=3)
            code = False
            for line in (ROOT/"README.md").read_text("utf8").split("<!-- APP_GUIDE -->")[-1].splitlines():
                if line.startswith("```"):
                    code = not code
                    continue
                if code or line.startswith("#"):
                    body.insert("end",line.lstrip("# ")+"\n","code" if code else "heading")
                    continue
                start = 0
                for link in re.finditer(r"\[([^\]]+)\]\((https://[^)]+)\)",line):
                    body.insert("end",line[start:link.start()].replace("`",""))
                    tag = "link"+body.index("end-1c")
                    body.tag_configure(tag,foreground="#8054aa",underline=True)
                    body.tag_bind(tag,"<Button-1>",lambda _,url=link[2]:webbrowser.open(url))
                    body.tag_bind(tag,"<Enter>",lambda _:body.configure(cursor="hand2"))
                    body.tag_bind(tag,"<Leave>",lambda _:body.configure(cursor="xterm"))
                    body.insert("end",link[1],tag)
                    start = link.end()
                body.insert("end",line[start:].replace("`","")+"\n")
            body.configure(state="disabled")
        ttk.Button(row,text="查看安装指南",command=guide,style="Generate.TButton").pack(side="left")
        ttk.Button(row,text="打开模型目录",command=lambda: os.startfile(models),state="normal" if models.is_dir() else "disabled").pack(side="right")
    check_link = label(title, "经典版    /    检查本机环境  ›", color=muted, bg=header_color)
    check_link.configure(cursor="hand2")
    check_link.bind("<Button-1>", lambda _: check_setup())
    check_link.pack(anchor="w", pady=(2, 0))

    body = tk.Frame(root, bg=background, padx=20, pady=17)
    body.pack(fill="both", expand=True)
    body.columnconfigure(0, weight=1)
    body.columnconfigure(1, minsize=310)
    body.rowconfigure(0, weight=1)
    editor = tk.Frame(body, bg=surface, padx=20, pady=15)
    editor.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
    sidebar = tk.Frame(body, bg=surface, padx=16, pady=15)
    sidebar.grid(row=0, column=1, sticky="nsew")

    def open_character_library():
        try:
            library = load_character_library()
        except (OSError, ValueError) as exc:
            messagebox.showerror("角色词库", f"无法读取角色词库。\n{exc}", parent=root)
            return
        dialog = tk.Toplevel(root)
        dialog.title("自定义角色")
        dialog.transient(root)
        dialog.configure(bg=surface, padx=18, pady=14)
        label(dialog, "保存角色后，下次只要在提示词里写角色名。", color=muted).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        fields = [tk.StringVar() for _ in range(4)]
        labels = ("角色名", "英文名或罗马字", "作品名", "辨识特征")
        for index, (name, value) in enumerate(zip(labels, fields), start=1):
            label(dialog, name).grid(row=index, column=0, sticky="w", padx=(0, 8), pady=4)
            if index == 1:
                names = ttk.Combobox(dialog, textvariable=value, values=sorted(library), width=37)
                names.grid(row=index, column=1, sticky="ew", pady=4)
            else:
                ttk.Entry(dialog, textvariable=value, width=39).grid(row=index, column=1, sticky="ew", pady=4)
        label(dialog, "特征可以写中文。建议填发型、瞳色、发饰等，换装要求留在提示词里。",
              color=muted, wrap=420).grid(row=5, column=0, columnspan=2, sticky="w", pady=(7, 10))

        def load_selected(_event):
            profile = library[fields[0].get()]
            for field, key in zip(fields[1:], ("english", "series", "features")):
                field.set(profile[key])

        def save():
            try:
                save_character(*(field.get().strip() for field in fields))
            except (OSError, ValueError) as exc:
                messagebox.showerror("无法保存角色", str(exc), parent=dialog)
                return
            status.set(f"已保存「{fields[0].get().strip()}」")
            refresh_character_options()
            dialog.destroy()

        names.bind("<<ComboboxSelected>>", load_selected)
        ttk.Button(dialog, text="保存角色", command=save, style="Generate.TButton").grid(
            row=6, column=1, sticky="e")
        names.focus_set()

    editor_header = tk.Frame(editor, bg=surface)
    editor_header.pack(fill="x")
    label(editor_header, "你想画什么？", 15, bold=True).pack(side="left")
    multi = tk.BooleanVar(value=False)
    tk.Checkbutton(editor_header, text="多人合绘", variable=multi, command=lambda: switch_mode(),
                   font=(font, 10, "bold"), fg=accent, bg=surface, activebackground=surface,
                   selectcolor="#f6e2ee").pack(side="left", padx=9)
    ttk.Button(editor_header, text="自定义角色…", command=open_character_library,
               style="Studio.TButton", width=0).pack(side="right")
    def tidy():
        before = entry.get("1.0", "end-1c")
        after = tidy_prompt(before, inserted.values(), multi.get())
        if after != before:
            entry.edit_separator()
            entry.replace("1.0", "end-1c", after)
            entry.edit_separator()
            entry.focus_set()
            status.set("已整理，可按 Ctrl+Z 撤销。")
        else:
            status.set("没有可整理的内容。试试单独一行输入：正面全身，柔光")
        if re.search(r"full body|全身", after, re.I) and re.search(r"upper body|close-up|半身|特写", after, re.I):
            status.set("构图可能冲突，请在全身、半身、特写中保留一种。")

    ttk.Button(editor_header, text="整理提示词", command=tidy,
               style="Studio.TButton", width=0).pack(side="right", padx=3)
    hint = label(editor, "用右侧预设填词，也可以在这里补充动作、构图或光线。", color=muted, wrap=465)
    hint.pack(anchor="w", pady=(3, 9))
    field = tk.Frame(editor, bg="#f8f6fc")
    field.pack(fill="both", expand=True)
    entry = tk.Text(field, height=4, width=1, wrap="word", font=(font, 11),
                    bg="#f8f6fc", fg=ink, insertbackground=accent, padx=11, pady=10,
                    relief="flat", highlightthickness=1, highlightbackground="#ded6ed",
                    highlightcolor=accent, undo=True)
    entry.pack(side="left", fill="both", expand=True)
    scroll = ttk.Scrollbar(field, orient="vertical", command=entry.yview)
    scroll.pack(side="right", fill="y")
    entry.configure(yscrollcommand=scroll.set)

    reference = None
    focus_box = None
    fidelity = tk.StringVar(value="均衡")
    ref_mode = tk.StringVar(value="角色")
    ref_name = tk.StringVar(value="未选择")
    ref_details = tk.StringVar(value="直接写人物、服装和场景。")
    fast_details = tk.StringVar(value="Anima Turbo v1.1  ·  768 × 1152")
    fine_details = tk.StringVar(value="Anima Aesthetic v1.1  ·  960 × 1440")
    reference_title = label(editor, "参考图（可选）", 12, bold=True)
    reference_title.pack(anchor="w", pady=(13, 3))
    reference_controls = tk.Frame(editor, bg=surface)
    reference_controls.pack(fill="x")

    def update_reference():
        crop_button.configure(state="normal" if reference else "disabled",
                              text="已框选" if focus_box else "框选")
        fidelity_box.configure(state="readonly" if reference else "disabled")
        reference_type.configure(state="readonly" if reference else "disabled")
        remove_reference.configure(state="normal" if reference else "disabled")
        name = reference.name if reference else ""
        ref_name.set(name if len(name) <= 30 else name[:27] + "…")
        fast_details.set(("Anima Base + SnapRef" if reference else "Anima Turbo v1.1") + "  ·  768 × 1152")
        fine_details.set(("Anima Base + SnapRef" if reference else "Anima Aesthetic v1.1") + "  ·  960 × 1440")
        if reference:
            ref_details.set(
                ref_name.get() + " · " + ("仅使用框内区域。" if focus_box else "可框选单个人物。")
                + ("请在提示词里写角色和场景。" if ref_mode.get() == "仅画风" else "可直接描述新服装、动作和背景。")
            )
        else:
            ref_details.set("直接写人物、服装和场景。")

    def use_reference(path):
        nonlocal reference, focus_box
        if multi.get():
            messagebox.showinfo("参考图", "请先关闭多人合绘，再选参考图。", parent=root)
            return False
        if not path.is_file():
            return False
        if lora.get() != "关闭":
            if not messagebox.askyesno("切换增强方式", "使用参考图会关闭角色增强包，是否继续？", parent=root):
                return False
            lora.set("关闭")
            trigger.set("")
        reference, focus_box = path, None
        update_reference()
        return True

    def select_reference():
        filename = filedialog.askopenfilename(parent=root, title="选择参考图",
                                              filetypes=[("图片", "*.png *.jpg *.jpeg *.webp")])
        if filename:
            use_reference(Path(filename))

    def clear_reference():
        nonlocal reference, focus_box
        reference, focus_box = None, None
        update_reference()

    def crop_reference():
        def set_box(box):
            nonlocal focus_box
            focus_box = box
            update_reference()
        if reference and reference.is_file():
            try:
                retouch.editor(root, reference, None, set_box, focus=True, initial=focus_box)
            except OSError:
                messagebox.showerror("无法打开参考图", "请重新选择可读取的图片。", parent=root)

    ttk.Button(reference_controls, text="选择图片…", command=select_reference,
               style="Studio.TButton").pack(side="left")
    reference_type = ttk.Combobox(reference_controls, textvariable=ref_mode, values=list(REFERENCE_MODES),
                                  width=10, state="disabled")
    reference_type.pack(side="left", padx=7)
    fidelity_box = ttk.Combobox(reference_controls, textvariable=fidelity, values=list(FIDELITY),
                                width=8, state="disabled")
    fidelity_box.pack(side="left", padx=(0, 5))
    reference_type.bind("<<ComboboxSelected>>", lambda _: update_reference())
    remove_reference = ttk.Button(reference_controls, text="移除", command=clear_reference,
                                  state="disabled", style="Studio.TButton")
    remove_reference.pack(side="left")
    reference_info = label(editor, "", color=muted, wrap=425)
    reference_info.configure(textvariable=ref_details)
    reference_info.pack(anchor="w", pady=(2, 0))
    crop_button = ttk.Button(reference_controls, text="框选", state="disabled", width=6, command=crop_reference)
    crop_button.pack(side="left", padx=3)

    mode = tk.StringVar(value=FINE if (INSTALL / "models" / "diffusion_models" / FINE_MODEL).is_file() else FAST)
    quality_title = tk.Frame(editor, bg=surface)
    quality_title.pack(fill="x", pady=(9, 2))
    label(quality_title, "画质", 12, bold=True).pack(side="left")
    batch = tk.IntVar(value=1)
    stop_after = threading.Event()
    batch_button = ttk.Button(quality_title, text="停止本组", state="disabled", command=stop_after.set)
    batch_button.pack(side="right", padx=3)
    ttk.Combobox(quality_title, textvariable=batch, state="readonly", values=(1, 2, 3, 4, 6, 8),
                 width=3).pack(side="right")
    label(quality_title, "生成张数", color=muted).pack(side="right", padx=5)
    for name, details in ((FAST, fast_details), (FINE, fine_details)):
        ttk.Radiobutton(editor, text=name, variable=mode, value=name,
                        style="Studio.TRadiobutton").pack(anchor="w")
        model_info = label(editor, "", color=muted)
        model_info.configure(textvariable=details)
        model_info.pack(anchor="w", padx=(23, 0), pady=(0, 4))

    buttons = tk.Frame(editor, bg=surface)
    buttons.pack(fill="x", pady=(9, 0))
    progress = ttk.Progressbar(editor, mode="indeterminate", style="Studio.Horizontal.TProgressbar")
    progress.pack(fill="x", pady=(12, 3))
    status = tk.StringVar(value="就绪")
    status_line = label(editor, "", color=muted, wrap=430)
    status_line.configure(textvariable=status)
    status_line.pack(anchor="w")

    preview_pane = tk.Frame(body, bg=surface, padx=12, pady=14)
    label(preview_pane, "作品预览", 13, bold=True).pack(anchor="w")
    preview_title = tk.StringVar(value="等待生成")
    caption = label(preview_pane, "", color=muted, wrap=238)
    caption.configure(textvariable=preview_title)
    caption.pack(anchor="w", pady=(2, 6))
    preview = tk.Canvas(preview_pane, width=1, height=1, bg="#f5f0fa", highlightthickness=0, cursor="hand2")
    preview.pack(fill="both", expand=True)
    label(preview_pane, "点击图片放大查看", color=muted, size=9).pack(pady=(8, 0))
    compact = tk.Canvas(sidebar, width=260, height=106, bg="#f5f0fa", highlightthickness=0, cursor="hand2")
    picker_title = label(sidebar, "搭配预设", 13, bold=True)
    picker_title.pack(anchor="w", pady=(8, 1))
    label(sidebar, "选中即填入左侧，可以直接编辑。", color=muted).pack(anchor="w", pady=(0, 5))
    picker = tk.Frame(sidebar, bg="#f8f2fb", padx=8, pady=4)
    picker.pack(fill="x")
    picker.columnconfigure(1, weight=1)
    none = "不使用"
    inserted = {}
    character_options = {}

    def set_fragment(category, value):
        old = inserted.get(category)
        text = entry.get("1.0", "end-1c")
        lines = text.split("\n")
        if old in lines:
            index = lines.index(old)
            entry.delete(f"{index + 1}.0", f"{index + 2}.0")
        if value and value not in entry.get("1.0", "end-1c").split("\n"):
            if entry.get("1.0", "end-1c").strip() and not entry.get("1.0", "end-1c").endswith("\n"):
                entry.insert("end-1c", "\n")
            entry.insert("end-1c", value)
            entry.see("end")
        inserted[category] = value

    def add_picker(row, category, options, on_select=None):
        label(picker, category, bg="#f8f2fb", bold=True).grid(row=row, column=0, padx=(0, 7), pady=1)
        combo = ttk.Combobox(picker, values=(none, *options), state="readonly", width=20, height=16)
        combo.set(none)
        combo.grid(row=row, column=1, sticky="ew", pady=1)

        def select(_):
            value = options.get(combo.get(), "")
            if on_select is None:
                set_fragment(category, value)
            else:
                on_select(value)

        combo.bind("<<ComboboxSelected>>", select)
        return combo

    def sync_hosiery():
        value = HOSIERY.get(hosiery_picker.get(), DEFAULT_HOSIERY.get(outfit_picker.get(), ""))
        if value != inserted.get("袜装", ""):
            set_fragment("袜装", value)

    def select_outfit(value):
        set_fragment("服装", value)
        sync_hosiery()

    character_picker = add_picker(0, "角色", character_options)
    character_picker.bind("<<ComboboxSelected>>", load_binding, add="+")
    scene_picker = add_picker(1, "场景", SCENES)
    style_picker = add_picker(2, "画风", STYLES)
    outfit_picker = add_picker(3, "服装", OUTFITS, select_outfit)
    hosiery_picker = add_picker(4, "袜装", HOSIERY, lambda _: sync_hosiery())
    action_picker = add_picker(5, "动作", ACTIONS)
    expression_picker = add_picker(6, "表情", EXPRESSIONS)
    facial_detail_picker = add_picker(7, "面部细节", FACIAL_DETAILS)

    def refresh_character_options():
        character_options.update(character_catalog())
        character_picker.configure(values=(none, *character_options))
        for row in cast_rows:
            row[0].configure(values=tuple(character_options))

    cast_rows = []
    refresh_character_options()

    styles.configure("Cast.TCombobox", postoffset=(0, 0, 180, 0))
    panel = tk.Frame(editor, bg="#f8f2fb", padx=8, pady=6)
    toolbar = tk.Frame(panel, bg="#f8f2fb")
    toolbar.pack(fill="x")
    count = tk.IntVar(value=2)
    for size in POSITIONS:
        tk.Radiobutton(toolbar, text=f"{size} 人", variable=count, value=size, indicatoron=False,
                       bg="#eee5fa", fg=ink, selectcolor="#f3cce1", relief="flat", width=5,
                       font=(font, 10), command=lambda: update_cast()).pack(side="left", padx=1)
    interaction = ttk.Combobox(toolbar, state="readonly", width=17)
    interaction.set("各自动作")
    interaction.pack(side="right")
    label(toolbar, "互动", bg="#f8f2fb").pack(side="right", padx=5)
    table = tk.Frame(panel, bg="#f8f2fb")
    table.pack(fill="x", pady=(4, 0))
    for column, title_text in enumerate(("位置", "角色", "动作", "表情", "服装")):
        label(table, title_text, bg="#f8f2fb", color=muted).grid(row=0, column=column, sticky="w")
        table.columnconfigure(column, weight=(0, 5, 3, 3, 3)[column])
    places = []
    for index in range(4):
        place = label(table, "", bg="#f8f2fb", color=accent, bold=True)
        place.grid(row=index + 1, column=0, sticky="w", padx=(0, 4))
        places.append(place)
        row = []
        for column, options in enumerate((character_options, ACTIONS, EXPRESSIONS, OUTFITS), 1):
            values = tuple(options) if column == 1 else (none, *options)
            box = ttk.Combobox(table, values=values, state="readonly", width=1, height=15,
                               style="Cast.TCombobox")
            box.set("选角色" if column == 1 else none)
            box.grid(row=index + 1, column=column, sticky="ew", padx=2, pady=2)
            row.append(box)
        cast_rows.append(row)

    def update_cast(_event=None):
        size = count.get()
        interaction.configure(values=(*INTERACTIONS, *(PAIR_ACTIONS if size == 2 else ())))
        if interaction.get() not in interaction["values"]:
            interaction.set("各自动作")
        positions = {2: ("左", "右"), 3: ("左", "中", "右"), 4: ("左", "中左", "中右", "右")}
        for index, row in enumerate(cast_rows):
            if index < size:
                places[index].configure(text=positions[size][index])
                row[1].configure(state="readonly" if interaction.get() == "各自动作" else "disabled")
            for widget in (places[index], *row):
                if index < size:
                    widget.grid()
                else:
                    widget.grid_remove()

    interaction.bind("<<ComboboxSelected>>", update_cast)
    update_cast()
    shared = (scene_picker, style_picker)
    individual = (character_picker, action_picker, expression_picker, outfit_picker)
    drafts = {}
    reference_widgets = (reference_title, reference_controls, reference_info)
    group_tip = tk.Frame(sidebar, bg=surface)
    label(group_tip, "快速加人", bold=True).pack(anchor="w")
    search = ttk.Entry(group_tip)
    search.pack(fill="x", pady=3)
    matches = tk.Listbox(group_tip, height=4, font=(font, 9), relief="flat", bg="#f8f2fb",
                         fg=ink, selectbackground=accent, exportselection=False)
    matches.pack(fill="x")
    label(group_tip, "搜角色名或作品，单击加入空位。\n互动会临时替代个人动作。", color=muted, size=9).pack(anchor="w")

    def filter_cast(_event=None):
        query = search.get().strip().casefold()
        matches.delete(0, "end")
        for choice, name in character_options.items():
            if query in choice.casefold() or query in name.casefold():
                matches.insert("end", choice)

    def add_match(_event):
        if not matches.curselection():
            return
        choice = matches.get(matches.curselection()[0])
        people = [row[0] for row in cast_rows[:count.get()]]
        if any(box.get() == choice for box in people):
            status.set("这位角色已在画面中。")
            return
        for box in people:
            if box.get() not in character_options:
                box.set(choice)
                search.delete(0, "end")
                filter_cast()
                search.focus_set()
                status.set(f"已加入 {choice}")
                return
        status.set("站位已满，可增加人数或在左侧更换角色。")

    search.bind("<KeyRelease>", filter_cast)
    matches.bind("<<ListboxSelect>>", add_match)

    def switch_mode():
        enabled = multi.get()
        if not enabled:
            load_binding()
        else:
            lora.set("关闭")
            trigger.set("")
        current = entry.get("1.0", "end-1c")
        drafts[not enabled] = (current, inserted.copy(), [box.get() for box in shared])
        if enabled:
            for widget in reference_widgets:
                widget.pack_forget()
            panel.pack(before=field, fill="x", pady=(0, 5))
            entry.configure(height=2)
            filter_cast()
            hint.configure(text="从左到右选人，下方填写共同场景和构图。多人使用横图。")
            group_tip.pack(after=picker, fill="x", pady=4)
            example_button.configure(state="disabled")
            if enabled not in drafts:
                for box, source in zip(cast_rows[0], individual):
                    if source.get() != none:
                        box.set(source.get())
                personal = {inserted.get(key) for key in ("角色", "动作", "服装", "表情", "袜装", "面部细节")}
                common = "\n".join(line for line in current.splitlines() if line not in personal)
                drafts[enabled] = (common, {k: v for k, v in inserted.items() if k in ("场景", "画风")},
                                   [box.get() for box in shared])
        else:
            panel.pack_forget()
            entry.configure(height=4)
            group_tip.pack_forget()
            example_button.configure(state="normal")
            hint.configure(text="用右侧预设填词，也可以在这里补充动作、构图或光线。")
            reference_title.pack(before=quality_title, anchor="w", pady=(13, 3))
            reference_controls.pack(before=quality_title, fill="x")
            reference_info.pack(before=quality_title, anchor="w", pady=(2, 0))
        for child in picker.winfo_children():
            if int(child.grid_info().get("row", -1)) in (1, 2):
                continue
            if enabled:
                child.grid_remove()
            else:
                child.grid()
        content, fragments, selections = drafts[enabled]
        entry.delete("1.0", "end")
        entry.insert("1.0", content)
        entry.edit_reset()
        inserted.clear()
        inserted.update(fragments)
        for box, selection in zip(shared, selections):
            box.set(selection)
        fast_details.set("Anima Turbo v1.1  ·  1152 × 768")
        fine_details.set("Anima Aesthetic v1.1  ·  1440 × 960")
        if not enabled:
            update_reference()

    preset = tk.StringVar(value=RECOMMENDED)
    quality_row = tk.Frame(sidebar, bg=surface)
    quality_row.pack(fill="x", pady=(6, 2))
    label(quality_row, "质量词预设", 10, bold=True).pack(side="left", padx=(0, 7))
    ttk.Combobox(quality_row, textvariable=preset, values=(RECOMMENDED, CUSTOM),
                 state="readonly", width=19).pack(side="left", fill="x", expand=True)
    saved = None
    last_prompt = None
    events = SimpleQueue()
    busy = False

    images = studio.pictures(OUTPUT)
    preview_path = images[0] if images else None
    if preview_path:
        preview_title.set(preview_path.name)
    layout_wide = None
    redraw = None

    def draw_preview():
        canvas = preview if layout_wide else compact
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        canvas.photo = studio.thumbnail(preview_path, (max(1, width-6), max(1, height-6))) if preview_path else None
        if canvas.photo:
            canvas.create_image(width/2, height/2, image=canvas.photo)
        else:
            canvas.create_text(width/2, height/2, text="生成后在这里查看图片", fill=muted, font=(font, 10))

    def resize_preview(event):
        nonlocal layout_wide, redraw
        if event.widget != root:
            return
        wide = event.width >= 1160
        if wide != layout_wide:
            layout_wide = wide
            if wide:
                compact.pack_forget()
                preview_pane.grid(row=0, column=2, sticky="nsew", padx=(14, 0))
            else:
                preview_pane.grid_remove()
                compact.pack(before=picker_title)
        body.columnconfigure(2, minsize=int(event.width * 0.27) if wide else 0)
        if redraw:
            root.after_cancel(redraw)
        redraw = root.after(110, draw_preview)

    def load_preview(path):
        nonlocal preview_path
        preview_path = path
        draw_preview()

    root.bind("<Configure>", resize_preview)
    for canvas in (preview, compact):
        canvas.bind("<Button-1>", lambda _: studio.viewer(root, preview_path, restore_recipe, (edit_image, use_reference)) if preview_path else None)

    pickers = {"角色": character_picker, "服装": outfit_picker, "场景": scene_picker,
               "画风": style_picker, "袜装": hosiery_picker, "动作": action_picker,
               "表情": expression_picker, "面部细节": facial_detail_picker}
    catalogs = {"角色": character_options, "服装": OUTFITS, "场景": SCENES, "画风": STYLES,
                "袜装": HOSIERY, "动作": ACTIONS, "表情": EXPRESSIONS, "面部细节": FACIAL_DETAILS}
    variables = {"mode": mode, "preset": preset, "regional": regional, "enhance": enhance,
                 "face": face_fix, "hand": hand_fix, "export": export, "lora": lora,
                 "strength": strength, "trigger": trigger, "ref_mode": ref_mode, "fidelity": fidelity}
    imported_prompt = None
    restored_faces = {}

    def edit_image(path, previous=None):
        if busy:
            messagebox.showinfo("局部重绘", "请等待当前生成结束。", parent=root)
            return
        def run_edit(source, prompt, box, amount, report):
            seed = random.randrange(2**48)
            result = generate(prompt, report, mode=FAST, seed=seed, patch=(source, box, amount))
            studio.write_json(studio.recipe_path(result), {
                "original": source.name, "edit": True, "prompt": prompt,
                "seed": seed, "box": box, "amount": amount, "image_stamp": result.stat().st_mtime_ns})
            return result
        def complete(result):
            nonlocal original_path, last_prompt
            original_path = path
            original_button.configure(state="normal")
            last_prompt = None
            prompt_view.configure(state="disabled")
            finished(result, "重绘已另存，可在大图中对比原图。")
        try:
            retouch.editor(root, path, run_edit, complete, initial=(previous or {}).get("box"), previous=previous)
        except OSError:
            messagebox.showerror("无法重绘", "无法读取图片，请重新选择。", parent=root)

    def open_library(initial):
        def choose(category, choice):
            if multi.get() and category not in ("场景", "画风"):
                if category == "角色":
                    people = [row[0] for row in cast_rows[:count.get()]]
                    for box in people:
                        if box.get() not in character_options and all(p.get() != choice for p in people):
                            box.set(choice)
                            status.set(f"已加入 {choice}")
                            return True
                messagebox.showinfo("多人合绘", "请在左侧按站位更换角色、动作、表情和服装。", parent=root)
                return False
            box = pickers[category]
            box.set(choice)
            box.event_generate("<<ComboboxSelected>>")
            return True
        studio.browse(root, OUTPUT, catalogs, choose, restore_recipe, initial, (edit_image, use_reference))

    def snapshot(prompt, seed):
        return {"prompt": prompt, "seed": seed, "multi": multi.get(), "interaction": interaction.get(),
                "cast": [[box.get() for box in row] for row in cast_rows[:count.get()]] if multi.get() else [],
                "focus": focus_box if reference and not multi.get() else None,
                "reference": str(reference) if reference and not multi.get() else "",
                "choices": {key: box.get() for key, box in pickers.items()},
                "fragments": inserted.copy(), "settings": {key: var.get() for key, var in variables.items()}}

    def restore_recipe(path, recipe, old_prompt, old_seed):
        nonlocal reference, focus_box, saved, imported_prompt, restored_faces, original_path, last_prompt
        if busy:
            status.set("生成结束后即可复用历史设置。")
            return False
        if entry.get("1.0", "end-1c").strip() and not messagebox.askyesno(
                "复用历史", "用这张图的设置替换当前编辑内容？", parent=root):
            return False
        is_group = bool(recipe.get("multi"))
        if is_group != multi.get():
            multi.set(is_group)
            switch_mode()
        for key, box in pickers.items():
            if not is_group or box in shared:
                box.set(recipe.get("choices", {}).get(key, none))
        if is_group:
            count.set(len(recipe["cast"]))
            for row, values in zip(cast_rows, recipe["cast"]):
                for box, value in zip(row, values):
                    box.set(value)
            interaction.set(recipe["interaction"])
            update_cast()
        inserted.clear()
        inserted.update(recipe.get("fragments", {}))
        imported_prompt = recipe.get("prompt", old_prompt) if recipe.get("compiled", not recipe) else None
        restored_faces = recipe.get("face_bindings", {})
        if not recipe:
            lora.set("关闭")
            trigger.set("")
        original_path = path.parent / Path(recipe["original"]).name if recipe.get("original") else None
        original_button.configure(state="normal" if original_path and original_path.is_file() else "disabled")
        last_prompt = None
        prompt_view.configure(state="disabled")
        entry.delete("1.0", "end")
        entry.insert("1.0", recipe.get("prompt", old_prompt))
        entry.edit_reset()
        seed_text.set(str(recipe.get("seed", old_seed)) if recipe or old_seed is not None else "")
        fidelity.set("均衡")
        for key, value in recipe.get("settings", {}).items():
            if key in variables:
                variables[key].set(value)
        focus_box = recipe.get("focus")
        reference = Path(recipe["reference"]) if recipe.get("reference") else None
        missing = reference and not reference.is_file()
        if missing:
            reference = None
        if not is_group:
            update_reference()
        saved = path
        load_preview(path)
        preview_title.set(path.name)
        view.configure(state="normal")
        status.set("原参考图已移动，请重新选择。" if missing else
                   "已恢复生成设置" if recipe else "旧图仅取回英文提示词与种子，请检查其他设置。")
        return True

    def fill_example():
        if entry.get("1.0", "end").strip():
            if not messagebox.askyesno("填入示例", "用示例替换当前提示词？", parent=root):
                return
        entry.delete("1.0", "end")
        inserted.clear()
        for combo in (hosiery_picker, expression_picker, facial_detail_picker):
            combo.set(none)
        for combo, choice in ((character_picker, "邦邦 · 丰川祥子"), (outfit_picker, "浅蓝紫藤振袖"),
                              (scene_picker, "紫藤庭院"), (style_picker, "柔光日系插画"),
                              (action_picker, "日常 · 拿折扇")):
            combo.set(choice)
            combo.event_generate("<<ComboboxSelected>>")
        entry.insert("end-1c", "\nFull body, both sandals visible, room below her feet.")
        entry.focus_set()

    def show_folder():
        OUTPUT.mkdir(parents=True, exist_ok=True)
        os.startfile(OUTPUT)

    def show_image():
        if saved and saved.is_file():
            os.startfile(saved)

    def show_prompt():
        if not last_prompt:
            return
        window = tk.Toplevel(root)
        window.title("实际发送的提示词")
        window.geometry("620x370")
        window.transient(root)
        field = tk.Text(window, wrap="word", padx=12, pady=10, font=(font, 10))
        field.pack(fill="both", expand=True)
        positive, negative = last_prompt
        field.insert("1.0", f"正向提示词\n{positive}\n\n负向提示词\n{negative}")
        field.configure(state="disabled")

    review_row = tk.Frame(sidebar, bg=surface)
    review_row.pack(fill="x", pady=(5, 0))
    original_path = None
    prompt_view = ttk.Button(review_row, text="查看实际提示词", command=show_prompt,
                             state="disabled", style="Studio.TButton", width=0)
    prompt_view.pack(side="left")
    original_button = ttk.Button(review_row, text="查看原图", command=lambda: studio.viewer(root, original_path),
                                 state="disabled", style="Studio.TButton", width=0)
    original_button.pack(side="left", padx=4)

    def sync_files():
        nonlocal saved, original_path, last_prompt
        if preview_path and not preview_path.is_file():
            preview_title.set("图片已移除")
            load_preview(None)
            last_prompt = None
            prompt_view.configure(state="disabled")
        if saved and not saved.is_file():
            saved = None
            view.configure(state="disabled")
        if original_path and not original_path.is_file():
            original_path = None
            original_button.configure(state="disabled")
        if reference and not reference.is_file():
            clear_reference()
        root.after(900, sync_files)
    root.after(900, sync_files)

    def start_next():
        nonlocal busy, running_job
        running_job, total, work = pending.pop(0)
        busy = True
        stop_after.clear()
        update_count()
        run.configure(text="加入队列")
        original_button.configure(state="disabled")
        status.set("正在准备…")
        progress.configure(mode="indeterminate",value=0)
        progress.start(12)
        batch_button.configure(state="normal" if total > 1 else "disabled")
        threading.Thread(target=work, daemon=True).start()

    def finished(path, message):
        nonlocal saved, busy, running_job
        busy = False
        progress.stop()
        progress.configure(mode="determinate", value=100 if path else 0)
        batch_button.configure(state="disabled")
        if path:
            saved = path
            preview_title.set(f"最新生成 · {path.name}")
            load_preview(path)
            view.configure(state="normal")
        status.set(message)
        run.configure(text="生成图片")
        if running_job:
            recent.append(f"{running_job[:26]}   ·   {message[:62]}")
            del recent[:-3]
            running_job = ""
            update_count()
            if pending:
                start_next()

    def receive():
        nonlocal last_prompt, original_path
        try:
            while True:
                event, value = events.get_nowait()
                if event == "status":
                    status.set(value)
                    step = re.search(r"采样 (\d+)/(\d+) 步",value)
                    if step:
                        progress.stop()
                        progress.configure(mode="determinate",value=int(step[1])*100/int(step[2]))
                    elif str(progress["mode"]) != "indeterminate":
                        progress.configure(mode="indeterminate",value=0)
                        progress.start(12)
                elif event == "original":
                    original_path = value
                    original_button.configure(state="normal" if value else "disabled")
                elif event == "preview":
                    preview_title.set(value.name)
                    load_preview(value)
                elif event == "seed":
                    last_seed.set(value)
                elif event == "prompt":
                    last_prompt = value
                    prompt_view.configure(state="normal")
                else:
                    finished(*value)
        except Empty:
            pass
        if busy:
            root.after(100, receive)

    def submit(_event=None):
        prompt = entry.get("1.0", "end").strip()
        cast = []
        selected_interaction = interaction.get()
        if multi.get():
            for person, action, expression, outfit in cast_rows[:count.get()]:
                name = character_options.get(person.get())
                if not name:
                    status.set("请为每个位置选择角色。")
                    person.focus_set()
                    return "break"
                if any(other[0] == name for other in cast):
                    status.set("角色重复了，请为每个位置选择不同的人。")
                    return "break"
                cast.append((name, ACTIONS.get(action.get(), ""), EXPRESSIONS.get(expression.get(), ""),
                             OUTFITS.get(outfit.get(), "")))
        elif not prompt:
            status.set("请先输入提示词。")
            entry.focus_set()
            return "break"
        lower = prompt.lower()
        warnings = []
        if any(word in lower for word in ("full body", "全身")) and any(
                word in lower for word in ("close-up", "closeup", "特写", "半身", "upper body")):
            warnings.append("全身和近景要求同时出现，可能会裁掉脚部。")
        if cast and re.search(r"\bsolo\b|单人照|仅一人", lower):
            warnings.append("多人合绘中出现了单人要求。")
        if any(word in lower for word in ("eyes closed", "closed eyes", "闭眼")) and any(
                word in lower for word in ("directly at the viewer", "catchlights", "直视镜头")):
            warnings.append("闭眼和眼神光或直视镜头可能冲突。")
        if warnings and not messagebox.askyesno("检查提示词", "\n".join(warnings) + "\n仍然生成吗？", parent=root):
            return "break"
        raw_seed = seed_text.get().strip()
        if raw_seed and (not raw_seed.isdecimal() or len(raw_seed) > 20 or int(raw_seed) >= 2**64):
            status.set("请在「画质与种子」中输入 0 到 18446744073709551615 的整数。")
            return "break"
        seed = int(raw_seed) if raw_seed else random.randrange(2**48)
        repairs = tuple(kind for kind, flag in (("face", face_fix), ("hand", hand_fix)) if flag.get())
        if repairs and any(not (ROOT / "detectors" / f"{kind}.onnx").exists() for kind in repairs):
            status.set("请先运行 setup_detailer.py 安装修复模型，或关闭局部重绘。")
            return "break"
        if not cast and reference and lora.get() != "关闭":
            if not messagebox.askyesno("选择增强方式", "已选择参考图，本次暂时跳过增强包并使用参考图吗？", parent=root):
                return "break"
            lora.set("关闭")
            trigger.set("")
        if lora.get() != "关闭" and not (INSTALL / "models" / "loras" / lora.get()).is_file():
            status.set("找不到绑定的增强包，请在「角色增强」中重新选择。")
            return "break"
        face_bindings = [restored_faces.get(person[0], bindings.get(person[0])) for person in cast] if face_fix.get() else []
        for binding in face_bindings:
            if binding and not (INSTALL / "models" / "loras" / binding["lora"]).is_file():
                status.set(f"角色增强包缺失：{binding['lora']}")
                return "break"
        recipe = snapshot(prompt, seed)
        recipe["compiled"] = not cast and prompt == imported_prompt
        recipe["face_bindings"] = {person[0]: binding for person, binding in zip(cast, face_bindings)}

        def remember_original(path):
            recipe["original"] = path.name
            events.put(("original", path))

        options = dict(seed=seed, focus=focus_box, fidelity=FIDELITY.get(fidelity.get(), 0.8), regional=regional.get(), enhance=enhance.get(), compiled=recipe["compiled"],
                       face_bindings=face_bindings, on_original=remember_original,
                       lora="" if lora.get() == "关闭" else lora.get(), strength=strength.get(),
                       trigger=trigger.get().strip() if lora.get() != "关闭" else "", repairs=repairs,
                       export_size=sizes[export.get()])
        selected_mode = mode.get()
        selected_reference = None if cast else reference
        selected_ref_mode = REFERENCE_MODES[ref_mode.get()]
        selected_preset = preset.get()
        total = batch.get()
        def work():
            path = None
            completed = 0
            missing_records = 0
            for index in range(total):
                if index and stop_after.is_set():
                    break
                current = (seed + index) % 2**64
                options["seed"] = recipe["seed"] = current
                recipe.pop("original", None)
                events.put(("original", None))
                prefix = f"{index+1}/{total} · " if total > 1 else ""
                def report(message):
                    events.put(("status", prefix + message))
                try:
                    path = generate(prompt, report, selected_mode, reference=selected_reference,
                                    reference_mode=selected_ref_mode, preset=selected_preset,
                                    cast=cast, interaction=selected_interaction,
                                    on_prompt=lambda *values: events.put(("prompt", values)), **options)
                except Exception as exc:
                    events.put(("finished", (path, f"{prefix}{exc}")))
                    return
                completed += 1
                events.put(("seed", str(current)))
                try:
                    recipe["image_stamp"] = path.stat().st_mtime_ns
                    studio.write_json(studio.recipe_path(path), recipe)
                except OSError:
                    missing_records += 1
                if index + 1 < total:
                    events.put(("preview", path))
            message = f"已保存 {completed}/{total} 张 · 最后种子 {current}"
            if missing_records:
                message += f" · {missing_records} 张未写入设置"
            events.put(("finished", (path, message)))

        summary = " / ".join(person[0] for person in cast) or " ".join(prompt.split())
        pending.append((f"{total} 张 · {selected_mode} · {summary[:44]}", total, work))
        if busy:
            update_count()
            status.set(f"已加入队列，前面有 {len(pending)} 组任务。")
        else:
            start_next()
            root.after(100, receive)
        return "break"

    run = ttk.Button(buttons, text="生成图片", command=submit, style="Generate.TButton", width=0)
    run.pack(side="left")
    example_button = ttk.Button(buttons, text="填入示例", command=fill_example, style="Studio.TButton", width=0)
    example_button.pack(side="left", padx=5)
    view = ttk.Button(buttons, text="打开图片", state="disabled", command=show_image, style="Studio.TButton", width=0)
    view.pack(side="left", padx=(0, 5))
    ttk.Button(buttons, text="打开目录", command=show_folder, style="Studio.TButton", width=0).pack(side="left")
    def exit_app():
        if busy and not messagebox.askyesno("退出创作", "仍有生成任务。退出会丢失排队任务，当前图片可能无法记录设置。确定退出？", parent=root):
            return
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", exit_app)
    root.bind("<Control-Return>", submit)
    entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    if sys.argv[1:] == ["--classic"]:
        open_window()
    elif len(sys.argv) > 1:
        parser = argparse.ArgumentParser()
        parser.add_argument("prompt", nargs="+")
        parser.add_argument("--fine", action="store_true")
        parser.add_argument("--seed", type=int)
        parser.add_argument("--reference", type=Path)
        parser.add_argument("--reference-mode", choices=REFERENCE_MODES.values(), default="char")
        args = parser.parse_args()
        print(generate(" ".join(args.prompt), print, FINE if args.fine else FAST, args.seed,
                       args.reference, args.reference_mode))
    else:
        try:
            import workbench
            workbench.launch()
        except Exception:
            import traceback
            (ROOT/"workbench-error.log").write_text(traceback.format_exc(),encoding="utf8")
            open_window()
