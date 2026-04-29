"""补S10a: Khensu首战巨蝎→失败→被砸进墙"""
import sys, yaml, json
from pathlib import Path
sys.path.insert(0, '.')
from vpipe.api_clients import generate_shot_frame
from vpipe.qwen_vision import ask_qwen

idx = yaml.safe_load(open('anchors/index.yaml', encoding='utf-8'))
CA = {k: v['anchor_file'] for k, v in idx['characters'].items()}
SA = {k: v['anchor_file'] for k, v in idx['scenes'].items()}
OUT = Path('frames/shots_v3'); OUT.mkdir(parents=True, exist_ok=True)

SID = 'E1_S10a'
SCRIPT = "Khensu charges at the Isfet Spawn, his newly awakened WHIP OF LIGHT blazing. He lashes the scorpion across the face—the beast rears back but its tail pulses with purple energy. It ZAPS Khensu mid-air. He is flung backward, slamming into the pyramid wall. Golden veins on his arm flicker and fade. First taste of battle—and he loses."

FIRST = "Khensu running toward the giant scorpion, golden WHIP OF LIGHT blazing in his hand, the beast's obsidian shell and dripping mandibles filling the background, purple energy building in its raised tail, dust swirling, epic battle about to begin"
LAST = "Khensu hit by purple energy blast mid-air, body flung backward, light whip flying from his hand, golden veins on his arm flickering out, the pyramid wall rushing toward him, expression of shock and pain"

anchors = [CA['khensu'], CA['isfet_spawn'], SA['pyramid_plateau']]

for r in range(3):
    rn = r + 1
    print(f'\n=== {SID} ROUND {rn}/3 ===')
    fp = FIRST if r == 0 else f"{FIRST} [FIX issues from previous round]"
    lp = LAST if r == 0 else f"{LAST} [FIX issues from previous round]"

    f_paths = generate_shot_frame(f'{SID} FIRST r{rn}: {fp}', anchors, str(OUT), f'{SID}_first_r{rn}_')
    l_paths = generate_shot_frame(f'{SID} LAST r{rn}: {lp}', anchors + (f_paths[:1] if f_paths else []), str(OUT), f'{SID}_last_r{rn}_')
    f_img, l_img = (f_paths[0] if f_paths else ''), (l_paths[0] if l_paths else '')
    imgs = [f_img, l_img] + anchors

    scores = {}
    for role, q in [
        ('director', f'Director review {SID} r{rn}. Script: [{SCRIPT}]. Check accuracy. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
        ('photo', f'Cinematographer review {SID} r{rn}. 8s movement, lighting, 9:16. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
        ('art', f'Art director review {SID} r{rn}. Costume/scene/color. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
    ]:
        try:
            ans = ask_qwen(imgs, q)
            (OUT / f'{SID}_{role}_r{rn}.md').write_text(ans, encoding='utf-8')
            d = json.loads(ans.replace('```json','').replace('```','').strip())
            scores[role] = d.get('score', 0)
        except: scores[role] = 0

    avg = sum(scores.values()) / max(len(scores), 1)
    print(f'  Scores: {scores} | avg={avg:.1f}')
    if avg >= 7.5:
        print(f'  PASSED!')
        break

# 复制最佳版本到shots_final
best = sorted(Path('frames/shots_v3').glob(f'{SID}_first_*.png'))
if best:
    import shutil
    for f in best:
        rn = f.name.split('_r')[1].split('_')[0]
        if rn == str(len(set(b.name.split('_r')[1].split('_')[0] for b in best))):
            shutil.copy2(str(f), f'frames/shots_final/{f.name}')
            print(f'Copied best to shots_final/')

print('DONE')
