"""Проверка подключения к YouTube: какие секреты заданы и к какому каналу есть доступ.
Сами ключи никогда не печатаются."""
import json
import os
import sys
import urllib.parse
import urllib.request

need = ['YOUTUBE_CLIENT_ID', 'YOUTUBE_CLIENT_SECRET', 'YOUTUBE_REFRESH_TOKEN']
missing = [k for k in need if not os.environ.get(k)]
for k in need:
    print(f'{k}: {"задан" if os.environ.get(k) else "НЕТ"}')
if missing:
    sys.exit('Не заданы секреты: ' + ', '.join(missing))


def post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b'{}')
        sys.exit(f'Google отказал при получении доступа: {body.get("error")} — {body.get("error_description", "")}')


tok = post('https://oauth2.googleapis.com/token', dict(
    client_id=os.environ['YOUTUBE_CLIENT_ID'].strip(), client_secret=os.environ['YOUTUBE_CLIENT_SECRET'].strip(),
    refresh_token=os.environ['YOUTUBE_REFRESH_TOKEN'].strip(), grant_type='refresh_token'))
print('Доступ получен, права:', tok.get('scope'))
req = urllib.request.Request('https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true',
                             headers={'Authorization': 'Bearer ' + tok['access_token']})
with urllib.request.urlopen(req, timeout=30) as r:
    d = json.loads(r.read())
for ch in d.get('items', []):
    s = ch['statistics']
    print(f'КАНАЛ: «{ch["snippet"]["title"]}» (id {ch["id"]}), видео: {s.get("videoCount")}, подписчиков: {s.get("subscriberCount", "скрыто")}')
if not d.get('items'):
    sys.exit('Доступ есть, но канал не найден — возможно, при входе выбран аккаунт без канала')
# check 1796492984
