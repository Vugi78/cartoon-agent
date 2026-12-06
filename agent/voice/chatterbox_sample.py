"""Образец Chatterbox Multilingual (MIT): русский, управление эмоцией."""
import sys, subprocess, numpy as np, soundfile as sf
sys.path.insert(0, 'agent/voice'); from sample_lines import LINES
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
m = ChatterboxMultilingualTTS.from_pretrained(device='cpu')
EMO = {'Рассказчик': 0.4, 'Отец': 0.5, 'Марьям': 0.8, 'Юсуф': 0.8}
out = []
for who, text, desc in LINES:
    wav = m.generate(text, language_id='ru', exaggeration=EMO[who], cfg_weight=0.4)
    out += [wav.squeeze().numpy(), np.zeros(int(m.sr * 0.6))]; print('ok', who)
w = np.concatenate(out); sf.write('cb.wav', w / np.abs(w).max() * 0.9, m.sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'cb.wav', '-b:a', '160k', 'sample_cb.mp3'], check=True)
