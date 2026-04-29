# 补充/修正镜头 — 跑给Subagent的脚本
import sys, yaml
from pathlib import Path
sys.path.insert(0, '.')
from vpipe.api_clients import generate_shot_frame
from vpipe.qwen_vision import ask_qwen

idx = yaml.safe_load(open('anchors/index.yaml', encoding='utf-8'))
CA2 = {k: v['anchor_file'] for k, v in idx['characters'].items()}
SA2 = {k: v['anchor_file'] for k, v in idx['scenes'].items()}
OUT = Path('frames/shots_v3'); OUT.mkdir(parents=True, exist_ok=True)

# ===== 新镜 S00c: 市井小贩环境镜头 =====
# ===== 修正 S08a: 屋顶必须有Tehuti+Seshet两人 =====
# ===== 修正 S09b/S09c: 重新设计跑酷动作 =====
# ===== 修正 S12: 首帧蝎子已冻结非咬人 =====

FIXES = {
    'E1_S00c': {
        'first': 'Ancient Egyptian peasant bazaar, sun-bleached stalls, vendors in sweat-stained linens hawking copper trinkets and salted fish, maze-like alleyways, clay awnings casting shadows, half-finished Pyramid visible on horizon, warm golden desert light, dust motes in sunbeams, smell of cumin and incense and raw leather, lively crowd',
        'last': 'Same bazaar wide shot, a subtle sense of unease beginning—one vendor looks up at the sky, a bird takes flight suddenly, the golden light takes on an eerie quality hinting at what is about to happen',
        'anchors': ['pyramid_plateau'],  # use pyramid_plateau as scene ref
        'script': 'PEASANT BAZAAR: A labyrinth of sun-bleached stalls smelling of cumin, incense, and raw leather. VENDORS in flowy, sweat-stained linens hawk copper trinkets and salted fish. Warm golden light, lively atmosphere.',
    },
    'E1_S08a_fix': {
        'first': 'Khensu on rooftop edge, back view, tattered loincloth, wiry build. Behind him BOTH Tehuti (one-eyed old man, withered hand on Khensu shoulder) AND Seshet (veiled woman in flowing dark caftan, standing slightly behind). Distant battlefield smoke on horizon.',
        'last': 'Tehuti grips Khensu shoulder firmly, his one eye fixed on Khensu. Seshet steps forward from the shadows, her veiled face catching the golden light as she prepares to speak the words that will awaken Khensu.',
        'anchors': ['khensu', 'rooftop'],
        'script': 'KHENSU on rooftop. TEHUTI (60s, one-eyed) and SESHET (50s, veiled, dark caftan) stand behind him. Tehuti: "Khensu. It is time. You must destroy it." Seshet: "After all this time, have you forgotten? You have the power of the first light."',
    },
    'E1_S09b_fix': {
        'first': 'Khensu leaps from fruit cart, pushing off with both feet, body in mid-air, arms extended forward for balance, tattered loincloth flowing naturally with movement, the limestone wall ahead is his target, bazaar stalls on either side',
        'last': 'Khensu makes contact with limestone wall, one foot planted against the rough stone surface, both hands gripping weathered brick edges, preparing to push off into the next move, muscles tensed, dust particles kicked up by impact',
        'anchors': ['khensu', 'bazaar'],
        'script': 'Khensu pushes off fruit cart, leaps toward limestone wall. He catches the wall, feet finding purchase on rough stone. Athletic, fluid motion. No unnatural twisting—just raw parkour.',
    },
    'E1_S09c_fix': {
        'first': 'Khensu sliding along wooden balcony rail, body low and controlled, one hand gripping the rail, splinters flying from friction, bazaar chaos visible below, his eyes fixed ahead toward the pyramid',
        'last': 'Khensu drops from rail landing in a controlled crouch on the ground, one hand touching the sand for balance, head already lifting to look toward the pyramid in the distance, determination in his posture, dust settling around him',
        'anchors': ['khensu', 'bazaar'],
        'script': 'Khensu slides down wooden balcony rail, drops to ground in crouch. He rises, eyes locked on the pyramid. Without hesitation, he sprints toward the battlefield.',
    },
    'E1_S12_fix': {
        'first': 'Mini scorpions ALREADY FROZEN mid-air, turning into black glass, inches from Ahmose throat. Ahmose exhales a ragged breath of relief, his sword lowered, face showing shock and awe. The scorpions are shattering—not attacking.',
        'last': 'Khensu releases the whip, it drops to the sand. Behind him the SUN EXPLODES into a blinding golden vortex consuming the entire frame. Ahmose in distant background, staring in disbelief, whispering "Who... what are you?"',
        'anchors': ['khensu', 'pyramid_plateau'],
        'script': 'Mini scorpions FROZEN mid-air turn to black glass and SHATTER against Ahmose armor. Ahmose exhales relief. Khensu drops whip. Behind him SUN FLARES into blinding golden vortex. Ahmose: "Who... what are you?"',
    },
}

targets = sys.argv[1:] if len(sys.argv) > 1 else list(FIXES.keys())

for sid in targets:
    cfg = FIXES.get(sid)
    if not cfg: continue
    print(f'\n=== {sid} ===')
    anchors = [CA2[a] for a in cfg['anchors'] if a in CA2] + [SA2[a] for a in cfg['anchors'] if a in SA2]
    script = cfg['script']

    for r in range(3):
        rn = r + 1
        fp = cfg['first'] if r == 0 else f"{cfg['first']} [FIX previous issues: maintain natural human proportions, correct anatomy, consistent lighting]"
        lp = cfg['last'] if r == 0 else f"{cfg['last']} [FIX previous issues]"

        print(f'  R{rn} gen...')
        f_paths = generate_shot_frame(f'{sid} FIRST r{rn}: {fp}', anchors, str(OUT), f'{sid}_first_r{rn}_')
        l_paths = generate_shot_frame(f'{sid} LAST r{rn}: {lp}', anchors + (f_paths[:1] if f_paths else []), str(OUT), f'{sid}_last_r{rn}_')
        f_img, l_img = (f_paths[0] if f_paths else ''), (l_paths[0] if l_paths else '')
        imgs = [f_img, l_img] + anchors

        scores = {}
        for role, q in [
            ('director', f'Director review {sid} r{rn}. Script: [{script}]. Check frame accuracy. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
            ('photo', f'Cinematographer review {sid} r{rn}. Check movement, lighting, 9:16 composition, anatomy. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
            ('art', f'Art director review {sid} r{rn}. Check costumes, scene, color, era. Output JSON: {{"score":1-10,"issues":[],"improvements":""}}'),
        ]:
            try:
                ans = ask_qwen(imgs, q)
                (OUT / f'{sid}_{role}_r{rn}.md').write_text(ans, encoding='utf-8')
                d = __import__('json').loads(ans.replace('```json','').replace('```','').strip())
                scores[role] = d.get('score', 0)
            except: scores[role] = 0

        avg = sum(scores.values()) / max(len(scores), 1)
        print(f'  R{rn} scores: {scores} | avg={avg:.1f}')
        if avg >= 7.5:
            print(f'  PASSED!')
            break

print('\nALL DONE')
