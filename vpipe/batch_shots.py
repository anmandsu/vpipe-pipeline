"""批量生成分镜首尾帧 — 每镜上传完整锚点包(角色+场景+怪物+群像)"""
import sys, yaml
from pathlib import Path
sys.path.insert(0, '.')
from vpipe.api_clients import generate_shot_frame

# 锚点→本地路径
idx = yaml.safe_load(open('anchors/index.yaml', encoding='utf-8'))
CA = {k: v['anchor_file'] for k, v in idx['characters'].items()}
SA = {k: v['anchor_file'] for k, v in idx['scenes'].items()}

storyboard = yaml.safe_load(open('preproduction/storyboard_ep1_v2.yaml', encoding='utf-8'))

# 每个shot需要的锚点映射 (手动补全——从分镜描述推断)
SHOT_ANCHORS = {
    'E1_S01':   [],                           # 纯场景: iPhone碎裂+漩涡
    'E1_S02a':  [CA['isfet_spawn']],           # 巨蝎螯伸出漩涡
    'E1_S02b':  [CA['isfet_spawn']],           # 巨蝎完全现身
    'E1_S03':   [CA['ahmose']],               # Ahmose在指挥帐
    'E1_S04':   [CA['sun_guard']],             # 太阳卫队万箭齐发
    'E1_S05':   [CA['isfet_spawn']],           # 巨蝎伤口→小蝎子
    'E1_S06':   [CA['ahmose'], CA['isfet_spawn']],  # Ahmose面对巨蝎
    'E1_S07':   [CA['ahmose'], CA['advisor']],      # Ahmose+顾问
    'E1_S08a':  [CA['khensu']],               # Khensu在屋顶
    'E1_S08b':  [CA['khensu']],               # Khensu脸部反应
    'E1_S09a':  [CA['khensu']],               # Khensu跳下屋顶
    'E1_S09b':  [CA['khensu']],               # Khensu蹬墙翻身
    'E1_S09c':  [CA['khensu']],               # Khensu滑栏杆落地
    'E1_S10':   [CA['khensu']],               # Khensu抓光鞭觉醒
    'E1_S10b':  [CA['khensu']],  # Khensu被砸进金字塔墙, 用pyramid_wall场景
    'E1_S11':   [CA['khensu'], CA['isfet_spawn']],  # Khensu光鞭撕巨蝎
    'E1_S12':   [CA['khensu']],               # 迷你蝎冻结+金色漩涡
}

# Shot→场景覆写 (location字段不够精确时)
SCENE_OVERRIDE = {
    'E1_S10b': SA.get('pyramid_wall', ''),  # 金字塔外墙 非pyramid_plateau
}

def get_scene_anchor(loc: str) -> str:
    """场景→锚点路径"""
    n = loc.lower()
    if 'bazaar' in n: return SA['bazaar']
    if 'rooftop' in n: return SA['rooftop']
    if 'pavilion' in n or 'command' in n: return SA['command_pavilion']
    if 'wall' in n or 'crater' in n: return SA.get('pyramid_wall', '')
    if 'plateau' in n or 'pyramid' in n: return SA['pyramid_plateau']
    return ''

target_shots = sys.argv[1:] if len(sys.argv) > 1 else [s['shot_id'] for s in storyboard['shots']]

for shot in storyboard['shots']:
    sid = shot['shot_id']
    if sid not in target_shots:
        continue

    loc = shot.get('location', '')
    scene_anchor = SCENE_OVERRIDE.get(sid, '') or get_scene_anchor(loc)
    extra_anchors = SHOT_ANCHORS.get(sid, [])
    all_anchors = [a for a in extra_anchors + [scene_anchor] if a]  # 场景在最后

    print(f'\n=== {sid} ({loc}) ===')
    print(f'  Anchors: {[Path(a).name for a in all_anchors]}')

    # 首帧
    first_prompt = shot.get('first_frame', '')
    if first_prompt:
        print(f'  First frame...')
        paths = generate_shot_frame(
            prompt=f"Shot {sid} FIRST FRAME: {first_prompt}. 9:16 vertical short drama frame.",
            anchor_paths=all_anchors,
            output_dir='frames/shots',
            prefix=f'{sid}_first_',
        )
        for p in paths: print(f'    [OK] {p}')

    # 尾帧
    last_prompt = shot.get('last_frame', '')
    if last_prompt:
        print(f'  Last frame...')
        paths = generate_shot_frame(
            prompt=f"Shot {sid} LAST FRAME: {last_prompt}. Maintain visual continuity from the first frame of this shot.",
            anchor_paths=all_anchors,
            output_dir='frames/shots',
            prefix=f'{sid}_last_',
        )
        for p in paths: print(f'    [OK] {p}')

print('\nALL DONE')
