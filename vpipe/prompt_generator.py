"""
VPipe Prompt Generator — 从结构化YAML自动生成影视级提示词。

集成知识源:
- short-drama-directing-framework: 短剧结构/爽点/竖屏规则
- jiangwen-perspective: 姜文视觉风格参数
- 04-prompt-engineering调研: 八层提示词模板/导演风格库

原则: 具体>华丽, 清晰>聪明, 每个参数可追溯来源。
"""
import yaml
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional


# ============================================================
# 数据类 — 提示词的结构化表达
# ============================================================

@dataclass
class ShotSpec:
    """单个分镜的完整规格。"""
    scene_id: str
    shot_id: str
    character: str          # 角色名（对应anchors/characters/<name>.yaml）
    location: str           # 场景名（对应anchors/scenes/<name>.yaml）
    action: str             # 人物动作描述
    emotion: str            # 情绪关键词
    camera_distance: str    # 景别: extreme_close/close/medium/wide/extreme_wide
    camera_angle: str       # 角度: eye_level/low_angle/high_angle/dutch
    camera_movement: str    # 运镜: static/dolly/track/handheld/push_in
    duration_sec: float     # 镜头时长
    beat_type: str          # 情绪节拍: hook/conflict/development/cliffhanger


@dataclass
class PromptTemplate:
    """八层影视提示词模板。"""
    # 1. 技术规格
    resolution: str = "4K"
    fps: int = 24
    aspect_ratio: str = "9:16"
    color_space: str = "BT.2020"
    film_grain: str = "none"

    # 2. 镜头指令
    camera: str = ""        # 运镜方式
    focal_length: str = ""  # 焦段
    composition: str = ""   # 构图

    # 3. 主体与场景
    subject: str = ""       # 谁+在哪里+做什么
    micro_details: str = "" # 微动态细节

    # 4. 光影氛围
    lighting: str = ""      # 主光源方向/色温
    atmosphere: str = ""    # 大气效果
    color_palette: str = "" # 色彩调性

    # 5. 声音暗示（Veo 3.1支持原生音频）
    ambient_sound: str = ""
    sound_effects: str = ""

    # 6. 节奏节拍
    beat_sequence: str = "" # Beat1(建立)→Beat2(揭示)→Beat3(收尾)

    # 7. 负面约束
    negative: str = ""

    # 8. 输出参数
    output_resolution: str = "1080x1920"
    duration: float = 8.0
    seed: Optional[int] = None

    def render(self) -> str:
        """渲染为自然语言提示词（英文，适配Veo/gpt-image）。"""
        parts = []
        if self.subject:
            parts.append(self.subject)
        if self.micro_details:
            parts.append(self.micro_details)
        if self.camera:
            parts.append(f"Camera: {self.camera}")
        if self.focal_length:
            parts.append(f"Lens: {self.focal_length}")
        if self.composition:
            parts.append(f"Composition: {self.composition}")
        if self.lighting:
            parts.append(f"Lighting: {self.lighting}")
        if self.atmosphere:
            parts.append(f"Atmosphere: {self.atmosphere}")
        if self.color_palette:
            parts.append(f"Color palette: {self.color_palette}")
        if self.ambient_sound:
            parts.append(f"Ambient sound: {self.ambient_sound}")
        if self.beat_sequence:
            parts.append(f"Beat sequence: {self.beat_sequence}")
        if self.negative:
            parts.append(f"Avoid: {self.negative}")
        prompt = ". ".join(parts)
        if self.aspect_ratio:
            prompt += f" Aspect ratio: {self.aspect_ratio}. Duration: {self.duration}s."
        return prompt

    def to_json(self) -> dict:
        return asdict(self)


# ============================================================
# 风格参考库（来自短剧编导框架+姜文Skill+提示词工程调研）
# ============================================================

