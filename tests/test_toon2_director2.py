"""Второй сценарий: за руки, разворот анфас, тянуть ящик, положить, бег, пожилой с тростью, жесты, вуду, еда сидя."""
import sys
sys.path.insert(0, 'agent')
from toon2.director import Director

SCRIPT = {
    "scene": {"sky": "sunset", "houses": ["house_b_02", "mosque_01"], "trees": ["tree_a_03"], "seed": 8},
    "cast": {"ahmad": {"x": 0.62, "face": -1, "lane": 0}, "yusuf": {"x": 0.10, "lane": 0}, "maryam": {"x": 0.04, "lane": 1},
             "mahmud": {"x": 0.95, "face": -1, "lane": 1}},
    "props": {"box": {"kind": "box", "x": 0.88, "size": 0.25, "for": "ahmad", "lane": 0}, "cup": {"kind": "cup", "x": 0.36, "size": 0.08, "for": "yusuf", "lane": 0}},
    "beats": [
        {"who": "yusuf", "do": "hold_hands_to", "with_actor": "maryam", "x": 0.30},
        {"who": "ahmad", "do": "pull", "obj": "box", "to": 0.74, "with": 0},
        {"who": "mahmud", "do": "elderly_to", "x": 0.80, "with": 0},
        {"who": "yusuf", "do": "turn", "view": "front", "dur": 0.6},
        {"who": "yusuf", "do": "wave", "dur": 2.0},
        {"who": "yusuf", "do": "turn", "view": "side", "face": 1, "dur": 0.6},
        {"who": "yusuf", "do": "take", "obj": "cup"},
        {"who": "yusuf", "do": "drink", "dur": 2.0},
        {"who": "yusuf", "do": "put", "obj": "cup", "x": 0.42},
        {"who": "maryam", "do": "run_to", "x": 0.18},
        {"who": "maryam", "do": "wudu_hands", "dur": 2.4},
        {"who": "maryam", "do": "eat_sitting", "dur": 3.0},
        {"who": "mahmud", "do": "salam_hand", "dur": 2.0},
    ]
}

if __name__ == '__main__':
    d = Director(SCRIPT); errs = d.run_qa()
    print('длительность', round(d.duration, 1), 'с; ошибок:', len(errs))
    for e in errs[:14]: print('  ', e)
    if '--stills' in sys.argv:
        from PIL import Image
        ts = [i * d.duration / 12 for i in range(1, 12)]; d2 = Director(SCRIPT); ims = []
        for i in range(int(d2.duration * 30)):
            t = i / 30; fr = d2.frame(t, draw=any(abs(t - x) < 0.017 for x in ts), check=False)
            if fr is not None: ims.append(fr.convert('RGB').resize((427, 240)))
        sh = Image.new('RGB', (427 * 3, 240 * 4))
        for i, im in enumerate(ims[:12]): sh.paste(im, ((i % 3) * 427, (i // 3) * 240))
        sh.save(sys.argv[sys.argv.index('--stills') + 1])
    sys.exit(1 if errs else 0)
