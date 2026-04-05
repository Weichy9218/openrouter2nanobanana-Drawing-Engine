# Workflow Optimization Notes

这份说明不替换现有 `banana-gemini` CLI，而是在它之上补一层更稳的工作流。

## 现在这个版本的定位

当前实现本质上是：

1. 一次长 prompt
2. 一次模型调用
3. 产出一张或多张光栅图

优点：

- 非常轻
- 调试简单
- 适合快速试风格和构图

短板：

- prompt 很长时，约束容易互相打架
- 一次成图成功率波动大
- 没有显式的候选筛选
- 没有显式的自我批改
- 产物默认是 PNG/JPG，不可结构化编辑

## 从其他项目里最值得借的东西

### 1. PaperBanana：借工作流，不必照搬系统

最值得学的是：

- 候选并行生成
- planner / stylist / critic 分层
- 先出候选，再 refine

不一定要搬的部分：

- 完整多 agent 编排
- 检索数据集
- 重型 UI

对当前项目的最小借鉴：

- 先把 prompt 分成 brief 和 final prompt
- 每次先生成 3 到 6 个候选
- 选中一个后再进入 edit/refine

### 2. AutoFigure：借“中间表示”

最值得学的是：

- Review-Refine loop
- SVG / mxGraph XML 双输出
- code2prompt enhancement

它提醒我们一个核心事实：

- “好看的图”和“可编辑的图”本质上是两条路线

### 3. next-ai-draw-io：借可编辑结构，而不是借美术感

它的核心价值不是“更美”，而是：

- 输出 draw.io XML
- 支持后续人工修改
- 保留节点、连线、文本这些语义结构

这条路线更适合：

- 方法图
- 系统架构图
- 流程图

不太适合：

- 封面式 teaser
- 很强调质感和视觉氛围的 editorial figure

### 4. Nano Banana Editor / Enhancor：借交互式修图

最值得学的是：

- 先生成，再局部改
- 历史版本
- mask / reference image / edit instruction

这条路线非常适合当前项目的下一步，因为它不要求你放弃现有的 image-first 方案。

## 这些路线的本质区别

### A. Image-first

代表：

- 当前 `banana-gemini`
- Nano Banana 风格工作流
- PaperBanana 的 visualizer / refinement

特点：

- 输出好看
- 风格统一容易
- 适合 teaser、introduction figure、概念图
- 但结构不可编辑，修改通常靠再生成

### B. Structured-diagram-first

代表：

- AutoFigure 的 SVG / mxGraph XML
- next-ai-draw-io

特点：

- 节点、箭头、文字是结构化对象
- 后续更容易在 draw.io / SVG 编辑器 / PPT 中修改
- 但美术表现通常没有 image-first 那么自然

### C. 混合式

这是最适合论文图工具的路线：

1. 先用结构化图生成一个“可编辑骨架”
2. 再根据骨架做美化图或局部增强

如果后续要做“可编辑 PPT 图”，建议优先走这条。

## 对当前工具最推荐的优化顺序

### 第一层：不改核心生成器

只加工作流约束：

1. 使用 `figure_brief_template.md` 写 brief
2. 用 brief 产出最终 prompt
3. 用 `banana-gemini-batch` 生成 3 到 6 个候选
4. 用 `critic_checklist.md` 做人工或模型批改
5. 选中一张做二轮 edit

### 第二层：加 edit/refine

这一步最值得优先实现，因为收益最大：

- 输入一张候选图
- 给一段局部/整体修改指令
- 再生成一版

这比重新写一整段超级 prompt 更稳定。

### 第三层：加结构化输出

如果目标变成“可编辑 PPT 图”，再做：

- `svg`
- `draw.io xml`
- 或者受控的 `pptx`

## 关于“可编辑 PPT 图”

这里其实有三种不同层级：

### 1. PNG 插到 PPT

- 最简单
- 视觉效果最好
- 但不可编辑

### 2. SVG 插到 PPT

- 部分可编辑
- 视觉不错
- 但很多元素会被拆成路径，语义不够强

### 3. 真正的 PPT 原生形状

- 文本框、箭头、矩形、连接线都能在 PowerPoint 里单独修改
- 对流程图、系统图最友好
- 但要牺牲一些自由度，必须走模板化/结构化生成

结论：

- 如果你的图偏“论文 editorial introduction figure”，优先 image-first
- 如果你的图偏“方法图 / 框图 / 流程图”，优先结构化输出
- 如果要两者兼得，做双输出最合理