DIRECTOR_STYLES = {
    "jiangwen": {
        "color_palette": "warm golden tones, earthy browns, deep reds, amber cast",
        "lighting": "naturalistic golden light, hard light with haze, backlit silhouettes with rim glow",
        "composition": "medium to medium-close shots, eye-level or slight low angle, deep focus for group scenes",
        "camera_movement": "slow dolly, selective handheld, no drone aerials",
        "atmosphere": "dust particles in light, lived-in textures, sweat and worn leather",
        "negative": "no cold color grading, no ultra-clean compositions, no modern tech in frame, no direct eye contact with camera",
    },
    "wong_kar_wai": {
        "color_palette": "neon greens, saturated reds, teal shadows, golden yellows",
        "lighting": "neon source mixing, slow shutter trails, fluorescent green cast, practical lamps",
        "composition": "off-center framing, foreground obstruction, reflections through glass, Dutch angles",
        "camera_movement": "step-printing slow motion, handheld drifting, static intimate portraits",
        "atmosphere": "rain-slicked streets, cigarette smoke, cramped interiors, mirrors and reflections",
        "negative": "no bright even lighting, no wide open landscapes, no fast whip pans",
    },
    "wes_anderson": {
        "color_palette": "pastel pinks, mustard yellows, teal accents, muted earth tones",
        "lighting": "flat even studio lighting, minimal shadows, high-key with subtle warmth",
        "composition": "perfect symmetry, center framing, planimetric staging, 90-degree pans",
        "camera_movement": "smooth whip pans, tracking shots perpendicular to action, slow zooms",
        "atmosphere": "dollhouse-like environments, coordinated color blocking, vintage props neatly arranged",
        "negative": "no handheld camera, no asymmetrical framing, no harsh shadows, no messy environments",
    },
    "zhang_yimou": {
        "color_palette": "hyper-saturated primaries, bold color blocks, jewel tones, gold accents",
        "lighting": "dramatic backlight, silhouette against sunset, high contrast theatrical",
        "composition": "epic wide shots, symmetrical crowd staging, overhead geometric patterns, slow push-in",
        "camera_movement": "slow crane shots, majestic pans, steady dolly, occasional handheld for intimacy",
        "atmosphere": "wind through fabric, billowing banners, dust from marching, ritualized movement",
        "negative": "no muted desaturated look, no shaky documentary style, no casual framing",
    },
    "nolan": {
        "color_palette": "cool desaturated blues, earth tones, muted skin tones, selective warm accents",
        "lighting": "practical source motivated, naturalistic with contrast, lens flares motivated",
        "composition": "IMAX-scale establishing, precise symmetry, low-angle power shots, cross-cutting parallel action",
        "camera_movement": "steady dolly, slow push-in, aerial establishing, minimal handheld",
        "atmosphere": "tactile practical effects, dust and debris, rain on pavement, fog machines",
        "negative": "no unmotivated camera movement, no oversaturated colors, no shaky cam chaos",
    },
    "zack_snyder": {
        "color_palette": "desaturated with selective color pops, high contrast, crushed blacks, silver tones",
        "lighting": "hard side light, dramatic rim light, strong chiaroscuro, slow-motion backlit",
        "composition": "comic-book tableaus, low angle hero shots, tight close-ups, wide action spreads",
        "camera_movement": "speed-ramping: slow-motion→real-time→slow-motion, crash zooms, sweeping crane moves",
        "atmosphere": "rain and mist, flying debris, wind-blown capes, sparks from impact",
        "negative": "no flat lighting, no casual handheld, no naturalistic documentary look",
    },
}

# 竖屏(9:16)特殊规则
VERTICAL_RULES = {
    "composition": "center-framed subject, upper third for text overlay space, lower third for action",
    "shot_distance": "favor medium/close-up/extreme-close-up, avoid extreme wide shots",
    "movement_constraint": "keep motion centered, avoid fast horizontal pans",
    "text_safety": "no critical visual information in top 15% or bottom 10%",
}


# ============================================================
# 提示词生成函数
# ============================================================

def build_character_prompt(
    character_name: str,
    character_yaml: dict,
    style_yaml: dict | None = None,
) -> str:
    """
    从角色定义生成角色定装照提示词。
    character_yaml 结构: {name, age, gender, appearance, clothing, demeanor, notes}
    """
    style = style_yaml or {}
    director = style.get("name", "").lower()
    dir_style = DIRECTOR_STYLES.get(director, {})

    appearance = character_yaml.get("appearance", "")
    clothing = character_yaml.get("clothing", "")
    demeanor = character_yaml.get("demeanor", "")

    parts = [
        f"Character design sheet for {character_name}",
        f"A {character_yaml.get('age', 'adult')} {character_yaml.get('gender', 'person')}",
    ]
    if appearance:
        parts.append(f"Appearance: {appearance}")
    if clothing:
        parts.append(f"Wearing: {clothing}")
    if demeanor:
        parts.append(f"Demeanor: {demeanor}")

    # 注入风格参数
    if dir_style.get("lighting"):
        parts.append(f"Lighting: {dir_style['lighting']}")
    if dir_style.get("color_palette"):
        parts.append(f"Color palette: {dir_style['color_palette']}")
    if dir_style.get("atmosphere"):
        parts.append(f"Atmosphere: {dir_style['atmosphere']}")

    parts.append(
        "Full body shot, standing pose, neutral expression, against a clean background. "
        "Character design sheet format: front view, three-quarter view, side view, back view. "
        "Consistent lighting across all views. Same person in all angles. "
        "High detail on facial features, clothing texture, and body proportions. "
        "Aspect ratio: 16:9 or square for contact sheet."
    )

    if dir_style.get("negative"):
        parts.append(f"Avoid: {dir_style['negative']}")

    return ". ".join(parts)


