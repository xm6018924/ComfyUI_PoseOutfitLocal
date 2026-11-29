"""Local replacements for the two cloud-app helper nodes of
Upload-Image-Pose-Outfit-Edit (no public GitHub repo exists for them)."""

from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

# web/garment_wall_thumb.js：外接参考图落地后，把节点面板缩略图换成新落地图
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
