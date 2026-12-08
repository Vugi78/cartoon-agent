"""Делит полную серию на 3 части ~5 мин (по сценам) → episodes/sosed_full_p1..p3/script.json; озвучка общая."""
import json, os
B = os.path.dirname(__file__); S = json.load(open(f'{B}/script.json'))
CUT = [('title', 'street_father'), ('kitchen_talk', 'yard_fix'), ('yard_father', 'end')]
ids = [s['id'] for s in S['shots']]
for n, (a, b) in enumerate(CUT, 1):
    shots = S['shots'][ids.index(a):ids.index(b) + 1]
    if n > 1: shots = [dict(id='title', type='title', sky='sunny', dur=6, lines=[])] + shots
    if n < 3: shots = shots + [dict(id='next', type='quote', sky='sunset', dur=5, head='', text=['Продолжение следует…'], lines=[])]
    J = dict(S, subtitle=f'Часть {n} из 3', voice_dir='episodes/sosed_full/tts', shots=shots)
    os.makedirs(f'episodes/sosed_full_p{n}', exist_ok=True)
    json.dump(J, open(f'episodes/sosed_full_p{n}/script.json', 'w'), ensure_ascii=False, indent=1)
    print(n, len(shots), 'кадров')