def build_scene_prompt(
    scene_name: str,
    scene_yaml: dict,
    style_yaml: dict | None = None,
) -> str:
    """从场景定义生成场景锚点图提示词。"""
    style = style_yaml or {}
    director = style.get("name", "").lower()
    dir_style = DIRECTOR_STYLES.get(director, {})

    parts = [
        f"Environment design for {scene_name}",
        scene_yaml.get("description", ""),
        f"Time of day: {scene_yaml.get('time_of_day', 'day')}",
        f"Mood: {scene_yaml.get('mood', 'neutral')}",
    ]

    if dir_style.get("lighting"):
        parts.append(f"Lighting: {dir_style['lighting']}")
    if dir_style.get("color_palette"):
        parts.append(f"Color palette: {dir_style['color_palette']}")
    if dir_style.get("atmosphere"):
        parts.append(f"Atmosphere: {dir_style['atmosphere']}")
    if dir_style.get("composition"):
        parts.append(f"Composition: {dir_style['composition']}")

    parts.append(
        "Wide establishing shot. No characters in frame. "
        "High detail on environment textures, props, and spatial layout. "
        "Aspect ratio: 16:9."
    )

    if dir_style.get("negative"):
        parts.append(f"Avoid: {dir_style['negative']}")

    return ". ".join(parts)


def build_shot_prompt(
    shot: ShotSpec,
    char_yaml: dict,
    scene_yaml: dict,
    anchor_image_url: str,
    style_yaml: dict | None = None,
) -> PromptTemplate:
    """
    从分镜+角色锚点+场景锚点构建完整视频提示词。
    返回 PromptTemplate — 可render为自然语言或to_json传给API。
    """
    style = style_yaml or {}
    director = style.get("name", "").lower()
    dir_style = DIRECTOR_STYLES.get(director, {})
    vrule = VERTICAL_RULES

    # 构建微动态细节（调研原则：物理真实 > 形容词堆砌）
    micro = f"{shot.character} {shot.action}, {shot.emotion}. "
    if scene_yaml.get("props"):
        micro += f"Interaction with {scene_yaml['props']}. "
    micro += "Fabric moves naturally, breath visible in air if cold, subtle facial micro-expressions."

    return PromptTemplate(
        aspect_ratio="9:16",
        resolution="4K",
        fps=24,
        color_space="BT.2020",
        # 镜头指令
        camera=f"{shot.camera_movement}, {shot.camera_distance} shot, {shot.camera_angle} angle",
        focal_length="50mm" if shot.camera_distance in ("medium", "close") else "85mm",
        composition=vrule["composition"],
        # 主体与场景
        subject=f"{scene_yaml.get('description', '')} — {shot.character} in frame",
        micro_details=micro,
        # 光影
        lighting=dir_style.get("lighting", "natural three-point lighting"),
        atmosphere=dir_style.get("atmosphere", ""),
        color_palette=dir_style.get("color_palette", ""),
        # 声音
        ambient_sound=scene_yaml.get("ambient_sound", ""),
        # 节奏
        beat_sequence=f"Establish {shot.character} in {scene_yaml.get('name', 'scene')} → "
                      f"{shot.action} → {shot.emotion} conclusion",
        # 负面约束
        negative=f"{dir_style.get('negative', '')} {vrule['movement_constraint']} "
                 f"no face distortion, no inconsistent clothing, no character identity drift",
        output_resolution="1080x1920",
        duration=shot.duration_sec,
    )


# ============================================================
# 批量生成工具
# ============================================================

def generate_storyboard_prompts(
    storyboard: list[dict],  # 分镜列表，每个dict包含ShotSpec字段
    anchors_dir: Path,
    style_name: str = "jiangwen",
) -> list[dict]:
    """
    遍历分镜列表，为每个分镜生成提示词+关联锚点图URL。
    返回: [{"shot_id": ..., "prompt": ..., "anchor_url": ..., "prompt_json": ...}, ...]
    """
    # 加载锚点索引
    index_path = anchors_dir / "index.yaml"
    if index_path.exists():
        anchor_index = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    else:
        anchor_index = {}

    # 加载风格
    style_path = Path("styles") / f"style_{style_name}.yaml"
    if style_path.exists():
        style_yaml = yaml.safe_load(style_path.read_text(encoding="utf-8"))
    else:
        style_yaml = {"name": style_name}

    results = []
    for shot_data in storyboard:
        shot = ShotSpec(**shot_data)

        # 加载角色YAML
        char_path = anchors_dir / "characters" / f"{shot.character}.yaml"
        char_yaml = yaml.safe_load(char_path.read_text(encoding="utf-8")) if char_path.exists() else {}

        # 加载场景YAML
        scene_path = anchors_dir / "scenes" / f"{shot.location}.yaml"
        scene_yaml = yaml.safe_load(scene_path.read_text(encoding="utf-8")) if scene_path.exists() else {}

        # 获取锚点图URL
        char_anchor = anchor_index.get("characters", {}).get(shot.character, {}).get("anchor_url", "")
        scene_anchor = anchor_index.get("scenes", {}).get(shot.location, {}).get("anchor_url", "")
        anchor_url = char_anchor or scene_anchor  # 优先角色锚点

        # 构建提示词
        prompt_template = build_shot_prompt(shot, char_yaml, scene_yaml, anchor_url, style_yaml)

        results.append({
            "shot_id": shot.shot_id,
            "scene_id": shot.scene_id,
            "prompt": prompt_template.render(),
            "prompt_json": prompt_template.to_json(),
            "character_anchor_url": char_anchor,
            "scene_anchor_url": scene_anchor,
            "primary_anchor_url": anchor_url,
        })

    return results
