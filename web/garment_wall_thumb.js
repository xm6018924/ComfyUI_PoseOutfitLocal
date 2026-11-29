// BSAI Local Workflow Shims — #520「服装参考（可选）」缩略图与海报墙联动
//
// 后端 LocalOptionalGarmentReference 在「参考图」接线执行后，会把收到的服装图落到
// input 目录（bsai_wall_garment_<哈希>.png），并在 ui 里返回 bsai_garment_file。
// 这里把该文件名写回节点自己的 image 下拉控件，让节点面板缩略图直接显示墙面选中的服装，
// 而不必靠下游 PreviewImage 才知道用了哪套。
//
// 动作序列与官方 image_upload 上传完成后的处理保持一致：
//   widget.value = 文件名 → widget.callback(值)（清旧预览 + 重新拉图）→ node.onWidgetChanged
import { app } from "../../../scripts/app.js";

const NODE_CLASS = "LocalOptionalGarmentReference";
const WIDGET_NAME = "image";

/** 把落地文件加进下拉候选，避免值不在 options 里被前端当成无效项。 */
function addOption(widget, value) {
  try {
    const vals = widget.options?.values;
    if (Array.isArray(vals)) {
      if (!vals.includes(value)) vals.push(value);
    } else if (vals && typeof vals === "object") {
      if (!(value in vals)) vals[value] = value;
    }
  } catch (e) {
    console.warn("[BSAI-Shims] 追加下拉候选失败:", e);
  }
}

function syncThumbnail(node, fileName) {
  const widget = node.widgets?.find((w) => w.name === WIDGET_NAME);
  if (!widget) return false;
  if (widget.value === fileName) return false;

  const prev = widget.value;
  addOption(widget, fileName);
  widget.value = fileName;

  // image_upload 控件的 callback 内部会: imgs=undefined -> setNodeOutputs -> 重新拉图
  try {
    widget.callback?.(fileName);
  } catch (e) {
    console.warn("[BSAI-Shims] 缩略图刷新失败:", e);
  }
  try {
    node.onWidgetChanged?.(widget.name, fileName, prev, widget);
  } catch (e) {
    /* 老版本前端没有 onWidgetChanged，忽略 */
  }
  try {
    app.activeWorkflow?.changeTracker?.captureCanvasState?.();
  } catch (e) {
    /* 非必需 */
  }
  app.graph?.setDirtyCanvas?.(true, true);
  return true;
}

app.registerExtension({
  name: "BSAI.LocalWorkflowShims.GarmentThumbSync",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData?.name !== NODE_CLASS) return;

    const onExecuted = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      const ret = onExecuted ? onExecuted.apply(this, arguments) : undefined;
      try {
        const payload =
          message?.bsai_garment_file ?? message?.output?.bsai_garment_file ?? null;
        const fileName = Array.isArray(payload) ? payload[0] : payload;
        if (typeof fileName === "string" && fileName) {
          syncThumbnail(this, fileName);
        }
      } catch (e) {
        console.warn("[BSAI-Shims] 处理 bsai_garment_file 失败:", e);
      }
      return ret;
    };
  },
});
