# Figure Brief Template

先写 brief，再写最终 prompt。这样比直接堆一大段 prompt 更稳。

## 1. Figure Goal

- Figure type:
- Audience:
- Core message:
- What must be understood in 3 seconds:

## 2. Content Scope

- Must include:
- Nice to have:
- Must not include:

## 3. Composition

- Target aspect ratio:
- Target size:
- Layout pattern:
- Number of sections/checkpoints/modules:
- Reading direction:

## 4. Visual Language

- Style:
- Background:
- Palette:
- Stroke weight:
- Typography:
- Icon style:

## 5. Semantic Constraints

- Required labels:
- Forbidden labels:
- Required causal relations:
- Required comparisons:
- Elements that must be visually secondary:
- Hero visual event:

## 6. Editability Preference

- Output priority:
  - image-first
  - svg-first
  - drawio-first
  - ppt-shapes-first

## 7. Acceptance Criteria

- If successful, the image should:
- Common failure modes to avoid:

## 8. Final Prompt Strategy

把 brief 转成最终 prompt 时，遵守：

- 比例只写一遍，并与 API 参数一致
- 不要同时写 “16:9” 和 “4:1” 这类冲突约束
- 先写信息结构，再写风格
- 最后再写禁忌项
