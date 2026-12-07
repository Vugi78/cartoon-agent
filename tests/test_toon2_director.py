"""Сценарий из команд → проверка каждого кадра (без рендера). python3 tests/test_toon2_director.py [--stills путь]"""
import sys, json
sys.path.insert(0, 'agent')
from toon2.director import Director

SCRIPT = {
    "scene": {"sky": "sunny", "houses": ["house_a_01", "mosque_02", "house_b_03"], "trees": ["tree_b_04"], "seed": 2},
    "cast": {"yusuf": {"x": 0.05, "face": 1, "lane": 0}, "maryam": {"x": 0.02, "lane": 1}, "ahmad": {"x": 0.95, "face": -1, "lane": 1}},
    "props": {"stone": {"kind": "stone", "x": 0.42, "size": 0.62, "for": "yusuf", "lane": 0},
              "basket": {"kind": "basket", "x": 0.25, "size": 0.18, "for": "yusuf", "lane": 1},
              "tree": {"kind": "fruit_tree", "x": 0.86, "sprite": "tree_a_05", "h": 0.5}},
    "beats": [
        {"who": "yusuf", "do": "walk_to", "x": 0.25},
        {"who": "yusuf", "do": "look_down", "dur": 1.2},
        {"who": "yusuf", "do": "push", "obj": "stone", "to": 0.58},
        {"who": "maryam", "do": "skip_to", "x": 0.18, "with": 0},
        {"who": "maryam", "do": "take", "obj": "basket"},
        {"who": "maryam", "do": "give", "obj": "basket", "to": "yusuf"},
        {"who": "ahmad", "do": "wave", "dur": 2.4, "with": 0},
        {"who": "ahmad", "do": "pick_fruit", "tree": "tree"},
        {"who": "ahmad", "do": "namaz", "rakats": 2},
        {"who": "yusuf", "do": "say", "dur": 2.0},
        {"who": "yusuf", "do": "mood", "name": "happy"},
        {"who": "yusuf", "do": "wait", "dur": 1.5},
    ]
}

if __name__ == '__main__':
    d = Director(SCRIPT)
    errs = d.run_qa()
    print('длительность', round(d.duration, 1), 'с; ошибок:', len(errs))
    from collections import Counter
    for k, v in Counter(' '.join(e.split()[1:3]) + ' ' + e.split(')')[0].split(' ', 3)[-1][:40] for e in errs).most_common(12): print(' ', v, k)
    for e in errs[:10]: print('  ', e)
    if '--stills' in sys.argv:
        from PIL import Image
        ts = [i * d.duration / 12 for i in range(1, 12)]
        d2 = Director(SCRIPT); ims = []
        for i in range(int(d2.duration * 30)):
            t = i / 30
            fr = d2.frame(t, draw=any(abs(t - x) < 0.017 for x in ts), check=False)
            if fr is not None: ims.append(fr.convert('RGB').resize((427, 240)))
        sh = Image.new('RGB', (427 * 3, 240 * 4))
        for i, im in enumerate(ims[:12]): sh.paste(im, ((i % 3) * 427, (i // 3) * 240))
        sh.save(sys.argv[sys.argv.index('--stills') + 1])
    sys.exit(1 if errs else 0)
