"""
VPipe Director Supervisor — Qwen 3.6 Plus 导演团队品控。
每次生成首尾帧后自动审查：剧本符合度、首尾帧跳跃、场景接戏。
三轮迭代进化，用户只做最终决策。
"""
import os, json, base64
from pathlib import Path
import requests

QWEN_KEY = os.environ.get("QWEN_API_KEY", "sk-dbe0fd81c40349fa9fa32425f524c5e0")
QWEN_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
QWEN_MODEL = "qwen3.6-plus"


def _qwen_vision(messages: list[dict], max_tokens: int = 500) -> str:
    resp = requests.post(
        f"{QWEN_URL}/chat/completions",
        headers={"Authorization": f"Bearer {QWEN_KEY}", "Content-Type": "application/json"},
        json={"model": QWEN_MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": 0.0},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _img_url(path: str) -> dict:
    """本地PNG → base64 data URL"""
    if not path or not Path(path).exists():
        return {"type": "text", "text": "[image not available]"}
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}


def director_review(
    shot_id: str,
    script_section: str,
    first_frame_path: str,
    last_frame_path: str,
    char_anchor_path: str,
    scene_anchor_path: str,
    prev_last_frame_path: str = "",
    next_shot_script: str = "",
    round_num: int = 1,
) -> dict:
    """
    导演团队审查单个分镜的首尾帧。返回结构化反馈。

    审查四维度:
    1. 剧本符合度——生成的画面是否准确反映了剧本描述?
    2. 首尾帧跳跃——8秒内人物调度是否合理?
    3. 接戏连续性——与前后镜头是否连贯?服装/光线/角色是否突变?
    4. 锚点一致性——角色脸和场景是否与锚点图一致?

    返回: {"passed": bool, "score": 1-10, "issues": [...], "improvements": "..."}
    """
    print(f"\n[Director Review] {shot_id} Round {round_num}...")

    prompt = f"""你是短剧导演品控。审查分镜 {shot_id} 的第{round_num}轮首尾帧。

【剧本要求】
{script_section}

【上一镜头尾帧】{"(首镜无上一镜)" if not prev_last_frame_path else "见参考图"}
{("【下一镜头剧本】" + next_shot_script) if next_shot_script else ""}

请逐项检查并输出严格JSON(不要markdown代码块):

1. 剧本符合度(1-10): 画面是否准确传达了剧本描述？缺了什么？多了什么？
2. 首尾帧跳跃(1-10): 8秒短镜头内首帧→尾帧的动作是否合理？人物调度是否过大导致Veo无法生成平滑过渡？
3. 接戏连续性(1-10): 如果有上一镜，光线方向/色调/人物位置是否衔接？服装是否一致？
4. 锚点一致性(1-10): 角色面部是否与锚点图一致？场景环境是否一致？

输出JSON:
{{"script_match": 分数, "script_issues": ["具体问题"], "jump_score": 分数, "jump_issues": ["调度问题"], "continuity_score": 分数, "continuity_issues": ["接戏问题"], "anchor_score": 分数, "anchor_issues": ["一致性问题"], "total_score": 平均分, "passed": true/false, "improvements": "下轮改进的2-3条具体建议(中文)"}}"""

    msgs = [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        _img_url(first_frame_path) if first_frame_path else {"type": "text", "text": "[首帧缺失]"},
        _img_url(last_frame_path) if last_frame_path else {"type": "text", "text": "[尾帧缺失]"},
        _img_url(char_anchor_path) if char_anchor_path else {"type": "text", "text": "[角色锚点缺失]"},
        _img_url(scene_anchor_path) if scene_anchor_path else {"type": "text", "text": "[场景锚点缺失]"},
        _img_url(prev_last_frame_path) if prev_last_frame_path else {"type": "text", "text": ""},
    ]}]

    try:
        content = _qwen_vision(msgs)
        content = content.replace("```json", "").replace("```", "").strip()
        result = json.loads(content)
    except (json.JSONDecodeError, Exception) as e:
        result = {"total_score": 0, "passed": False, "improvements": f"审查失败: {str(e)[:100]}", "raw": content if 'content' in dir() else str(e)}

    total = result.get("total_score", 0)
    passed = result.get("passed", False) or total >= 7
    print(f"  Score: {total}/10 {'[PASS]' if passed else '[FAIL]'}")
    issues = result.get("script_issues", []) + result.get("jump_issues", []) + result.get("continuity_issues", []) + result.get("anchor_issues", [])
    if issues:
        for issue in issues[:3]:
            print(f"  - {issue}")
    return {**result, "total_score": total, "passed": passed}


