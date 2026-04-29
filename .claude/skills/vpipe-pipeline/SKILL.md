---
name: vpipe-pipeline
description: >
  VPipe AI视频管线——从剧本到分镜首尾帧的完整自动化流程。
  包含多Agent剧本分析、角色/场景锚点生成、分镜首尾帧迭代生成+导演团队(Qwen)三轮审查。
  当用户提到「AI视频管线」「AI短剧制作」「分镜生成」「AI剧本分析」「角色定装照」「场景锚点图」「首尾帧迭代」时使用。
  适用于：AI视频制作、短剧生产管线、AI影视工作流自动化。
---

# VPipe AI视频管线

> 决策人来做，其他交给AI。我只做机器做不了的决策。

## 前置配置（复用必读）

### 1. API Key配置

在 `.claude/settings.local.json` 的 `env` 字段配置：

```json
{
  "env": {
    "GPT_IMAGE_API_KEY": "sk-your-gpt-image-key",
    "GPT_IMAGE_BASE_URL": "https://api.whatai.cc",
    "VEO_API_KEY": "sk-your-veo-key",
    "VEO_MODEL": "veo3.1-components",
    "QWEN_API_KEY": "sk-your-qwen-key"
  },
  "permissions": {
    "allow": [
      "Bash(python *)",
      "Bash(mkdir *)",
      "Bash(ls *)",
      "Write",
      "WebSearch",
      "WebFetch"
    ]
  }
}
```

### 2. Qwen配置

```python
# vpipe/qwen_vision.py
QWEN_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"  # 中国站
# QWEN_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"  # 国际站
QWEN_MODEL = "qwen3.6-plus"
```

**⚠️ 中国站和国际站key不通用，确认你的key来源。**

### 3. gpt-image-2 API格式

- 文生图：`POST {BASE_URL}/v1/images/generations` → `response_format: "url"`
- 图生图（垫图）：`POST {BASE_URL}/v1/chat/completions` → base64垫图在messages中
- 模型名：`gpt-image-2`

### 4. 依赖安装

```bash
pip install requests pyyaml
```

---

## 管线全景

```
剧本.txt
    │
    ▼
┌──────────────────────────────────────────────────────┐
│ Phase 0: 多Agent剧本分析（4个Subagent并行）            │
│   角色挖掘 + 场景拆解 + 反话挑刺 + 导演综合              │
│   → preproduction/*.md                                │
└──────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────────────┐
│ Phase 1: 角色/场景定义（Claude对话式填YAML）            │
│   → anchors/characters/*.yaml + anchors/scenes/*.yaml │
│   → styles/style_*.yaml                               │
└──────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────────────┐
│ Phase 2: 锚点图生成（并行Subagent × N）                │
│   gpt-image-2 文生图 → 你审 → 锚定                      │
│   → frames/characters/*.png + frames/scenes/*.png     │
│   → anchors/index.yaml（记录所有锚点路径）              │
└──────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────────────┐
│ Phase 3: 分镜首尾帧迭代生成+审查（并行Subagent × N）    │
│   每镜: 生成v1 → Qwen导演/摄影/美术审查 → 改提示词       │
│        → 生成v2 → 再审查 → 生成v3 → 达标(≥7.5分)即停    │
│   → frames/shots_v3/*.png + 审查报告                   │
│   → frames/shots_final/（精选最佳版本）                 │
└──────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────────────────┐
│ Phase 4: Veo 3.1视频生成（待实现）                     │
│   首帧+尾帧 → Veo 3.1 frames-to-video                 │
└──────────────────────────────────────────────────────┘
```

---

## 核心Subagent架构

### Phase 0：剧本分析（4个Agent并行）

```
主Agent发布任务
    │
    ├── Agent 1: 角色挖掘
    │   └── 穷尽所有角色（含无名角色），提取外貌/服装/功能
    │   → preproduction/characters_analysis.md
    │
    ├── Agent 2: 场景拆解
    │   └── 逐场提取描述/道具/光线/空间布局
    │   → preproduction/scenes_analysis.md
    │
    ├── Agent 3: 反话挑刺 ★ 必须有
    │   └── 专门找漏洞：角色太像？场景模糊？VFX不可行？
    │   → preproduction/critique_report.md
    │
    └── Agent 4: 导演综合
        └── 读前三份报告+短剧知识库 → 最终清单+分镜修正
        → preproduction/director_synthesis.md
```

### Phase 2：锚点图生成（每角色/场景独立Agent）

```
主Agent发布锚点任务
    │
    ├── Agent: Khensu角色 → generate_character_sheet() → gpt-image-2
    ├── Agent: Ahmose角色 → 同上
    ├── Agent: Isfet Spawn → 同上
    ├── Agent: Bazaar场景  → build_scene_prompt() → gpt-image-2
    ├── ... (并行N个Agent)
    │
用户审 → 锚定 → anchors/index.yaml
```

### Phase 3：分镜迭代（每镜独立Agent + Qwen审查）

```
每个Shot独立Subagent:
    │
    ├── Round 1:
    │   ├── generate_shot_frame(first) → gpt-image-2（垫角色+场景锚点）
    │   ├── generate_shot_frame(last)  → gpt-image-2（垫首帧+锚点）
    │   ├── Qwen导演审查 → 剧本符合度打分
    │   ├── Qwen摄影审查 → 灯光/构图/运动打分
    │   ├── Qwen美术审查 → 服装/场景/色调打分
    │   └── 均分≥7.5? → 停止。否则→Round 2
    │
    ├── Round 2:
    │   ├── 改进提示词（融入R1反馈）
    │   ├── 重新生成首尾帧
    │   └── Qwen三视角审查 → ≥7.5? 停止
    │
    └── Round 3: 同上，最后一轮
    │
    → frames/shots_final/{shot}_first_r*_*.png
    → frames/shots_final/{shot}_last_r*_*.png
```

