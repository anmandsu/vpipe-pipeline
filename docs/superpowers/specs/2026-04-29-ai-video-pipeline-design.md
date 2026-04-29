# AI视频管线 (VPipe) — 设计规格

**日期**: 2026-04-29
**状态**: 已确认

## 目标

构建一个先服务自己的AI视频生成管线工具。核心原则：**决策人来做，其他交给AI。**

## 架构

纯CLI管线（Python脚本链），每个环节独立可测，yaml文件是环节间的接口。

```
Phase 0: 风格研究
    script.txt → WebSearch → style_recommendation.md
    (读剧本，搜匹配的视觉风格，你确认方向)

Phase 1: 风格蒸馏
    女娲Skill → style_<name>.yaml
    (结构化视觉参数：色彩/构图/灯光/美术/禁忌)

Phase 2: 角色/场景定义
    对话式填yaml → characters/<name>.yaml + scenes/<place>.yaml

Phase 3: 锚点图生成
    prompt_generator.py 读yaml → 出图片提示词
    → 调图片API → 你审 → 通过即锁定锚点 → anchors/index.yaml

Phase 4: 视频首尾帧 (二期)
    锚点图 + 分镜 → prompt_generator → 批量视频API → auto_filter → 你审

Phase 5: 审美数据库进化 (二期)
    过 → approved/ 存档。不过 → rejected/ 标注原因 → 模板进化
```

## 关键技术决策

1. **Claude Code是编排器，不是执行器**：Claude做分析/对话/代码审查/规划，Python脚本做API调用和文件操作
2. **记忆=文件系统**：锚点图存在anchors/目录，每次生成时作为reference_image传给API，不靠AI记忆
3. **Phase间开新会话**：上下文隔离，接口是yaml文件
4. **先图片后视频**：先用图片API出锚点图（成本低），确认后视频用image-to-video

## 第一期范围

Phase 0-3：从剧本到角色锚点图确认。
产出物：style_jiangwen.yaml + 至少一个角色的锚点图 + prompt_generator.py

## 技术栈

- 编排：Claude Code + ECC + Superpowers
- 脚本：Python (prompt_generator.py, batch_render.py)
- 图片API：fal.ai / Midjourney API / Kling text-to-image
- 视频API（二期）：Kling 3.0 / PixVerse V6
- 配置格式：YAML
