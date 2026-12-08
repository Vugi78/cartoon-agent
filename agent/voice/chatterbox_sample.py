"""Образец Chatterbox Multilingual (MIT): русский, эмоции; тембр каждого героя клонируется с короткого образца Silero."""
import sys, subprocess, numpy as np, soundfile as sf, torch
sys.path.insert(0, 'agent/voice'); from sample_lines import LINES
sil, _ = torch.hub.load('snakers4/silero-models', 'silero_tts', language='ru', speaker='v5_ru', trust_repo=True)
refs = {}
for spk in {l[3] for l in LINES}:
    a = sil.apply_tts(text='Здравствуйте! Сегодня прекрасный день, и я рад вас видеть. Давайте начнём наш рассказ.', speaker=spk, sample_rate=24000)
    sf.write(f'ref_{spk}.wav', a.numpy(), 24000); refs[spk] = f'ref_{spk}.wav'
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
m = ChatterboxMultilingualTTS.from_pretrained(device='cpu')
EMO = {'Рассказчик': 0.4, 'Отец': 0.5, 'Мама': 0.55, 'Марьям': 0.8, 'Юсуф': 0.85}
out = []
for who, text, _, spk, semis in LINES:
    wav = m.generate(text, language_id='ru', audio_prompt_path=refs[spk], exaggeration=EMO[who], cfg_weight=0.4).squeeze().numpy()
    if semis:
        sf.write('t.wav', wav, m.sr); f = 2 ** (semis / 12)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 't.wav', '-af', f'asetrate={m.sr}*{f:.4f},aresample={m.sr},atempo={1/f:.4f}', 't2.wav'], check=True)
        wav, _ = sf.read('t2.wav')
    out += [wav, np.zeros(int(m.sr * 0.6))]; print('ok', who, flush=True)
w = np.concatenate(out); sf.write('cb.wav', w / np.abs(w).max() * 0.9, m.sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'cb.wav', '-b:a', '160k', 'sample_cb.mp3'], check=True)
