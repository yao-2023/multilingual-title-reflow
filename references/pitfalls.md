# Pitfall Log

按需查阅：关键词搜索，别整份加载。例:`rg -n "副标题|2x|外发光" references/pitfalls.md`。

## 维护规则

- 每条 2–4 行：症状 → 根因 → 处理，写关键词；新坑先查重、同根因合并。
- 自动拦截标 `[已校验]`；控制 80 行 / 4 KB 内，超出合并或移 reference/脚本。

## 条目

### 1. 主标题样式层被拍平 [已校验]
- 症状：主标题变平变亮、纹理渐变丢失。
- 根因：只导最底层，漏 clipped 纹理、Multiply/Overlay、clipped Shape、子层、色阶 Adjustment。
- 处理：`plan_title_style.py` 全层 plan + `validate_title_plan.py`；独立装饰 `--exclude`。

### 2. 矢量装饰发糊 [已校验]
- 症状：主标题清晰、Logo/图标发虚。
- 根因：Shape/Smart Object 只按 1x 导出再放大。
- 处理：`render_scale: 2`（`image.imageSize`）+ `check_render_fidelity.py`。

### 3. 2x 蒙版多出内描边 [已校验]
- 症状：副标题底 2x 多一圈金色内描边。
- 根因：`image.imageSize` 对 `矩形 1230 拷贝 2` 双路径矢量蒙版出错。
- 处理：`check_render_fidelity.py` 报新增线条即拒绝该 pass 2x；回退 1x 记 `render_2x_rejected` + note。

### 4. 外发光不能代码硬抠 [已校验]
- 症状：行距调不了或字形边缘被误删。
- 根因：发光烘焙进位图或按 alpha 硬抠；有的 PSD Outer Glow 已关，紫/蓝光实为 Drop Shadow（0/2）。
- 处理：`layer.setEffectsVisible` 按索引关大尺寸彩色 Drop Shadow / Outer Glow（`plan_title_style.py --disable-effect-index`），留小阴影与 Bevel；合并图层问用户。

### 5. 笔画变形/标点当装饰拆出；挖洞、副标题底字分层 [已校验]
- 症状：帽子/蝙蝠/星点/三角/笔画与逗号撇号拆出后字形语义不完整；或拆装饰挖洞、副标题底字粘连。
- 根因：只看“PSD 里独立图层”，没做笔画连通检查（alpha 相交或 1–2px 邻近）与移除测试；或从正文擦除装饰区。
- 处理：与笔画相连或参与字形/标点的留主标题（副标题）；只拆不相连且移除后语义字形完整的独立元素；底层完整紧裁切；副标题底字分两层；`validate_layers.py` 拦重叠/接触。

### 6. 副标题 Noto Sans 换行/标点异常
- 症状：末尾装饰点被挤到第二行；拉丁语全角 `！` 变方框。
- 根因：Noto 字宽与原字体不同；全角标点缺字。
- 处理：超安全宽按语义断两行；拉丁语用 ASCII `!`；文本可编辑。

### 7. 拆行语种装饰按整块 bbox 映射缩水压字
- 症状：CN/TC/KR 拆两行后帽子/蝙蝠等缩水一半并压字。
- 根因：拆行后每行缩放、堆叠偏移不同于整幅原图，装饰仍按整行 bbox 比例映射。
- 处理：按原属行（原图 x 中心 vs 切分边界）的行变换（堆叠偏移 + 行缩放）映射；超安全框等比缩进居中。

### 8. 重排后没跟 PC 原稿比对笔画 [已校验]
- 症状：丢笔画/标点（i 点、逗号、撇号），缩略图看不出。
- 根因：只校验尺寸/manifest/预览，没对齐叠图。
- 处理：`check_pc_parity.py` 逐语言比对（`--pc`/`--pc-lines`/`--cut-x`），`pc-parity-report.json` 全语言 `ok`；缺/多/变形/比例不符回退。

### 9. 笔画变形并回主标题时直接叠到最上层
- 症状：并回后“万”“夜”底部出现与 PC 不符的深色缺口/牙痕。
- 根因：PSD 里有层在文字下（如 cn 椭圆/笔画在“万圣”下），alpha 叠最上层顺序错。
- 处理：PhotoCraft 按 PSD 原图层顺序整组重渲染（只排除独立装饰如蜡烛），别手动叠层。

### 10. 用旧 PC 组件截图当笔画基准的误报
- 症状：旧 PC 组件截图按 bbox 缩放比对，IoU 只有 0.5–0.79。
- 根因：旧组件相对 PSD 有 3–7% 宽高比拉伸，带 glow 且含独立蜡烛；阈值 170 会算进 glow。
- 处理：以 PSD 重渲染 raw/composite 为基准；比截图先按行拆、阈值 ≥200 去 glow、排除蜡烛、容差 2–3px，`miss≈0` 才算缺笔。
