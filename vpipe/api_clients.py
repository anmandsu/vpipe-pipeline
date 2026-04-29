"""
VPipe API Clients — GPT-image-2 (图片生成) + Veo 3.1 (视频生成)
每个函数独立可用，标准输入→标准输出，不依赖全局状态。
"""
import os
import json
import time
from pathlib import Path
import requests


# ============================================================
# GPT-image-2: 图片生成 (文生图 + 图生图)
# ============================================================

def _gpt_images_api(prompt: str, size: str = "1792x1024", retries: int = 3) -> dict:
    """
    模式A: 纯文本生图 — /v1/images/generations 端点。
    """
    base_url = os.environ.get("GPT_IMAGE_BASE_URL", "https://api.whatai.cc")
    api_key = os.environ.get("GPT_IMAGE_API_KEY", "")

    last_err = None
    for attempt in range(retries):
        try:
            resp = requests.post(
                f"{base_url}/v1/images/generations",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "gpt-image-2", "prompt": prompt, "n": 1, "size": size, "response_format": "url"},
                timeout=300,
            )
            if resp.status_code == 500:
                wait = (attempt + 1) * 10
                print(f"  500 error, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.HTTPError as e:
            last_err = e
            if attempt < retries - 1:
                wait = (attempt + 1) * 10
                print(f"  HTTP error, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
    raise last_err


def _gpt_chat_with_images(messages_content: list[dict], retries: int = 3) -> str:
    """
    模式B: 垫图生图 — /v1/chat/completions 端点, 返回markdown图片链接。
    messages_content: [{"type":"text","text":"..."}, {"type":"image_url","image_url":{"url":"..."}}]
    返回: response content string (含 ![](url) markdown图片链接)
    """
    base_url = os.environ.get("GPT_IMAGE_BASE_URL", "https://api.whatai.cc")
    api_key = os.environ.get("GPT_IMAGE_API_KEY", "")

    last_err = None
    for attempt in range(retries):
        try:
            resp = requests.post(
                f"{base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": "gpt-image-2",
                    "messages": [{"role": "user", "content": messages_content}],
                    "max_tokens": 4096,
                },
                timeout=300,
            )
            if resp.status_code in (500, 502, 503):
                wait = (attempt + 1) * 10
                print(f"  {resp.status_code} error, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except requests.exceptions.HTTPError as e:
            last_err = e
            status_code = e.response.status_code if e.response is not None else 0
            if status_code in (500, 502, 503) and attempt < retries - 1:
                wait = (attempt + 1) * 10
                print(f"  HTTP {status_code}, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
                continue
            if attempt < retries - 1:
                wait = (attempt + 1) * 10
                print(f"  HTTP error, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
            else:
                raise
        except Exception as e:
            last_err = e
            if attempt < retries - 1:
                wait = (attempt + 1) * 10
                print(f"  Error: {e}, retry in {wait}s ({attempt+1}/{retries})...")
                time.sleep(wait)
    raise last_err


def _save_images(data: dict, output_dir: str, prefix: str) -> list[str]:
    """从API响应(data字段含url或b64_json)下载/解码并保存为PNG。"""
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    paths = []
    for item in data.get("data", []):
        idx = len(list(out.glob(f"{prefix}*.png"))) + 1
        p = out / f"{prefix}{idx:02d}.png"
        if "url" in item:
            img_resp = requests.get(item["url"], timeout=60)
            p.write_bytes(img_resp.content)
            paths.append(str(p))
        elif "b64_json" in item:
            import base64
            b64_str = item["b64_json"]
            b64_str += "=" * (4 - len(b64_str) % 4) if len(b64_str) % 4 else ""
            p.write_bytes(base64.b64decode(b64_str))
            paths.append(str(p))
    return paths


def _save_url_images(content: str, output_dir: str, prefix: str) -> list[str]:
    """从markdown内容中提取图片URL并下载保存。"""
    import re
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    paths = []
    urls = re.findall(r"!\[.*?\]\((https?://[^\)]+)\)", content)
    for url in urls:
        idx = len(list(out.glob(f"{prefix}*.png"))) + 1
        p = out / f"{prefix}{idx:02d}.png"
        for dl_retry in range(3):
            try:
                img_resp = requests.get(url, timeout=60)
                p.write_bytes(img_resp.content)
                paths.append(str(p))
                break
            except requests.exceptions.ConnectionError:
                if dl_retry < 2:
                    time.sleep(5)
                    print(f'  Download retry {dl_retry+1}...')
                else:
                    print(f'  Download FAILED after 3 retries')
    if not urls:
        safe_content = content[:300].encode("ascii", errors="replace").decode("ascii")
        print(f"[WARN] 响应中未找到图片URL: {safe_content}")
    return paths


def text_to_image(
    prompt: str,
    size: str = "1792x1024",
    output_dir: str = "frames/shots",
    prefix: str = "gen_",
) -> list[str]:
    """
    文生图 — 模式A, 保存到本地。
    返回: [filepath1, ...]
    """
    data = _gpt_images_api(prompt, size)
    return _save_images(data, output_dir, prefix)


def image_to_image(
    prompt: str,
    reference_image_url: str,
    size: str = "1792x1024",
    output_dir: str = "frames/shots",
    prefix: str = "img2img_",
) -> list[str]:
    """
    图生图 — 模式B (chat/completions + image_url), 保存到本地。
    reference_image_url: 垫图URL
    返回: [filepath1, ...]
    """
    msg = [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": reference_image_url}},
    ]
    content = _gpt_chat_with_images(msg)
    return _save_url_images(content, output_dir, prefix)


def generate_shot_frame(
    prompt: str,
    anchor_paths: list[str] | None = None,
    output_dir: str = "frames/shots",
    prefix: str = "frame_",
) -> list[str]:
    """
    图生图—上传所有参考锚点图(角色+场景+怪物+群像)+描述, 生成首帧或尾帧。
    anchor_paths: 所有需要的本地锚点图路径列表
    """
    import base64

    msg = [{"type": "text", "text": f"{prompt}\nAspect ratio: 9:16 vertical. Maintain character identity, scene consistency, and visual continuity with the reference images."}]

    # 所有参考图逐张base64编码加入消息
    anchor_paths = anchor_paths or []
    for ap in anchor_paths:
        if ap and Path(ap).exists():
            with open(ap, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            msg.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})

    print(f"  Refs: {len(anchor_paths)} images ({[Path(p).name for p in anchor_paths]})")
    content = _gpt_chat_with_images(msg)
    return _save_url_images(content, output_dir, prefix)


def generate_character_sheet(
    character_name: str,
    character_yaml: dict,
    style_yaml: dict,
    output_dir: str = "frames/characters",
    n_variants: int = 4,
) -> list[str]:
    """
    生成角色定装照, 逐张调用, 保存到本地, 返回文件路径列表。
    """
    from vpipe.prompt_generator import build_character_prompt
    prompt = build_character_prompt(character_name, character_yaml, style_yaml)
    all_paths = []
    for i in range(n_variants):
        print(f"  生成候选 {i+1}/{n_variants}...")
        paths = text_to_image(prompt=prompt, size="1792x1024", output_dir=output_dir, prefix=f"{character_name}_v{i+1}_")
        all_paths.extend(paths)
        if paths:
            print(f"    [OK] {paths[0]}")
    return all_paths


# ============================================================
# Veo 3.1: 视频生成 (首尾帧图生视频)
# ============================================================

def _veo_request(endpoint: str, method: str = "POST", payload: dict | None = None) -> dict:
    """底层HTTP请求 — Veo 3.1 API。"""
    api_key = os.environ.get("VEO_API_KEY", "")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if method == "POST" and payload:
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=300)
    else:
        resp = requests.get(endpoint, headers=headers, timeout=120)
    resp.raise_for_status()
    return resp.json()


def frames_to_video(
    prompt: str,
    first_frame_url: str,
    last_frame_url: str | None = None,
    aspect_ratio: str = "9:16",
    enhance_prompt: bool = True,
) -> dict:
    """
    首尾帧图生视频 (Veo 3.1 components)。
    first_frame_url: 起始锚点图URL
    last_frame_url: 结束帧图URL（可选，None则只用首帧）
    返回: {"video_id": "...", "status": "processing"}
    """
    images = [first_frame_url]
    if last_frame_url:
        images.append(last_frame_url)

    payload = {
        "prompt": prompt,
        "model": os.environ.get("VEO_MODEL", "veo3.1-components"),
        "enhance_prompt": enhance_prompt,
        "images": images,
        "aspect_ratio": aspect_ratio,
    }

    result = _veo_request("/v2/videos/generations", "POST", payload)
    return result


def query_video_status(video_id: str) -> dict:
    """查询视频生成状态。"""
    return _veo_request(f"/v2/videos/generations/{video_id}", "GET")


def wait_for_video(video_id: str, poll_interval: int = 10, max_wait: int = 600) -> dict:
    """
    轮询等待视频生成完成。
    返回: {"status": "completed"|"failed", "video_url": "..."|None}
    """
    elapsed = 0
    while elapsed < max_wait:
        result = query_video_status(video_id)
        status = result.get("status", "processing")
        if status == "completed":
            return {"status": "completed", "video_url": result.get("video_url"), "raw": result}
        if status == "failed":
            return {"status": "failed", "video_url": None, "error": result.get("error"), "raw": result}
        time.sleep(poll_interval)
        elapsed += poll_interval
    return {"status": "timeout", "video_url": None}


def generate_shot_video(
    shot_index: int,
    prompt: str,
    first_frame_url: str,
    last_frame_url: str | None = None,
    aspect_ratio: str = "9:16",
    wait: bool = False,
) -> dict:
    """
    为单个分镜生成视频片段。
    prompt: 提示词（由prompt_generator生成）
    first_frame_url: 首帧锚点图（来自角色/场景锚点）
    返回: {"video_id": "...", "status": "..."}
    """
    result = frames_to_video(
        prompt=prompt,
        first_frame_url=first_frame_url,
        last_frame_url=last_frame_url,
        aspect_ratio=aspect_ratio,
    )
    video_id = result.get("id") or result.get("video_id", "")
    if wait and video_id:
        return wait_for_video(video_id)
    return {"video_id": video_id, "status": "processing", "raw": result}
