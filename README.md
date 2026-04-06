# OpenRouter2NanoBanana Drawing Engine

一个基于 `uv` 的轻量图片生成与图片编辑 CLI，面向 OpenRouter 兼容接口，适合做论文图、概念图和多轮图像 refine。

当前项目提供三类命令：

- `banana-gemini`: 单次生成
- `banana-gemini-batch`: 批量候选生成
- `banana-gemini-edit`: 基于已有图片做二轮修改

仓库只保留一组示例 prompt，位于 `examples/paper_figures/`。
你本地的 `prompt.txt`、`method.txt`、`outputs/`、`drafts/` 等工作文件默认不会纳入 git。

## 环境

默认从项目根目录的 `.env` 读取配置。

常用变量：

- `OPENROUTER_BASE_URL`
- `OPENROUTER_API_KEY`

也兼容以下 key 名称回退：

- `HAOXIANG_OPENAI_API_KEY`
- `OPENAI_API_KEY`

## 快速开始

```bash
cd /Users/weichy/code/banana-gemini
uv sync
uv run banana-gemini \
  --prompt-file examples/paper_figures/introduction_prompt.example.txt \
  --image-only
```

显式指定模型和图片参数：

```bash
uv run banana-gemini \
  --prompt-file examples/paper_figures/introduction_prompt.example.txt \
  --model google/gemini-3.1-flash-image-preview \
  --aspect-ratio 16:9 \
  --image-size 2K \
  --image-only
```

批量生成候选图：

```bash
uv run banana-gemini-batch \
  --prompt-file examples/paper_figures/introduction_prompt.example.txt \
  --count 4 \
  --model google/gemini-3.1-flash-image-preview \
  --aspect-ratio 16:9 \
  --image-size 2K \
  --image-only
```

生成 method 图时，可以直接换成：

```bash
uv run banana-gemini \
  --prompt-file examples/paper_figures/method_prompt.example.txt \
  --model google/gemini-3.1-flash-image-preview \
  --image-size 2K \
  --image-only
```

对已有图片做 refine：

```bash
uv run banana-gemini-edit \
  --instruction-file your_edit_instruction.txt \
  --input-image /absolute/path/to/input.jpg \
  --model google/gemini-3.1-flash-image-preview \
  --aspect-ratio 16:9 \
  --image-size 2K \
  --image-only
```

生成结果默认保存在 `outputs/`，但该目录不会纳入 git。

## 接口格式

当前项目调用的是 OpenRouter 兼容的：

- `POST <OPENROUTER_BASE_URL>/chat/completions`

请求头：

```http
Authorization: Bearer <OPENROUTER_API_KEY>
Content-Type: application/json
```

文本生图请求体示例：

```json
{
  "model": "google/gemini-3.1-flash-image-preview",
  "messages": [
    {
      "role": "user",
      "content": "Create a clean scientific figure in a 16:9 horizontal composition."
    }
  ],
  "modalities": ["image"],
  "image_config": {
    "aspect_ratio": "16:9",
    "image_size": "2K"
  }
}
```

图像编辑请求体示例：

```json
{
  "model": "google/gemini-3.1-flash-image-preview",
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "Preserve the structure, but reduce clutter and improve whitespace."
        },
        {
          "type": "image_url",
          "image_url": {
            "url": "data:image/png;base64,..."
          }
        }
      ]
    }
  ],
  "modalities": ["image"],
  "image_config": {
    "aspect_ratio": "16:9",
    "image_size": "2K"
  }
}
```

返回图片位于：

- `choices[0].message.images[*].image_url.url`

## 工作流建议

推荐的实际使用顺序：

1. 用 [figure_brief_template.md](docs/figure_brief_template.md) 先写 brief。
2. 用 `banana-gemini-batch` 生成多张候选图。
3. 用 [critic_checklist.md](docs/critic_checklist.md) 做筛选。
4. 用 `banana-gemini-edit` 对最佳候选做定向 refine。

更完整的路线对比见：

- [workflow_optimization.md](docs/workflow_optimization.md)
