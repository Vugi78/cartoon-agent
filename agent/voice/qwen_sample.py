"""Образец Qwen3-TTS (Apache-2.0): голос по текстовому описанию (VoiceDesign)."""
import sys, subprocess, numpy as np, torch, soundfile as sf
sys.path.insert(0, 'agent/voice'); from sample_lines import LINES
from qwen_tts import Qwen3TTSModel
m = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign', device_map='cpu', dtype=torch.float32)
out, sr = [], 24000
for who, text, desc, _, _ in LINES:
    wavs, sr = m.generate_voice_design(text=text, language='Russian', instruct=desc)
    out += [np.asarray(wavs[0], dtype=np.float32), np.zeros(int(sr * 0.6), np.float32)]; print('ok', who, flush=True)
w = np.concatenate(out); sf.write('qwen.wav', w / np.abs(w).max() * 0.9, sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'qwen.wav', '-b:a', '160k', 'sample_qwen.mp3'], check=True)
