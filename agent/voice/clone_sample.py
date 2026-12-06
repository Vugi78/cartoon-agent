"""Озвучка историей голосом владельца: Chatterbox (клон по образцу) и Qwen3-TTS Base (клон по образцу+тексту)."""
import sys, json, subprocess, numpy as np, soundfile as sf
sys.path.insert(0, 'agent/voice'); from story_lines import LINES
V = json.load(open('agent/voices/voices.json')); F = V['Отец']
engine = sys.argv[1]
out = []
if engine == 'cb':
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device='cpu'); sr = m.sr
    for who, text in LINES:
        wav = m.generate(text, language_id='ru', audio_prompt_path=F['ref20'], exaggeration=0.5 if who == 'Отец' else 0.4, cfg_weight=0.45)
        out += [wav.squeeze().numpy(), np.zeros(int(sr * 0.55))]; print('ok', who, flush=True)
else:
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cpu', dtype=torch.float32)
    for who, text in LINES:
        wavs, sr = m.generate_voice_clone(text=text, language='Russian', ref_audio=F['ref'], ref_text=F['ref_text'])
        out += [np.asarray(wavs[0], dtype=np.float32), np.zeros(int(sr * 0.55), np.float32)]; print('ok', who, flush=True)
w = np.concatenate(out); sf.write('story.wav', w / np.abs(w).max() * 0.9, sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'story.wav', '-b:a', '160k', f'story_{engine}.mp3'], check=True)
