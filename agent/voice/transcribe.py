"""Распознавание общей записи семьи (faster-whisper) → слова с временем, для раскладки по репликам сценария."""
import json, subprocess, sys
import numpy as np
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
m = WhisperModel(sys.argv[3] if len(sys.argv) > 3 else 'small', device='cpu', compute_type='int8')
pcm = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', src, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, check=True).stdout
audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0       # декодируем сами (без av)
segs, info = m.transcribe(audio, language='ru', word_timestamps=True, vad_filter=True, vad_parameters=dict(min_silence_duration_ms=400), beam_size=5)
res = []
for s in segs:
    res.append(dict(start=s.start, end=s.end, text=s.text, words=[dict(w=w.word, s=w.start, e=w.end, p=w.probability) for w in s.words]))
    print(f'{s.start:7.1f} {s.text}', flush=True)
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=0)
