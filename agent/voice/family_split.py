"""Общая запись семьи → отдельный файл на каждую реплику сценария.
1) слова с временем из распознавания (words.json, faster-whisper);
2) раскладка реплик по записи: динамическое программирование по порядку реплик, дубли (перезаписи) —
   берётся последний удачный вариант, пропуски в записи не ломают остальное;
3) чистка: шумоподавление, срез гула, выравнивание громкости, длинные паузы внутри реплики укорачиваются;
4) episodes/<EP>/tts/<кадр>_<n>.wav + durations.json + отчёт report.json (какие реплики слабые/не найдены).
Запуск: python3 agent/voice/family_split.py <EP> <исходная запись>"""
import json, os, re, subprocess, sys
from collections import Counter
import numpy as np
from scipy.io import wavfile

EP, SRC = sys.argv[1], sys.argv[2]
D = f'episodes/{EP}'; SR = 24000
S = json.load(open(f'{D}/script.json'))
WJ = json.load(open(f'{D}/raw/words.json'))
words = [w for seg in WJ for w in seg['words']]


def norm(t):
    t = t.lower().replace('ё', 'е')
    return [w[:5] for w in re.findall(r'[а-яa-z0-9]+', t)]          # грубая основа слова: устойчиво к окончаниям


toks = [norm(w['w']) for w in words]
flat = []                                                           # (основа, индекс слова)
for k, tt in enumerate(toks):
    for t in tt: flat.append((t, k))
FT = [t for t, _ in flat]; FK = [k for _, k in flat]
N = len(FT)

lines = []                                                          # (ключ, роль, текст)
for sh in S['shots']:
    for i, (who, txt) in enumerate(sh.get('lines', [])):
        lines.append((f"{sh['id']}_{i}", who, txt))
LT = [norm(t) for _, _, t in lines]
total = sum(len(t) for t in LT)


def score(a, b):
    ca, cb = Counter(a), Counter(b); c = sum((ca & cb).values())
    return 2 * c / max(1, len(a) + len(b))


# кандидаты: для каждой реплики — начала j в окне вокруг ожидаемого места, длина окна ≈ длине реплики
cand = []
acc = 0
for i, lt in enumerate(LT):
    L = max(1, len(lt)); exp = acc / max(1, total) * N; acc += len(lt)
    lo, hi = max(0, int(exp - 0.25 * N)), min(N, int(exp + 0.25 * N))
    cs = []
    for j in range(lo, hi):
        best = (0, 0)
        for ln in {max(1, int(L * 0.75)), L, int(L * 1.25) + 1}:
            s_ = score(lt, FT[j:j + ln])
            if s_ > best[0]: best = (s_, ln)
        if best[0] >= 0.25: cs.append((j, j + best[1], best[0]))
    cand.append(cs)

# DP: реплики идут по порядку и не пересекаются; при равенстве берётся более поздний дубль
NEG = -1e9
prev = [(c[2] + 1e-6 * c[0], -1) for c in cand[0]] if cand[0] else []
choice = [prev]
for i in range(1, len(LT)):
    pc, cc = cand[i - 1], cand[i]
    # лучший итог для «предыдущая закончилась не позже t»: отсортировать предыдущие по концу
    order = sorted(range(len(pc)), key=lambda q: pc[q][1]) if pc else []
    ends = [pc[q][1] for q in order]; best_upto, bi = [], (NEG, -1)
    for q in order:
        v = choice[i - 1][q][0]
        if v > bi[0]: bi = (v, q)
        best_upto.append(bi)
    row = []
    for c in cc:
        import bisect
        p = bisect.bisect_right(ends, c[0]) - 1
        base = best_upto[p] if p >= 0 else (0.0 - 0.5, -1)      # реплика без предыдущей (пропуск) — штраф
        row.append((base[0] + c[2] + 1e-6 * c[0], base[1]))
    if not row: row = []
    choice.append(row)

# обратный проход (реплики без кандидатов — пропущены)
pick = [None] * len(LT)
i = len(LT) - 1
while i >= 0 and not choice[i]: i -= 1
q = int(np.argmax([v for v, _ in choice[i]])) if i >= 0 else -1
while i >= 0 and q >= 0:
    pick[i] = cand[i][q]; q = choice[i][q][1]; i -= 1
    while i >= 0 and q < 0 and not choice[i]: i -= 1
    if q < 0 and i >= 0 and choice[i]:
        q = int(np.argmax([v for v, _ in choice[i]]))

# исходник целиком в память: 24 кГц моно с чисткой шума
clean = f'/tmp/{EP}_clean.wav'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-ac', '1', '-ar', str(SR),
                '-af', 'highpass=f=85,lowpass=f=9500,afftdn=nf=-28:nr=18:tn=1,anlmdn=s=0.0008,dynaudnorm=f=200:g=11:p=0.9', clean], check=True)
sr, A = wavfile.read(clean); A = A.astype(np.float32) / 32768.0
os.makedirs(f'{D}/tts', exist_ok=True)
dur, rep = {}, []
for i, (key, who, txt) in enumerate(lines):
    p = pick[i]
    if p is None or p[2] < 0.45:
        rep.append(dict(n=i + 1, key=key, who=who, text=txt, score=round(p[2], 2) if p else 0, status='не найдена' if p is None else 'слабая'))
    if p is None:
        seg = np.zeros(int(SR * max(1.5, len(txt) / 14)), np.float32)
    else:
        k0, k1 = FK[p[0]], FK[min(p[1], N) - 1]
        t0 = max(0.0, words[k0]['s'] - 0.12); t1 = words[k1]['e'] + 0.22
        if i + 1 < len(lines) and pick[i + 1] is not None: t1 = min(t1, words[FK[pick[i + 1][0]]]['s'] - 0.05)
        parts, last = [], t0                                      # длинные паузы внутри реплики → 0,35 с
        for k in range(k0, k1 + 1):
            if words[k]['s'] - last > 0.7 and k > k0:
                parts.append((last_cut, words[k - 1]['e'] + 0.12)); last_cut = words[k]['s'] - 0.12
            if k == k0: last_cut = t0
            last = words[k]['e']
        parts.append((last_cut, t1))
        gap = np.zeros(int(0.35 * SR), np.float32)
        seg = np.concatenate([x for a_, b_ in parts for x in (A[int(a_ * SR):int(b_ * SR)], gap)][:-1])
        fade = min(len(seg) // 4, int(0.02 * SR))
        if fade: seg[:fade] *= np.linspace(0, 1, fade); seg[-fade:] *= np.linspace(1, 0, fade)
        pk = np.abs(seg).max() or 1; seg = seg / pk * 0.89
    wavfile.write(f'{D}/tts/{key}.wav', SR, (seg * 32767).astype(np.int16))
    dur[key] = round(len(seg) / SR, 3)
json.dump(dur, open(f'{D}/tts/durations.json', 'w'), ensure_ascii=False, indent=1)
json.dump(rep, open(f'{D}/raw/report.json', 'w'), ensure_ascii=False, indent=1)
print(f'реплик {len(lines)}, найдено {sum(p is not None for p in pick)}, слабых/ненайденных {len(rep)}; итог речи {sum(dur.values()) / 60:.1f} мин')
for r in rep: print(f"  {r['n']:03d} {r['status']} ({r['score']}) {r['who']}: {r['text'][:60]}")
