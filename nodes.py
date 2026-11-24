"""Local stand-ins for the two cloud-app helper nodes used by
Upload-Image-Pose-Outfit-Edit.

The original workflow references `LocalOptionalGarmentReference` and
`LocalPosePromptControl`, which are internal nodes of the Comfy Cloud app
builder and are not published as a GitHub repository. These classes keep the
exact node names, input names/order and outputs so the graph loads and runs
locally; the prompt wording follows the cloud template captured in the
workflow itself.
"""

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


def _input_image_names():
    """Every image in ComfyUI/input, with the no-change placeholder first."""
    try:
        root = folder_paths.get_input_directory()
    except Exception:
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input")
    names = []
    if os.path.isdir(root):
        for dirpath, _dirnames, filenames in os.walk(root):
            for fn in filenames:
                if fn.lower().endswith(_IMAGE_EXTS):
                    rel = os.path.relpath(os.path.join(dirpath, fn), root)
                    names.append(rel.replace(os.sep, "/"))
    names = sorted(names)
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
    path = name
    if not os.path.isabs(path):
        try:
            path = folder_paths.get_annotated_filepath(name)
        except Exception:
            path = os.path.join(folder_paths.get_input_directory(), name)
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
