"""Qwen 3.6 Plus 视觉工具 — 导演团队共享的外部看图审查器"""
import sys, json, base64, argparse
from pathlib import Path
import requests

QWEN_KEY = "sk-dbe0fd81c40349fa9fa32425f524c5e0"
QWEN_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
MODEL = "qwen3.6-plus"


def ask_qwen(images: list[str], question: str, detail: str = "high") -> str:
    """给Qwen看图+提问，返回文本回答。"""
    content = []
    for img_path in images:
        if img_path and Path(img_path).exists():
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}", "detail": detail}})
    content.append({"type": "text", "text": question})

    resp = requests.post(
        QWEN_URL,
        headers={"Authorization": f"Bearer {QWEN_KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "messages": [{"role": "user", "content": content}], "max_tokens": 800},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


# CLI 入口 — subagent通过Bash调用此脚本
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", nargs="+", required=True, help="图片路径列表")
    parser.add_argument("--question", required=True, help="审查问题")
    parser.add_argument("--output", default="", help="输出文件路径(可选, 默认stdout)")
    args = parser.parse_args()

    answer = ask_qwen(args.images, args.question)

    if args.output:
        Path(args.output).write_text(answer, encoding="utf-8")
        print(f"[Qwen] Report saved to {args.output}")
    else:
        print(answer)
