"""Временная озвучка серии: мужские роли — Silero → голос владельца (Chatterbox VC), остальные — Silero.
Если в episodes/<ep>/voice/ есть живая запись семьи для реплики — берётся она. Выход: episodes/<ep>/tts/*.wav + durations.json"""
import sys, os, json, numpy as np, soundfile as sf, torch
ep = sys.argv[1]; D = f'episodes/{ep}'; S = json.load(open(f'{D}/script.json'))
os.makedirs(f'{D}/tts', exist_ok=True)
SH = next((a.split('=')[1] for a in sys.argv if a.startswith('--shard=')), '0/1'); SI, SN = map(int, SH.split('/'))
if os.path.exists(f'{D}/tts/durations.json') and '--force' not in sys.argv:
    print('озвучка уже есть'); sys.exit(0)
SIL = {'Рассказчик': ('aidar', 'slow', 'medium'), 'Дедушка': ('aidar', 'slow', 'low'), 'Отец': ('eugene', 'medium', 'medium'),
       'Марьям': ('xenia', 'medium', 'high'), 'Юсуф': ('baya', 'fast', 'x-high'), 'Мама': ('kseniya', 'medium', 'medium'),
       'Халима': ('kseniya', 'slow', 'low'), 'Тимур': ('eugene', 'fast', 'x-high')}
VC_ROLES = {'Рассказчик', 'Дедушка', 'Отец'}
sil, _ = torch.hub.load('snakers4/silero-models', 'silero_tts', language='ru', speaker='v5_ru', trust_repo=True)
vc = None
if os.path.exists('agent/voices/father_ref20.wav'):
    from chatterbox.vc import ChatterboxVC
    vc = ChatterboxVC.from_pretrained(device='cpu')
dur = {}; n_line = -1
for shot in S['shots']:
    for i, (who, text) in enumerate(shot.get('lines', [])):
        n_line += 1
        if n_line % SN != SI: continue                    # своя часть реплик (параллельная озвучка)
        key = f'{shot["id"]}_{i}'; out = f'{D}/tts/{key}.wav'
        spk, rate, pitch = SIL.get(who, SIL['Рассказчик'])
        a = sil.apply_tts(ssml_text=f'<speak><prosody rate="{rate}" pitch="{pitch}">{text}</prosody></speak>', speaker=spk, sample_rate=24000).numpy()
        if who in VC_ROLES and vc:
            sf.write('src.wav', a, 24000)
            w = vc.generate(audio='src.wav', target_voice_path='agent/voices/father_ref20.wav').squeeze().numpy()
            if who == 'Дедушка':                      # дедушка чуть ниже и медленнее голоса владельца
                import subprocess; sf.write('g.wav', w, vc.sr)
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'g.wav', '-af', f'asetrate={vc.sr}*0.94,aresample=24000,atempo=1.0', 'g2.wav'], check=True)
                w, _ = sf.read('g2.wav'); sr = 24000
            else:
                sr = vc.sr
        else:
            w, sr = a, 24000
        if sr != 24000:
            import subprocess; sf.write('r.wav', w, sr)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'r.wav', '-ar', '24000', 'r2.wav'], check=True); w, _ = sf.read('r2.wav')
        w = w / max(1e-6, np.abs(w).max()) * 0.9
        sf.write(out, w, 24000); dur[key] = round(len(w) / 24000, 2); print('ok', key, who, dur[key], flush=True)
json.dump(dur, open(f'{D}/tts/durations_{SI}.json' if SN > 1 else f'{D}/tts/durations.json', 'w'), ensure_ascii=False, indent=1)
