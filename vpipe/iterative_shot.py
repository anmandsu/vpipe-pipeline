"""Subagent自运行脚本 — 单个shot的3轮迭代生成+审查"""
import sys, yaml, json
from pathlib import Path
sys.path.insert(0, '.')

from vpipe.api_clients import generate_shot_frame
from vpipe.qwen_vision import ask_qwen

sb = yaml.safe_load(open('preproduction/storyboard_ep1_v3.yaml', encoding='utf-8'))
idx = yaml.safe_load(open('anchors/index.yaml', encoding='utf-8'))
CA = {k: v['anchor_file'] for k, v in idx['characters'].items()}
SA = {k: v['anchor_file'] for k, v in idx['scenes'].items()}
OUT = Path('frames/shots_v3'); OUT.mkdir(parents=True, exist_ok=True)

# 锚点映射
ANCHORS = {
    'E1_S00a':(['khensu'],['pyramid_plateau']),'E1_S00b':(['khensu'],['pyramid_plateau']),
    'E1_S01':([],['bazaar']),'E1_S02a':(['isfet_spawn'],['bazaar']),'E1_S02b':(['isfet_spawn'],['bazaar']),
    'E1_S03':(['ahmose'],['command_pavilion']),'E1_S04':(['sun_guard'],['pyramid_plateau']),
    'E1_S05':(['isfet_spawn'],['pyramid_plateau']),
    'E1_S06':(['ahmose','isfet_spawn'],['pyramid_plateau']),'E1_S07':(['ahmose','advisor'],['pyramid_plateau']),
    'E1_S08a':(['khensu'],['rooftop']),'E1_S08b':(['khensu'],['rooftop']),
    'E1_S09a':(['khensu'],['bazaar']),'E1_S09b':(['khensu'],['bazaar']),'E1_S09c':(['khensu'],['bazaar']),
    'E1_S10':(['khensu'],['pyramid_plateau']),'E1_S10b':(['khensu'],['pyramid_wall']),
    'E1_S11':(['khensu','isfet_spawn'],['pyramid_plateau']),'E1_S12':(['khensu'],['pyramid_plateau']),
}

targets = sys.argv[1:] if len(sys.argv) > 1 else [s['shot_id'] for s in sb['shots']]

for shot in sb['shots']:
    sid = shot['shot_id']
    if sid not in targets: continue
    if sid not in ANCHORS: continue

    chars, scenes = ANCHORS[sid]
    anchors = [CA[c] for c in chars if c in CA] + [SA[s] for s in scenes if s in SA]
    script = f"{shot.get('action','')} First: {shot.get('first_frame','')} Last: {shot.get('last_frame','')}"
    first_p = shot.get('first_frame','')
    last_p = shot.get('last_frame','')

    best_first = best_last = ''; best_score = 0; reports = []

    for r in range(3):
        rn = r + 1
        print(f'\n=== {sid} ROUND {rn}/3 ===')

        # 改进提示词(R1用原始, R2+用反馈)
        if r == 0:
            fp, lp = first_p, last_p
        else:
            fb = reports[-1]
            issues = '; '.join(fb.get('all_issues', [])[:4])
            imps = fb.get('improvements', '')
            fp = f"{first_p} [FIX: {issues}. {imps}]"
            lp = f"{last_p} [FIX: {issues}. {imps}]"

        # 生成
        print(f'  Gen first...')
        f_paths = generate_shot_frame(f'{sid} FIRST r{rn}: {fp}', anchors, str(OUT), f'{sid}_first_r{rn}_')
        print(f'  Gen last...')
        l_paths = generate_shot_frame(f'{sid} LAST r{rn}: {lp}', anchors + (f_paths[:1] if f_paths else []), str(OUT), f'{sid}_last_r{rn}_')
        f_img = f_paths[0] if f_paths else ''; l_img = l_paths[0] if l_paths else ''

        # 三视角审查
        imgs = [f_img, l_img] + anchors
        all_issues = []; scores = {}

        # Director
        q = f'Short drama director review shot {sid} round {rn}. Script: [{script}]. Does the frame match the script? What is missing or wrong? Output ONLY JSON: {{"score": 1-10, "issues": ["..."], "improvements": "specific fix for next version"}}'
        try:
            ans = ask_qwen(imgs, q)
            (OUT / f'{sid}_director_r{rn}.md').write_text(ans, encoding='utf-8')
            d = json.loads(ans.replace('```json','').replace('```','').strip())
            scores['director'] = d.get('score', 0)
            all_issues += d.get('issues', [])
        except Exception as e: scores['director'] = 0; print(f'  Director FAIL: {e}')

        # Photo
        q = f'Cinematographer review shot {sid} round {rn}. Check: movement ok for 8s shot? lighting consistent? 9:16 composition? technical defects? Output ONLY JSON: {{"score": 1-10, "issues": [], "improvements": "fixes"}}'
        try:
            ans = ask_qwen(imgs, q)
            (OUT / f'{sid}_photo_r{rn}.md').write_text(ans, encoding='utf-8')
            d = json.loads(ans.replace('```json','').replace('```','').strip())
            scores['photo'] = d.get('score', 0)
            all_issues += d.get('issues', [])
        except Exception as e: scores['photo'] = 0

        # Art
        q = f'Art director review shot {sid} round {rn}. Check: costume match anchor? scene match? color unified egyptian_fantasy_epic? props era-correct? Output ONLY JSON: {{"score": 1-10, "issues": [], "improvements": "fixes"}}'
        try:
            ans = ask_qwen(imgs, q)
            (OUT / f'{sid}_art_r{rn}.md').write_text(ans, encoding='utf-8')
            d = json.loads(ans.replace('```json','').replace('```','').strip())
            scores['art'] = d.get('score', 0)
            all_issues += d.get('issues', [])
        except Exception as e: scores['art'] = 0

        avg = sum(scores.values()) / max(len(scores), 1)
        reports.append({'round': rn, 'scores': scores, 'avg': avg, 'all_issues': all_issues, 'improvements': ''})
        if f_img: best_first = f_img
        if l_img: best_last = l_img
        if avg > best_score: best_score = avg

        print(f'  Scores: {scores} | Avg: {avg:.1f}/10')
        if avg >= 7.5:
            print(f'  >>> PASSED at round {rn}!')
            break

    print(f'\n{sid} FINAL: best={best_score:.1f}/10 rounds={len(reports)}')

print('\nALL DONE')