### 导演团队三个角色（共用Qwen视觉工具）

| 角色 | 审查维度 | 审查问题模板 |
|------|---------|------------|
| **导演** | 剧本符合度 | 画面是否准确传达剧本？缺了什么多了什么？ |
| **摄影** | 镜头/灯光/连续性 | 8秒内运动合理？灯光一致？9:16构图正确？有无技术缺陷？ |
| **美术** | 服装/场景/色调 | 服装与锚点一致？场景匹配？色调统一？道具时代正确？ |

---

## Python模块速查

| 模块 | 核心函数 | 用途 |
|------|---------|------|
| `vpipe/api_clients.py` | `text_to_image()`, `generate_shot_frame()`, `generate_character_sheet()` | gpt-image-2 API封装 |
| `vpipe/prompt_generator.py` | `build_character_prompt()`, `build_scene_prompt()`, `build_shot_prompt()` | 结构化提示词生成，6导演风格库 |
| `vpipe/qwen_vision.py` | `ask_qwen(images, question)` → CLI: `--images --question --output` | Qwen 3.6 Plus视觉审查 |
| `vpipe/quality_supervisor.py` | `director_review()`, `iterative_shot_generation()` | 导演审查+迭代循环 |
| `vpipe/iterative_shot.py` | `python iterative_shot.py E1_S01 E1_S02` | Subagent自运行脚本，3轮生成+审查 |
| `vpipe/fix_shots.py` | `python fix_shots.py E1_S08a_fix E1_S12_fix` | 修正特定镜头的自运行脚本 |

---

## 分镜YAML格式（storyboard）

```yaml
episode: 1
title: "标题"
style: "egyptian_fantasy_epic"

shots:
  - shot_id: "E1_S01"
    scene_id: "场景名"
    character: "角色名（-表示无具体角色）"
    location: "bazaar"  # 对应anchors/scenes/下的场景
    action: "动作描述——这段镜头发生什么"
    first_frame: "首帧画面描述——镜头开始时的画面"
    last_frame: "尾帧画面描述——镜头结束时的画面"
    camera: "运镜方式"
    duration_sec: 4
    beat_type: "hook|conflict|development|cliffhanger"
```

---

## 锚点索引格式（anchors/index.yaml）

```yaml
characters:
  khensu:
    anchor_file: "frames/characters/khensu_v2_01.png"
    approved_at: "2026-04-29"
    notes: "精瘦结实、破烂亚麻腰布、古铜肤色"

scenes:
  bazaar:
    anchor_file: "frames/scenes/bazaar_v3_01.png"
    approved_at: "2026-04-29"
    notes: "沙漠市集，黏土遮阳棚，金字塔远景"
```

---

## 快速启动（新项目）

### Step 1: 准备剧本

```
script/source_text.md  ← 你的短剧剧本
```

### Step 2: 配置API Key

编辑 `.claude/settings.local.json`，填入你的API key（见上文"前置配置"）

### Step 3: 剧本分析

在Claude Code中：
```
分析这个剧本：script/source_text.md
启动4个Subagent并行分析——角色、场景、反话挑刺、导演综合
```

### Step 4: 角色/场景定义

Claude对话式填写YAML，你审+改：
```
根据剧本分析结果，帮我创建角色和场景的YAML文件
```

### Step 5: 出锚点图

```
用generate_character_sheet生成{角色名}的角色定装照，4张候选
用build_scene_prompt生成{场景名}的场景锚点图，3张候选
```
你审→通过后更新`anchors/index.yaml`

### Step 6: 写分镜脚本

创建`preproduction/storyboard_ep1_v3.yaml`，按上述格式填写

### Step 7: 迭代生成首尾帧

```
PYTHONIOENCODING=utf-8 python vpipe/iterative_shot.py E1_S01 E1_S02 E1_S03 ...
```
每镜最多3轮迭代，达标(≥7.5)即停。输出到`frames/shots_v3/`。

### Step 8: 提取最佳版本

```python
# 每镜取最高轮次 → frames/shots_final/
```

### Step 9: 你审，不满的重跑

```bash
PYTHONIOENCODING=utf-8 python vpipe/fix_shots.py E1_SXX_fix
```

---

## 常见问题

**Q: Qwen审查全部0分？**
A: 检查QWEN_URL——中国站用`dashscope.aliyuncs.com`，国际站用`dashscope-intl.aliyuncs.com`，key不通用。

**Q: gpt-image-2返回500/503？**
A: 已内置3次重试。如果持续失败检查API key额度。

**Q: 生成的角色脸和锚点图不一致？**
A: 每次生成时必须把锚点图作为垫图传入（image-to-image模式）。文生图无法保证一致性。

**Q: Subagent没有权限跑Python？**
A: 在`.claude/settings.local.json`的`permissions.allow`中添加`"Bash(python *)"`。

**Q: 迭代后期质量反而下降？**
A: "改进提示词"积累太多cruft。删除旧帧，从原始提示词重跑。

---

## 依赖的知识库Skill

| Skill | 用途 |
|-------|------|
| `short-drama-directing-framework` | 短剧结构/爽点/竖屏规则 |
| `claude-code-agent-dev-framework` | Agent编排方法论 |
| `qwen-vision-reviewer` | Qwen视觉审查工具 |

---

> 本Skill由VPipe项目实战沉淀生成
> 复用者替换API key和base URL即可使用
