"""Local stand-ins for the two cloud-app helper nodes used by
Upload-Image-Pose-Outfit-Edit.

The original workflow references `LocalOptionalGarmentReference` and
`LocalPosePromptControl`, which are internal nodes of the Comfy Cloud app
builder and are not published as a GitHub repository. These classes keep the
exact node names, input names/order and outputs so the graph loads and runs
locally; the prompt wording follows the cloud template captured in the
workflow itself.
"""

import json
import os

import numpy as np
import torch
from PIL import Image, ImageOps

import folder_paths

NO_CHANGE_MARKERS = ("不换装", "保持原服饰", "no-change", "keep-original")
GARMENT_PLACEHOLDER = "不换装-保持原服饰.png"

BASE_PROMPT_KEEP_CLOTHES = (
    "Replace the pose of <image 2> with the pose of the 3D mannequin in <image 1>. "
    "Keep the same character from <image 2>, including identity, face, hairstyle, "
    "all original clothing, clothing colors, and visual style. Keep the original "
    "background where possible. Show only that one person in the new pose. "
    "Do not include the mannequin in the final image."
)

BASE_PROMPT_SWAP_CLOTHES = (
    "Replace the pose of <image 2> with the pose of the 3D mannequin in <image 1>. "
    "Keep the same character from <image 2>, including identity, face, hairstyle "
    "and visual style. Replace the clothing of <image 2> with the outfit shown in "
    "<image 3>, keeping that outfit's design, colors, fabric and details. Keep the "
    "original background where possible. Show only that one person in the new pose. "
    "Do not include the mannequin in the final image."
)

DEFAULT_NEGATIVE = (
    "blurry, low quality, low resolution, deformed body, distorted anatomy, "
    "extra limbs, extra fingers, fused fingers, bad hands, watermark, text, logo, "
    "oversaturated, plastic skin"
)

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")

# ── AI 服装库（可选）：下拉里直接列出素材库里的整套服装，不必先拷进 ComfyUI/input ──
LIBRARY_ENV = "BSAI_OUTFIT_LIBRARY"          # 想换库时设这个环境变量即可
LIBRARY_PREFIX = "lib:"                      # 下拉值前缀，避免和 input 里的同名文件混淆
WEB_PREFIX = "web:"                          # custom_nodes\BSAI-Qwen-Prompt-Enhancer\web 下的图
INCLUDE_THUMBS_ENV = "BSAI_OUTFIT_INCLUDE_THUMBS"   # 设 0 才跳过 *_thumbnails，默认全扫
_DEFAULT_LIBRARY_ROOTS = (
    r"C:\BSAI\AI资料\素材库离线版带网页预览\AI服装",
)
_CUSTOM_NODES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LIB_CACHE = {"root": None, "mtime": None, "names": ()}
_WEB_CACHE = {"root": None, "mtime": None, "names": ()}


def _library_root():
    """服装库根目录：环境变量 > BSAI 服装墙的配置 > 内置默认路径。"""
    env = os.environ.get(LIBRARY_ENV, "").strip()
    if env and os.path.isdir(env):
        return os.path.normpath(env)
    cfg = os.path.join(_CUSTOM_NODES_DIR, "BSAI-Qwen-Prompt-Enhancer", "clothing_library.json")
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            root = str(json.load(f).get("root", "") or "").strip()
        if root and os.path.isdir(root):
            return os.path.normpath(root)
    except Exception:
        pass
    for root in _DEFAULT_LIBRARY_ROOTS:
        if os.path.isdir(root):
            return root
    return ""


def _library_image_names():
    """服装库里的图片，返回 "lib:<相对路径>"；目录没变就复用缓存。"""
    root = _library_root()
    if not root:
        return []
    try:
        mtime = os.stat(root).st_mtime_ns
    except OSError:
        mtime = None
    if _LIB_CACHE["root"] == root and _LIB_CACHE["mtime"] == mtime:
        return list(_LIB_CACHE["names"])
    names = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(_IMAGE_EXTS) and not fn.startswith("."):
                rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
                names.append(LIBRARY_PREFIX + rel)
    names.sort()
    _LIB_CACHE.update(root=root, mtime=mtime, names=tuple(names))
    return list(names)


def _reload_library_cache():
    _LIB_CACHE.update(root=None, mtime=None, names=())
    _WEB_CACHE.update(root=None, mtime=None, names=())


def _web_root():
    root = os.path.join(_CUSTOM_NODES_DIR, "BSAI-Qwen-Prompt-Enhancer", "web")
    return root if os.path.isdir(root) else ""


