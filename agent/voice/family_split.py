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
    t = t.lower().replace('ё', 'е'); t = re.sub(r'\bаль-', 'аль', t)   # «аль-Бухари» = «Альбухари»
    for a_, b_ in (('юсов', 'юсуф'), ('ахмат', 'ахмад'), ('тимор', 'тимур')): t = t.replace(a_, b_)   # как распознаватель пишет имена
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

# номера реплик, прочитанные вслух («Сцена 002», «145.»), — точные метки начала; повтор номера = перезапись
MARK = {}
for k, w in enumerate(words):
    m_ = re.fullmatch(r'\W*0*(\d{1,3})\W*', w['w'].strip())
    if m_ and 1 <= int(m_.group(1)) <= len(lines):
        v = int(m_.group(1)); pv = pick[v - 1]
        if pv is not None and abs(FK[pv[0]] - k) <= 40:          # метка верна, только если рядом и текст этой реплики
            MARK.setdefault(v, []).append(k)
allmarks = sorted(k for v in MARK.values() for k in v)
wstem = [set(t) for t in toks]
span = [None] * len(lines)
for i in range(len(lines)):
    n = i + 1; ls = set(LT[i]); p = pick[i]
    k0 = FK[p[0]] if p else None; k1 = FK[min(p[1], N) - 1] if p else None
    ms = [m for m in MARK.get(n, []) if k1 is None or m <= k1 + 3]
    if ms:                                                         # последний прочитанный номер этой реплики — с него и начинаем
        m = ms[-1]; nxt = next((x for x in allmarks if x > m), len(words))
        k0 = m + 1
        if k1 is None or k1 < k0 or k1 >= nxt: k1 = nxt - 1
    if k0 is None: continue
    nxt = next((x for x in allmarks if x > k0), len(words)); k1 = min(k1, nxt - 1)
    while k0 < k1 and not (wstem[k0] & ls): k0 += 1             # срезаем лишнее по краям (имя роли, номер)
    while k1 > k0 and not (wstem[k1] & ls): k1 -= 1
    lo = max([x for x in allmarks if x < k0] + [-1]) + 1            # не заходить за предыдущий номер
    hi = next((x for x in allmarks if x > k1), len(words)) - 1
    prev_end = span[i - 1][1] if i and span[i - 1] else -1
    # оговорка с повтором без номера: последний заход, с которым не теряется ни одно слово реплики
    def tail(k):
        c = Counter(t for q in range(k, k1 + 1) for t in toks[q]); return sum((Counter(LT[i]) & c).values())
    full = tail(k0); restarted = False
    for k in range(k1 - 1, k0, -1):
        if tail(k) >= full and (wstem[k] & ls):
            for _ in range(2):                                     # до начала фразы: не больше 2 слов назад, вплотную
                if k - 1 > k0 and words[k]['s'] - words[k - 1]['e'] < 0.35 and not (wstem[k - 1] & set(LT[i][1:])): k -= 1
            k0 = k; restarted = True; break
    for _ in range(4):                                              # вернуть срезанные слова реплики по краям
        if not restarted and k0 - 1 >= max(lo, prev_end + 1) and (wstem[k0 - 1] & ls) and words[k0]['s'] - words[k0 - 1]['e'] < 1.6: k0 -= 1
        if k1 + 1 <= hi and (wstem[k1 + 1] & ls) and words[k1 + 1]['s'] - words[k1]['e'] < 1.6: k1 += 1
    span[i] = (k0, k1)

# исходник целиком в память: 24 кГц моно с чисткой шума
clean = f'/tmp/{EP}_clean.wav'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-ac', '1', '-ar', str(SR),
                '-af', 'highpass=f=85,lowpass=f=9500,afftdn=nf=-28:nr=18:tn=1,anlmdn=s=0.0008,dynaudnorm=f=200:g=11:p=0.9', clean], check=True)
sr, A = wavfile.read(clean); A = A.astype(np.float32) / 32768.0
os.makedirs(f'{D}/tts', exist_ok=True)
dur, rep = {}, []
for i, (key, who, txt) in enumerate(lines):
    p = pick[i]; sp = span[i]
    if sp is not None:                                              # итоговая похожесть найденного куска на текст реплики
        sc = score(LT[i], [t for k in range(sp[0], sp[1] + 1) for t in toks[k]])
        if sc < float(os.environ.get('REP', 0.8)): rep.append(dict(n=i + 1, key=key, who=who, text=txt, score=round(sc, 2), status='слабая',
                                     heard=' '.join(words[k]['w'].strip() for k in range(sp[0], sp[1] + 1))))
    else: rep.append(dict(n=i + 1, key=key, who=who, text=txt, score=0, status='не найдена'))
    if sp is None:
        seg = np.zeros(int(SR * max(1.5, len(txt) / 14)), np.float32)
    else:
        k0, k1 = sp
        t0 = max(0.0, words[k0]['s'] - 0.12); t1 = words[k1]['e'] + 0.22
        if k1 + 1 < len(words): t1 = min(t1, words[k1 + 1]['s'] - 0.03)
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
print(f'реплик {len(lines)}, найдено {sum(x is not None for x in span)}, слабых/ненайденных {len(rep)}; итог речи {sum(dur.values()) / 60:.1f} мин')
for r in rep: print(f"  {r['n']:03d} {r['status']} ({r['score']}) {r['who']}: {r['text'][:60]}")
