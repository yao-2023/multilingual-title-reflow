# Pitfall Log

按需查阅：只在处理标题重排、PhotoCraft 导出、清晰度或 Figma 落版时用关键词搜索，不要每次整份加载。例如 `rg -n "副标题|2x|外发光" references/pitfalls.md`。

## 维护规则

- 每条 2–4 行：症状 → 根因 → 处理/防回归；写清关键词，便于搜索。
- 新坑先查重；同一根因合并到已有条目，不重复追加。
- 已由脚本或校验自动拦截的坑标 `[已校验]`，只保留触发条件和入口；细节以脚本为准。
- 日志控制在约 80 行 / 4 KB 内；超出时合并同主题条目，或把稳定规则提升到对应 reference / 校验脚本后从日志移除。
- 每次修改或修复后：发现新坑或新边界就追加/更新一条；没有新坑不写。

## 条目

### 1. 主标题样式层被拍平 [已校验]

- 症状：主标题比 PSD 变平、变亮，金色纹理、渐变和明暗丢失。
- 根因：只导出标题组最底层，漏掉 clipped 纹理 Pixel、Multiply/Overlay、clipped Shape、`组 2` 子层和语言组 clipped Adjustment（`色阶 1`）。
- 处理：用 `plan_title_style.py` 生成完整 `title_style` plan，`validate_title_plan.py` 校验；独立装饰用 `--exclude` 另出，底层不挖洞。

### 2. 矢量装饰发糊 [已校验]

- 症状：主标题清晰，但 Heartopia Logo、KR 图标边缘发虚。
- 根因：PSD Shape/Smart Object 只按 1920×1080 导出 1x raw 再缩放；文件尺寸是 `@2x`，但矢量没有在 2x 重新栅格化。
- 处理：装饰 pass 设 `render_scale: 2`（`render_plan.py` 追加 `image.imageSize`）；用 `check_render_fidelity.py` 与 1x raw 对比后再落版。

### 3. PhotoCraft 2x 多路径矢量蒙版多出内描边 [已校验]

- 症状：副标题底在 2x 后所有语言多出一圈金色内描边。
- 根因：PhotoCraft `image.imageSize` 对 `矩形 1230 拷贝 2` 双路径矢量蒙版处理错误；1x 渲染与 PSD 预览一致。
- 处理：`check_render_fidelity.py` 发现结构性新增线条即拒绝该 pass 的 2x；副标题底保留 1x raw，manifest 记 `render_2x_rejected: true` + `render_2x_note`，不得把错误 2x 图落版。

### 4. 外发光不能代码硬抠 [已校验]

- 症状：主标题行距无法调整，或字形边缘被误删。
- 根因：外发光烘焙进位图，或按 alpha 硬抠伤到字形。
- 处理：PhotoCraft `layer.setEffectsVisible` 关闭 Outer Glow；合并图层无法关闭时停下问用户，不自行处理。

### 5. 副标题底/文字未分层，或拆装饰时挖洞

- 症状：副标题底和文字粘在一起，或装饰拆走后底层出现透明缺口。
- 根因：未按装饰定义拆分，或从主/副标题擦除装饰覆盖区域。
- 处理：装饰=移除后不影响主副标题语义的图片/文字；独立导出并按自身 bbox 紧裁切；底层保持完整；副标题底与文字分两层。
