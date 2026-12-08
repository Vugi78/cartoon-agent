"""Озвучка Google Cloud Text-to-Speech, голоса Chirp 3 HD (русские).
Ключ берётся из переменной GOOGLE_TTS_KEY (GitHub Secrets) и никогда не печатается.
Предохранитель: в месяц не больше MONTH_CAP символов (бесплатно до 1 млн), счётчик — usage/tts_usage.json."""
import base64, datetime, json, os, urllib.request

KEY = os.environ.get('GOOGLE_TTS_KEY', '').strip()
MONTH_CAP = 900_000
USAGE = os.path.join(os.path.dirname(__file__), '..', 'usage', 'tts_usage.json')
# герой → (голос Chirp 3 HD, скорость речи, сдвиг высоты для детей в полутонах — делается ffmpeg)
VOICES = {
    'Рассказчик': ('ru-RU-Chirp3-HD-Iapetus', 0.95, 0),
    'Отец':       ('ru-RU-Chirp3-HD-Charon', 0.97, 0),
    'Дедушка':    ('ru-RU-Chirp3-HD-Schedar', 0.9, 0),
    'Мама':       ('ru-RU-Chirp3-HD-Aoede', 1.0, 0),
    'Марьям':     ('ru-RU-Chirp3-HD-Leda', 1.05, 3),
    'Юсуф':       ('ru-RU-Chirp3-HD-Puck', 1.05, 4),
}


def _usage():
    m = datetime.date.today().strftime('%Y-%m')
    u = json.load(open(USAGE)) if os.path.exists(USAGE) else {}
    return m, u


def available():
    return bool(KEY)


def synth(text, who, out_wav):
    """Пишет WAV 24 кГц. Возвращает (путь, сдвиг_полутонов) или None."""
    if not KEY:
        return None
    m, u = _usage()
    if u.get(m, 0) + len(text) > MONTH_CAP:
        print('TTS: месячный предел бесплатных символов — Google не вызываю'); return None
    name, rate, semis = VOICES.get(who, VOICES['Рассказчик'])
    body = {'input': {'text': text}, 'voice': {'languageCode': 'ru-RU', 'name': name},
            'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': 24000, 'speakingRate': rate}}
    req = urllib.request.Request('https://texttospeech.googleapis.com/v1/text:synthesize',
                                 data=json.dumps(body).encode(), method='POST',
                                 headers={'Content-Type': 'application/json', 'X-Goog-Api-Key': KEY})
    try:
        data = json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        print('TTS Google ошибка', e.code, e.read().decode()[:300].replace(KEY, '***')); return None
    open(out_wav, 'wb').write(base64.b64decode(data['audioContent']))
    u[m] = u.get(m, 0) + len(text)
    os.makedirs(os.path.dirname(USAGE), exist_ok=True); json.dump(u, open(USAGE, 'w'))
    return out_wav, semis