def _web_image_names():
    """BSAI-Qwen-Prompt-Enhancer\\web 下**所有子文件夹**的图片，返回 "web:<相对路径>"。

    含 *_thumbnails（默认就扫，和下拉里的普通文件一样能选）；不想要缩略图时设
    BSAI_OUTFIT_INCLUDE_THUMBS=0，就会跳过 *_thumbnails 目录只列其余图片。
    """
    root = _web_root()
    if not root:
        return []
    include_thumbs = os.environ.get(INCLUDE_THUMBS_ENV, "1").strip().lower() not in ("0", "false", "no", "off")
    try:
        mtime = os.stat(root).st_mtime_ns
    except OSError:
        mtime = None
    if (_WEB_CACHE["root"] == root and _WEB_CACHE["mtime"] == mtime
            and _WEB_CACHE.get("thumbs") == include_thumbs):
        return list(_WEB_CACHE["names"])
    names = []
    for dirpath, dirnames, filenames in os.walk(root):
        if not include_thumbs:
            dirnames[:] = [d for d in dirnames if not d.lower().endswith("thumbnails")]
        for fn in filenames:
            if fn.lower().endswith(_IMAGE_EXTS) and not fn.startswith("."):
                rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
                names.append(WEB_PREFIX + rel)
    names.sort()
    _WEB_CACHE.update(root=root, mtime=mtime, names=tuple(names), thumbs=include_thumbs)
    return list(names)


def _input_image_names():
    """下拉取值来源：input 相对名 + AI 服装库 "lib:" + BSAI 插件 web "web:"，占位符最前。"""
    try:
        root = folder_paths.get_input_directory()
    except Exception:
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input")
    input_names = []
    if os.path.isdir(root):
        for dirpath, _dirnames, filenames in os.walk(root):
            for fn in filenames:
                if fn.lower().endswith(_IMAGE_EXTS):
                    rel = os.path.relpath(os.path.join(dirpath, fn), root)
                    input_names.append(rel.replace(os.sep, "/"))
    names = _library_image_names() + _web_image_names() + sorted(input_names)
    if GARMENT_PLACEHOLDER not in names:
        names.insert(0, GARMENT_PLACEHOLDER)
    return names or [GARMENT_PLACEHOLDER]


def _is_no_change(name):
    base = os.path.basename(str(name or "")).lower()
    return (not base) or any(m.lower() in base for m in NO_CHANGE_MARKERS)


def _blank_image(size=512):
    arr = np.ones((1, size, size, 3), dtype=np.float32)
    return torch.from_numpy(arr)


def _load_image_tensor(name):
    raw = str(name or "").strip()
    if raw.startswith(LIBRARY_PREFIX):
        path = os.path.join(_library_root(), raw[len(LIBRARY_PREFIX):].replace("/", os.sep))
    elif raw.startswith(WEB_PREFIX):
        path = os.path.join(_web_root(), raw[len(WEB_PREFIX):].replace("/", os.sep))
    elif os.path.isabs(raw):
        path = raw
    else:
        path = raw
        try:
            path = folder_paths.get_annotated_filepath(raw)
        except Exception:
            path = os.path.join(folder_paths.get_input_directory(), raw)
    if not os.path.isfile(path):
        raise ValueError(f"Garment image not found: {name}")
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
            rgba = image.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, "white")
            image = Image.alpha_composite(bg, rgba)
        arr = np.array(image.convert("RGB"), dtype=np.float32) / 255.0
    return torch.from_numpy(arr).unsqueeze(0)


class LocalOptionalGarmentReference:
    """Pick an outfit reference image; leave it empty to keep the original clothes."""

    CATEGORY = "pose"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("服装参考", "自动编辑指令")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": (_input_image_names(), {"image_upload": True}),
            }
        }

    def run(self, image):
        if _is_no_change(image):
            return (_blank_image(), BASE_PROMPT_KEEP_CLOTHES)
        return (_load_image_tensor(image), BASE_PROMPT_SWAP_CLOTHES)


class LocalPosePromptControl:
    """Append extra requirements / avoid-list to the automatic edit instruction."""

    CATEGORY = "pose"
    FUNCTION = "build"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("最终编辑指令", "负面提示词")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": True}),
                "instructions": ("STRING", {"multiline": True, "default": ""}),
                "avoid": ("STRING", {"multiline": True, "default": ""}),
            },
            "optional": {
                "base_prompt": ("STRING", {"forceInput": True}),
            },
        }

    def build(self, enabled, instructions, avoid, base_prompt=""):
        base = str(base_prompt or "").strip()
        extra = str(instructions or "").strip()
        if enabled and extra:
            final = f"{base} {extra}".strip() if base else extra
        else:
            final = base
        negative = str(avoid or "").strip() or DEFAULT_NEGATIVE
        return (final, negative)


NODE_CLASS_MAPPINGS = {
    "LocalOptionalGarmentReference": LocalOptionalGarmentReference,
    "LocalPosePromptControl": LocalPosePromptControl,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LocalOptionalGarmentReference": "02 可选服装 · 不上传就保持原服饰",
    "LocalPosePromptControl": "提示词干预 · 额外要求 / 避免出现",
}
