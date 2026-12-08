"""Каталог всего нарисованного: герои × листы × позы, фоны, предметы. Агент СНАЧАЛА ищет позу здесь
и заказывает Leonardo только то, чего нет. python3 agent/art/catalog.py → agent/assets/clay/catalog.json + catalog.md"""
import os, sys, json, glob, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cut_sheet import panels

SHEETS = {   # что заказывалось на каждом листе (порядок панелей)
 'W': 'ходьба вправо по кадрам (1–8), стоит боком (9), бег (10)',
 'T': 'речь: анфас рот закрыт/открыт, 3/4 вправо, 3/4 влево, объясняет рукой, слушает, кивает, мотает головой',
 'X': 'несёт корзину, даёт тарелку, принимает, ест лепёшку, пьёт, сидит на подушке, сидит на табурете, спит, стучит в дверь, дуа',
 'E': 'эмоции крупно: радость, смех, грусть, плач, злость, удивление, страх, думает, стыдно, зевает',
 'D': 'у двери: подходит, стучит, открывает, входит, устал у стены, присаживается, сидит на ступеньке, сидит на земле, встаёт, ждёт',
 'P': 'механика: поднять корзину, нести, поставить, толкать тележку, тянуть верёвку, мешок на спине, передать тарелку, взять, открыть ставню, подметать',
 'B': 'крупно для анимации: глаза открыты/полузакрыты/закрыты, рот а/о/э, 3/4, взгляд в сторону/вверх',
 'S': 'намаз (в обуви): такбир, кыям, руку, стояние, суджуд, джальса, ташаххуд, салям, салям, дуа',
 'R': 'руку глубокий, джальса, сидит слушает/объясняет/кивает, стоит, идёт, садится, встаёт',
 'SB': 'намаз босиком (как S)', 'RB': 'как R босиком', 'Q': 'босиком: руку ×5, суджуд ×5', 'K': 'руку ×10', 'K2': 'руку по образцу ×10', 'Q2': 'суджуд по образцу ×10',
 'P2': 'полный намаз босиком по образцу (10 поз как в salah_guide.jpg)',
}
if __name__ == '__main__':
    lib = 'agent/assets/clay/libg'; props = json.load(open('agent/assets/clay/props.json')) if os.path.exists('agent/assets/clay/props.json') else {}
    cat = {'heroes': {}, 'backgrounds': [], 'items': []}
    for f in sorted(glob.glob(f'{lib}/*.jpg')):
        hero, sheet = os.path.basename(f)[:-4].split('_', 1)
        n = len(panels(np.asarray(Image.open(f).convert('RGB'))))
        cat['heroes'].setdefault(hero, {})[sheet] = {'panels': n, 'what': SHEETS.get(sheet, '?'),
            'with_architecture': [k.rsplit('_', 1)[1] for k, v in props.items() if k.startswith(f'{hero}_{sheet}_')]}
    for f in sorted(glob.glob('agent/assets/clay/bg/bg_*.jpg')):
        n = os.path.basename(f)[3:-4]
        (cat['items'] if n.startswith(('nature', 'props')) else cat['backgrounds']).append(n)
    json.dump(cat, open('agent/assets/clay/catalog.json', 'w'), ensure_ascii=False, indent=1)
    md = ['# Каталог пластилиновых ассетов (обновляется agent/art/catalog.py)', '']
    for h, sh in cat['heroes'].items():
        md.append(f'## {h}: {sum(v["panels"] for v in sh.values())} поз'); md += [f'- {k} ({v["panels"]}): {v["what"]}' for k, v in sh.items()]; md.append('')
    md.append(f'## Фоны ({len(cat["backgrounds"])}): ' + ', '.join(cat['backgrounds'])); md.append(f'## Предметы: ' + ', '.join(cat['items']))
    open('agent/assets/clay/catalog.md', 'w').write('\n'.join(md)); print('\n'.join(md[:3]), '…', sum(sum(v['panels'] for v in s.values()) for s in cat['heroes'].values()), 'поз')
