"""Нарезка всех листов new_style/src по sheets.json + разметка поз (poses_meta.json):
anchor_x — центр корпуса (по нему ставим героя, чтобы при смене кадров тело не прыгало),
foot_y — нижняя точка стоп, hand — передняя точка рук (куда прикладывается предмет)."""
import json, os, shutil, sys, glob
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from cut_sheet import cut

NS = 'agent/assets/new_style'


def analyse(path):
    a = np.asarray(Image.open(path))[:, :, 3] > 40
    h, w = a.shape; rows = np.where(a.any(1))[0]; top, bot = rows[0], rows[-1]; hh = bot - top + 1
    torso = a[top + int(hh * 0.18): top + int(hh * 0.55)]
    cols = np.where(torso.sum(0) > max(2, torso.shape[0] * 0.35))[0]     # «толстая» часть — корпус, без вытянутых рук
    anchor = float(cols.mean()) if len(cols) else float(np.where(a.any(0))[0].mean())
    band = a[top + int(hh * 0.12): top + int(hh * 0.70)]
    xs = np.where(band.any(0))[0]; front = int(xs[-1])                     # герой смотрит вправо
    ys = np.where(band[:, front - 2:front + 1].any(1))[0]
    hand = [front, int(top + hh * 0.12 + ys.mean())]
    return dict(w=w, h=h, top=int(top), foot_y=int(bot), anchor_x=round(anchor, 1), hand=hand,
                hand_from_ground=round((bot - hand[1]) / hh, 3), reach=round((front - anchor) / hh, 3))


def main():
    jobs = json.load(open(f'{NS}/sheets.json', encoding='utf-8'))
    for src, (sub, names) in jobs.items():
        od = f'{NS}/{sub}'; os.makedirs(od, exist_ok=True); tmp = f'/tmp/cut_{src}'
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        got = cut(f'{NS}/src/{src}.jpg', 'x', tmp)
        if len(got) != len(names): print('ВНИМАНИЕ', src, len(got), 'объектов вместо', len(names))
        for g, n in zip(got, names): shutil.move(f'{tmp}/{g}.png', f'{od}/{n}.png')
    meta = {}
    for f in sorted(glob.glob(f'{NS}/poses/*/*.png')):
        ch, n = f.split('/')[-2], os.path.basename(f)[:-4]
        meta.setdefault(ch, {})[n] = analyse(f)
    json.dump(meta, open(f'{NS}/poses_meta.json', 'w'), ensure_ascii=False, indent=1)
    print('позы:', sum(len(v) for v in meta.values()))


if __name__ == '__main__':
    main()
