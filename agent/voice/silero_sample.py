"""Образец озвучки Silero (бесплатно, на сервере): несколько реплик разными голосами → sample.mp3"""
import subprocess, torch, numpy as np
from scipy.io import wavfile
SR = 48000
LINES = [
    ('aidar',  'medium', 'Посланник Аллаха, мир ему и благословение, сказал: «Улыбка твоему брату — это милостыня».'),
    ('xenia',  'high',   'Папа, давай угостим Юсуфа финиками!'),
    ('eugene', 'low',    'Хорошая мысль. Делиться — это хорошо.'),
    ('baya',   'x-high', 'Спасибо, Марьям!'),
    ('eugene', 'low',    'Пусть Аллах благословит вас, дети.'),
]
model = None
for mid in ('v5_ru', 'v4_ru'):
    try:
        model, _ = torch.hub.load('snakers4/silero-models', 'silero_tts', language='ru', speaker=mid, trust_repo=True)
        print('модель', mid, 'голоса:', model.speakers); break
    except Exception as e:
        print(mid, 'не загрузилась:', e)
out = []
for spk, pitch, text in LINES:
    if spk not in model.speakers: spk = model.speakers[0]
    ssml = f'<speak><prosody pitch="{pitch}" rate="medium">{text}</prosody></speak>'
    try:
        a = model.apply_tts(ssml_text=ssml, speaker=spk, sample_rate=SR)
    except Exception as e:
        print('без SSML:', e); a = model.apply_tts(text=text, speaker=spk, sample_rate=SR)
    out += [a.numpy(), np.zeros(int(SR * 0.6))]
w = np.concatenate(out); w = w / max(1e-6, np.abs(w).max()) * 0.9
wavfile.write('sample.wav', SR, (w * 32767).astype(np.int16))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'sample.wav', '-b:a', '160k', 'sample.mp3'], check=True)
print('готово')
