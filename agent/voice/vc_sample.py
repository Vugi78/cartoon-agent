"""Озвучка в 2 шага: Silero (правильные русские ударения и интонация) → Chatterbox VC (тембр владельца)."""
import sys, json, subprocess, numpy as np, soundfile as sf, torch
sys.path.insert(0, 'agent/voice'); from story_lines import LINES
F = json.load(open('agent/voices/voices.json'))['Отец']
sil, _ = torch.hub.load('snakers4/silero-models', 'silero_tts', language='ru', speaker='v5_ru', trust_repo=True)
from chatterbox.vc import ChatterboxVC
vc = ChatterboxVC.from_pretrained(device='cpu')
out = []
for k, (who, text) in enumerate(LINES):
    rate = 'slow' if who == 'Рассказчик' else 'medium'
    ssml = f'<speak><prosody rate="{rate}">{text}</prosody></speak>'
    a = sil.apply_tts(ssml_text=ssml, speaker='aidar' if who == 'Рассказчик' else 'eugene', sample_rate=24000)
    src = f'src_{k}.wav'; sf.write(src, a.numpy(), 24000)
    wav = vc.generate(audio=src, target_voice_path=F['ref20'])
    out += [wav.squeeze().numpy(), np.zeros(int(vc.sr * 0.55))]; print('ok', who, flush=True)
w = np.concatenate(out); sf.write('story.wav', w / np.abs(w).max() * 0.9, vc.sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'story.wav', '-af', 'loudnorm=I=-17:TP=-1.5', '-b:a', '160k', 'story_vc.mp3'], check=True)
