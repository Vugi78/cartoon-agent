"""Звук серии без музыки: фон локаций, шаги по песку, шелест, голоса (edge-tts, запасной — без голоса).
Запуск: python3 agent/audio_mix.py output/share  → audio.wav и final.mp4"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agent import tts_google
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter

OUT = sys.argv[1]
ev = json.load(open(os.path.join(OUT, 'events.json')))
SR, DUR, CUT = 44100, ev['dur'], ev['cut']
N = int(SR * DUR); g = np.random.default_rng(3)
VOICES = {'Отец': ('ru-RU-DmitryNeural', '-6Hz', '-8%'), 'Марьям': ('ru-RU-SvetlanaNeural', '+45Hz', '+4%'),
          'Юсуф': ('ru-RU-DmitryNeural', '+70Hz', '+6%'), 'Рассказчик': ('ru-RU-DmitryNeural', '+0Hz', '-6%')}


def band(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype='band'); return lfilter(b, a, x)


def env(n, a=0.01, r=0.1):
    e = np.ones(n); ka, kr = int(a * SR), int(r * SR)
    e[:ka] = np.linspace(0, 1, ka); e[-kr:] = np.linspace(1, 0, kr); return e


mix = np.zeros(N)
t = np.arange(N) / SR
# фон рынка: гул толпы (полосовой шум с «дыханием»), скрип телеги изредка
crowd = band(g.standard_normal(N), 250, 1800) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.23 * t) ** 2)
mix += crowd * 0.05 * (t < CUT)
# фон двора: ветер + шелест листьев
wind = band(g.standard_normal(N), 80, 500) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.11 * t))
mix += wind * 0.06 * (t >= CUT) + wind * 0.025 * (t < CUT)
# птицы: короткие трели
for k in range(int(DUR / 1.3)):
    t0 = g.uniform(0, DUR - 0.5)
    for j in range(g.integers(2, 4)):
        n = int(0.07 * SR); tt = np.arange(n) / SR
        f = g.uniform(2600, 4200) * (1 + 0.6 * tt / 0.07)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.005, 0.03) * 0.05
        i0 = int((t0 + j * 0.11) * SR); mix[i0:i0 + n] += s[:max(0, min(n, N - i0))]
# шаги по песку: мягкий шорох
for st in ev['steps']:
    n = int(0.12 * SR); s = band(g.standard_normal(n), 300, 2500) * np.exp(-np.arange(n) / (0.03 * SR)) * 0.10 * st['vol']
    i0 = int(st['t'] * SR); mix[i0:i0 + n] += s[:max(0, min(n, N - i0))]
# шелест корзинки
for r in ev['rustle']:
    n = int(0.35 * SR); s = band(g.standard_normal(n), 1500, 6000) * env(n, 0.02, 0.2) * 0.07
    i0 = int(r['t'] * SR); mix[i0:i0 + n] += s[:max(0, min(n, N - i0))]
# переход между локациями — фон затихает
fade = np.clip(np.abs(t - CUT) / 0.5, 0, 1); mix *= np.minimum(fade, np.clip(t / 0.6, 0, 1))

# голоса
speech = np.zeros(N); voiced = 0
try:
    print('ru-голоса:', [l.split()[0] for l in subprocess.run(['edge-tts', '--list-voices'], capture_output=True, text=True, timeout=60).stdout.splitlines() if l.startswith('ru-')])
except Exception as e:
    print('список голосов недоступен', e)
for d in ev['dialog']:
    v, pitch, rate = VOICES.get(d['who'], VOICES['Рассказчик'])
    with tempfile.TemporaryDirectory() as td:
        mp3, wav = os.path.join(td, 'a.mp3'), os.path.join(td, 'a.wav')
        try:
            g = tts_google.synth(d['text'], d['who'], os.path.join(td, 'g.wav'))
            if g:                                   # Google Chirp 3 HD; детям — чуть выше голос без изменения темпа
                semis = g[1]; f = 2 ** (semis / 12)
                af = f'asetrate=24000*{f:.4f},aresample=24000,atempo={1 / f:.4f}' if semis else 'anull'
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', g[0], '-af', af, '-ac', '1', '-ar', str(SR), wav], check=True)
                sr, a = wavfile.read(wav); a = a.astype(float) / 32768
                i0 = int(d['t'] * SR); n = min(len(a), N - i0); speech[i0:i0 + n] += a[:n] * 0.9; voiced += 1
                print('голос Google:', d['who']); continue
            ok = False
            for vv, pp, rr in [(v, pitch, rate), (v, '+0Hz', '+0%'), ('ru-RU-DmitryNeural', pitch, rate), ('ru-RU-SvetlanaNeural', pitch, rate)]:
                p_ = subprocess.run(['edge-tts', '--voice', vv, f'--pitch={pp}', f'--rate={rr}', '--text', d['text'], '--write-media', mp3],
                                    capture_output=True, text=True, timeout=60)
                if p_.returncode == 0 and os.path.exists(mp3) and os.path.getsize(mp3) > 1000:
                    ok = True; break
                print('edge-tts', vv, pp, rr, '→', (p_.stderr or '').strip().splitlines()[-1:] )
            if not ok:
                raise RuntimeError('нет голоса')
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp3, '-ac', '1', '-ar', str(SR), wav], check=True)
            sr, a = wavfile.read(wav); a = a.astype(float) / 32768
            i0 = int(d['t'] * SR); n = min(len(a), N - i0); speech[i0:i0 + n] += a[:n] * 0.9; voiced += 1
        except Exception as e:
            print('голос не синтезирован:', d['who'], type(e).__name__)
duck = np.convolve((np.abs(speech) > 0.02).astype(float), np.ones(int(0.2 * SR)) / int(0.2 * SR), 'same')
mix = mix * (1 - 0.6 * np.clip(duck, 0, 1)) + speech
mix = mix / max(1.0, np.abs(mix).max() / 0.95)
wavfile.write(os.path.join(OUT, 'audio.wav'), SR, (mix * 32767).astype(np.int16))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(OUT, 'clip.mp4'), '-i', os.path.join(OUT, 'audio.wav'),
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', os.path.join(OUT, 'final.mp4')], check=True)
print(f'звук готов, голосов: {voiced}/{len(ev["dialog"])}')
