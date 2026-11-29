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

## 服装参考图从哪来（三个来源合并进同一个下拉）

| 取值形式 | 来源 |
|---|---|
| `xxx.jpg` / `子目录/xxx.png` | `ComfyUI/input`（相对名，老工作流的值照旧可用） |
| `lib:SXY-0099.webp` | AI 服装库：`BSAI_OUTFIT_LIBRARY` 环境变量 > `BSAI-Qwen-Prompt-Enhancer/clothing_library.json` 的 `root` > 默认 `C:\BSAI\AI资料\素材库离线版带网页预览\AI服装` |
| `web:<相对路径>` | `custom_nodes\BSAI-Qwen-Prompt-Enhancer\web` 下**所有子文件夹**（默认含 `*_thumbnails`；设 `BSAI_OUTFIT_INCLUDE_THUMBS=0` 可跳过缩略图） |

来源按 库 → web → input 顺序排列，`不换装-保持原服饰.png` 固定第一项。目录内容变化后
按目录 mtime 自动重新扫描，无需重启。

## 外接参考图（服装海报墙直传，节点缩略图同步）

- 新增可选输入 `参考图`（`IMAGE`）：服装海报墙、`#550 AI Clothing Reference Wall` 等上游
  可直接接线，接了就用收到的图，不再依赖下拉里选的文件。
- 接线时后端把收到的图落到 `ComfyUI/input/bsai_wall_garment_<内容哈希8位>.png`：同一套衣服
  只落一份，换衣服文件名就变（顺带避开浏览器缓存）；只保留最近 20 张，自动清理更旧的。
- `run()` 在接线时返回 `{"ui": {"images": [...], "bsai_garment_file": [...]}, "result": (...)}`，
  配合 `web/garment_wall_thumb.js`（由 `__init__.py` 的 `WEB_DIRECTORY` 注册）把节点**面板里的
  缩略图本身**换成新落地图——不需要下游挂 PreviewImage 才看得到效果。
- `IS_CHANGED`：接线时按整图内容哈希，未接线时按所选文件 mtime，换装后必定重跑。
- 未接线时行为与之前完全一致（库 / web / input 三来源下拉 + 不换装分支照旧）。

## 安装

放到 `ComfyUI/custom_nodes/ComfyUI_PoseOutfitLocal`，重启 ComfyUI 即可（无需额外依赖）。
新增/改动 `web/*.js` 只影响前端，浏览器刷新一次即可生效，不必重启。
