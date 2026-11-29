"""Local stand-ins for the two cloud-app helper nodes used by
Upload-Image-Pose-Outfit-Edit.

The original workflow references `LocalOptionalGarmentReference` and
`LocalPosePromptControl`, which are internal nodes of the Comfy Cloud app
builder and are not published as a GitHub repository. These classes keep the
exact node names, input names/order and outputs so the graph loads and runs
locally; the prompt wording follows the cloud template captured in the
workflow itself.
"""

import hashlib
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


# ── 外接参考图（海报墙直传）落到 input：让节点自己的缩略图跟着墙面变 ──
GARMENT_STEM = "bsai_wall_garment"     # 落地文件名前缀
GARMENT_KEEP = 20                     # 只保留最近 N 张，避免 input 目录越堆越多
GARMENT_SWAP_INSTRUCTION = (
    "将 <image3> 中的服装替换为该服装参考图中的服装，保持衣服的款式、颜色、材质与版型一致；"
    "<image1> 中人物的面部身份、发型、发色、肤色、体型与姿势保持不变。"
)


def _valid_image(value):
    """非空 4D IMAGE 张量才算有效外部参考图。"""
    return (
        value is not None
        and torch.is_tensor(value)
        and value.ndim == 4
        and value.numel() > 0
        and value.shape[-1] >= 3
    )


def _content_hash(image):
    """IMAGE 张量内容哈希（量化到 8bit 后按字节算 sha1 前 8 位）。"""
    arr = (image.detach().float().cpu().numpy() * 255.0).round().clip(0, 255).astype(np.uint8)
    return hashlib.sha1(arr.tobytes()).hexdigest()[:8]


def _prune_materialized(keep=GARMENT_KEEP):
    """只保留最近 keep 张落地图。"""
    try:
        root = folder_paths.get_input_directory()
        files = []
        for fn in os.listdir(root):
            if fn.startswith(GARMENT_STEM + "_") and fn.lower().endswith(".png"):
                p = os.path.join(root, fn)
                if os.path.isfile(p):
                    files.append((os.path.getmtime(p), p))
        files.sort(reverse=True)
        for _mtime, p in files[keep:]:
            try:
                os.remove(p)
            except OSError:
                pass
    except Exception:
        pass


def _materialize_input(image, prefix=GARMENT_STEM):
    """把收到的 IMAGE 张量（取第一张）写成 input 目录 PNG，返回文件名。

    文件名带内容哈希：同一套衣服只落一份；换装后文件名变化，前端缩略图 URL
    跟着变，不会被浏览器缓存住旧图。
    """
    first = image[0] if image.ndim == 4 else image
    arr = (first.detach().float().cpu().numpy() * 255.0).round().clip(0, 255).astype(np.uint8)
    if arr.ndim == 3 and arr.shape[-1] == 4:
        arr = arr[..., :3]
    name = "%s_%s.png" % (prefix, _content_hash(image))
    path = os.path.join(folder_paths.get_input_directory(), name)
    if not os.path.isfile(path):
        Image.fromarray(arr, mode="RGB").save(path, format="PNG", compress_level=4)
        _prune_materialized()
    return name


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
            },
            "optional": {
                # 服装海报墙等上游可直接把 IMAGE 接进来，接了就不用再选下拉
                "参考图": ("IMAGE", {"forceInput": True}),
            },
        }

    def run(self, image="", 参考图=None):
        wired = _valid_image(参考图)
        garment_file = None
        if wired:
            # 外接（服装海报墙直传）优先：直接用收到的图，并落到 input 供节点面板预览
            loaded = 参考图
            instruction = GARMENT_SWAP_INSTRUCTION
            try:
                garment_file = _materialize_input(参考图)
            except Exception as e:
                print("[ComfyUI_PoseOutfitLocal] 服装参考落地 input 失败: %s" % e)
        elif _is_no_change(image):
            return (_blank_image(), BASE_PROMPT_KEEP_CLOTHES)
        else:
            loaded = _load_image_tensor(image)
            instruction = BASE_PROMPT_SWAP_CLOTHES

        result = (loaded, instruction)
        if garment_file:
            # ui.images 让节点预览指向落地图；bsai_garment_file 供前端 JS 写回下拉值
            return {
                "ui": {
                    "images": [{"filename": garment_file, "subfolder": "", "type": "input"}],
                    "bsai_garment_file": [garment_file],
                },
                "result": result,
            }
        return result

    @classmethod
    def IS_CHANGED(cls, image="", 参考图=None):
        # 外接图按内容哈希强制重跑；未接线时按文件 mtime 判断。
        if _valid_image(参考图):
            return "img:" + _content_hash(参考图)
        path = None
        try:
            path = folder_paths.get_annotated_filepath(image) if image else None
        except Exception:
            path = None
        if path and os.path.isfile(path):
            return "%s:%s" % (os.path.basename(path), os.path.getmtime(path))
        return "none"

    @classmethod
    def VALIDATE_INPUTS(cls, image="", 参考图=None):
        return True

    @classmethod
    def VALIDATE_INPUTS(cls, image="", 参数图=None):
        return True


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
