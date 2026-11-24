# ComfyUI_PoseOutfitLocal

Local stand-ins for two helper nodes referenced by the workflow
`Upload-Image-Pose-Outfit-Edit-3bee517761a8.json` (BSAI第077期):

| Node class | 显示名 | 说明 |
|---|---|---|
| `LocalOptionalGarmentReference` | 02 可选服装 · 不上传就保持原服饰 | 选一张服装参考图；选「不换装-保持原服饰」或不选则输出一张空白占位图 + “保持原服饰”的编辑指令 |
| `LocalPosePromptControl` | 提示词干预 · 额外要求 / 避免出现 | 把上游的自动编辑指令 + 额外要求拼成最终指令，并输出负面提示词 |

## 为什么是“本地实现”而不是 git clone

这两个 `Local*` 节点属于 Comfy Cloud 应用内置节点，GitHub 上没有公开仓库（已检索
VNCCS / Fisher-Pose / PoseGenerator / Ares Workbench / Costume-Gallery / PoseAtlas
等相关仓库的 `NODE_CLASS_MAPPINGS`，均无这两个类）。本包按工作流里序列化的
输入名称、输入顺序与输出名称 1:1 复刻，使该工作流可以正常加载与运行。

真正的第三方节点 `VNCCS_PoseStudio` 来自公开仓库，放在同级目录
`ComfyUI_VNCCS_Utils/`（`git clone https://github.com/AHEKOT/ComfyUI_VNCCS_Utils`）。

## 行为说明

- 服装参考：`不换装-保持原服饰.png`（文件不存在也可选）或文件名含
  `不换装 / 保持原服饰 / no-change` 时，视为“不换装”，输出 512×512 空白图。
- 指令模板取自工作流内 `TextEncodeQwenImage21` 的原始提示词，分“保持原服饰”和
  “换成 <image 3> 服装”两版。
- 提示词干预：`enabled` 关闭时只透传上游指令；`avoid` 为空时使用默认负面词。

## 安装

放到 `ComfyUI/custom_nodes/ComfyUI_PoseOutfitLocal`，重启 ComfyUI 即可（无需额外依赖）。