def build_improved_prompt(original_prompt: str, prev_feedback: dict) -> str:
    """根据导演反馈改进提示词"""
    improvements = prev_feedback.get("improvements", "")
    issues = (
        prev_feedback.get("script_issues", [])
        + prev_feedback.get("jump_issues", [])
        + prev_feedback.get("continuity_issues", [])
        + prev_feedback.get("anchor_issues", [])
    )
    issue_text = "; ".join(issues[:5]) if issues else "无具体问题"
    return f"""{original_prompt}

[DIRECTOR FEEDBACK from previous version - MUST FIX]
Issues to fix: {issue_text}
Improvements to make: {improvements}
Please correct these issues while maintaining all positive aspects of the previous version."""


def iterative_shot_generation(
    shot_id: str,
    script_section: str,
    first_prompt_base: str,
    last_prompt_base: str,
    char_anchor_path: str,
    scene_anchor_path: str,
    prev_last_frame_path: str = "",
    next_shot_script: str = "",
    max_rounds: int = 3,
    output_dir: str = "frames/shots_v3",
) -> dict:
    """
    迭代生成+审查一个分镜的首尾帧。最多max_rounds轮，每轮生成→审查→改进。
    返回: {"shot_id": ..., "rounds": [...], "best_first": ..., "best_last": ..., "final_score": ...}
    """
    from vpipe.api_clients import generate_shot_frame

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    history = []
    best_first = best_last = ""
    best_score = 0

    for r in range(max_rounds):
        round_num = r + 1
        print(f"\n{'='*40}\n  {shot_id} Round {round_num}/{max_rounds}\n{'='*40}")

        # 构建提示词(第1轮用原始,后续轮次用改进版)
        if r == 0:
            first_p = first_prompt_base
            last_p = last_prompt_base
        else:
            prev_fb = history[-1].get("feedback", {})
            first_p = build_improved_prompt(first_prompt_base, prev_fb)
            last_p = build_improved_prompt(last_prompt_base, prev_fb)

        # 生成首帧
        anchor_paths = [p for p in [char_anchor_path, scene_anchor_path] if p]
        print(f"  Generating first frame...")
        first_paths = generate_shot_frame(
            prompt=f"Shot {shot_id} FIRST FRAME (round {round_num}): {first_p}",
            anchor_paths=anchor_paths,
            output_dir=output_dir,
            prefix=f"{shot_id}_first_r{round_num}_",
        )
        first_path = first_paths[0] if first_paths else ""

        # 生成尾帧(带上首帧作为continuity参考)
        last_anchors = anchor_paths + ([first_path] if first_path else [])
        print(f"  Generating last frame...")
        last_paths = generate_shot_frame(
            prompt=f"Shot {shot_id} LAST FRAME (round {round_num}): {last_p}. Maintain visual continuity from the first frame of this shot.",
            anchor_paths=last_anchors,
            output_dir=output_dir,
            prefix=f"{shot_id}_last_r{round_num}_",
        )
        last_path = last_paths[0] if last_paths else ""

        # Qwen导演审查
        feedback = director_review(
            shot_id=shot_id,
            script_section=script_section,
            first_frame_path=first_path,
            last_frame_path=last_path,
            char_anchor_path=char_anchor_path,
            scene_anchor_path=scene_anchor_path,
            prev_last_frame_path=prev_last_frame_path,
            next_shot_script=next_shot_script,
            round_num=round_num,
        )

        score = feedback.get("total_score", 0)
        round_record = {
            "round": round_num,
            "first_frame": first_path,
            "last_frame": last_path,
            "score": score,
            "passed": feedback.get("passed", False),
            "feedback": feedback,
        }
        history.append(round_record)

        # 保留最佳版本
        if score >= best_score:
            best_score = score
            best_first = first_path
            best_last = last_path

        if feedback.get("passed", False) and score >= 8:
            print(f"  >>> Passed at round {round_num}! Score: {score}/10")
            break

    return {
        "shot_id": shot_id,
        "rounds": history,
        "best_first": best_first,
        "best_last": best_last,
        "best_score": best_score,
    }
