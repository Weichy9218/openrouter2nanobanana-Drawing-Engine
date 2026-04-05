# Critic Checklist

选候选图和做 refine 时，用这份清单。

## Structure

- 读图顺序是否自然？
- 主视觉层级是否明确？
- 关键因果关系是否看得出来？
- 是否有多余模块或重复元素？

## Faithfulness

- 是否忠实表达了原始技术含义？
- 是否遗漏了关键模块？
- 是否加入了 prompt 里没有要求的概念？

## Visual Quality

- 是否有不必要的拥挤？
- 间距是否均匀？
- 图标风格是否统一？
- 线条粗细是否一致？
- 文本是否可读？

## Paper Suitability

- 是否像论文图，而不是产品 UI？
- 是否适合作为 introduction / method figure？
- 是否有花哨但无信息价值的装饰？

## Common Fix Instructions

可以把下面句式直接作为 edit 指令使用：

- Reduce visual clutter and remove decorative elements that do not carry information.
- Improve whitespace balance and make the composition easier to scan left to right.
- Keep the same semantic structure, but make lines thinner and more consistent.
- Preserve the layout, but reduce text density and simplify icon details.
- Keep the overall figure, but strengthen the visual hierarchy around the main causal event.
