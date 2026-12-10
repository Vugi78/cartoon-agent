"""SafeToon -> YouTube uploader (YouTube Data API v3, no extra libraries).

One-time setup (owner):
  1. Google Cloud -> APIs & Services -> Credentials -> Create OAuth client ID -> "Desktop app".
     Download the JSON and save it as secrets/youtube_client.json (secrets/ is not committed).
  2. python safetoon/youtube.py auth      # browser opens, choose the SafeToon channel, press Allow
  3. python safetoon/youtube.py whoami    # shows which channel is connected

Daily use:
  python safetoon/youtube.py upload safetoon/episodes/E02-ppe.yaml en [--privacy public] [--at 2026-12-15T09:00:00Z]
  python safetoon/youtube.py publish-next       # renders (if needed) and uploads the next episode from queue.yaml

Secrets are never printed. Uploaded videos are recorded in safetoon/published.json.
"""
import http.server
import json
import os
import secrets as pysecrets
import socket
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SECRETS = os.path.join(ROOT, 'secrets')
CLIENT = os.path.join(SECRETS, 'youtube_client.json')
TOKEN = os.path.join(SECRETS, 'youtube_token.json')
PUBLISHED = os.path.join(HERE, 'published.json')
CHANNEL = os.path.join(HERE, 'channel.yaml')
SCOPES = 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl'


def client():
    if not os.path.exists(CLIENT):
        sys.exit('Нет secrets/youtube_client.json — скачайте OAuth-клиент «Desktop app» из Google Cloud.')
    with open(CLIENT, encoding='utf-8') as fh:
        d = json.load(fh)
    return d.get('installed') or d.get('web')


def post_form(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method='POST')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b'{}')
        sys.exit('Google: %s — %s' % (body.get('error'), body.get('error_description', '')))


def auth():
    c = client()
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    redirect = 'http://127.0.0.1:%d' % port
    state = pysecrets.token_urlsafe(16)
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write('Готово, можно закрыть вкладку и вернуться в Claude.'.encode('utf-8'))

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(('127.0.0.1', port), H)
    th = threading.Thread(target=srv.handle_request)
    th.start()
    url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urllib.parse.urlencode(dict(
        client_id=c['client_id'], redirect_uri=redirect, response_type='code', scope=SCOPES,
        access_type='offline', prompt='consent', state=state))
    print('Открываю браузер для входа в Google. Если не открылся, откройте ссылку:\n' + url)
    webbrowser.open(url)
    th.join(timeout=600)
    srv.server_close()
    if got.get('state') != state or 'code' not in got:
        sys.exit('Вход не завершён: ' + got.get('error', 'нет ответа'))
    tok = post_form('https://oauth2.googleapis.com/token', dict(
        code=got['code'], client_id=c['client_id'], client_secret=c['client_secret'],
        redirect_uri=redirect, grant_type='authorization_code'))
    if 'refresh_token' not in tok:
        sys.exit('Google не выдал refresh_token — повторите auth.')
    os.makedirs(SECRETS, exist_ok=True)
    with open(TOKEN, 'w', encoding='utf-8') as fh:
        json.dump({'refresh_token': tok['refresh_token']}, fh)
    print('Доступ сохранён в secrets/youtube_token.json')
    whoami()


def access_token():
    c = client()
    if not os.path.exists(TOKEN):
        sys.exit('Нет доступа к YouTube: выполните  python safetoon/youtube.py auth')
    with open(TOKEN, encoding='utf-8') as fh:
        rt = json.load(fh)['refresh_token']
    return post_form('https://oauth2.googleapis.com/token', dict(
        client_id=c['client_id'], client_secret=c['client_secret'], refresh_token=rt,
        grant_type='refresh_token'))['access_token']


def api(url, tok, data=None, method='GET', headers=None):
    h = {'Authorization': 'Bearer ' + tok}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        return urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as e:
        sys.exit('YouTube API %d: %s' % (e.code, e.read().decode('utf-8', 'replace')[:500]))


def whoami():
    tok = access_token()
    r = api('https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true', tok)
    d = json.loads(r.read())
    for ch in d.get('items', []):
        print('Канал: «%s» (id %s), видео: %s' % (ch['snippet']['title'], ch['id'], ch['statistics'].get('videoCount')))
    if not d.get('items'):
        print('Доступ есть, но канал не найден — при входе выбран аккаунт без канала.')


def channel_cfg():
    with open(CHANNEL, encoding='utf-8') as fh:
        return yaml.safe_load(fh)


def published():
    if os.path.exists(PUBLISHED):
        with open(PUBLISHED, encoding='utf-8-sig') as fh:
            return json.load(fh)
    return {}


def upload(ep_path, lang, privacy=None, at=None):
    sys.path.insert(0, HERE)
    import engine
    ep = engine.Episode(ep_path)
    ch = channel_cfg()
    key = '%s-%s' % (ep.id, lang)
    done = published()
    if key in done:
        print('Уже загружено: https://youtu.be/' + done[key]['id'])
        return done[key]['id']
    path = engine.out_name(ep, lang)
    if not os.path.exists(path):
        print('Рендер', path)
        engine.render(ep, lang)
    yt = ep.cfg.get('youtube', {})

    def pick(v):
        return v.get(lang) or v.get('en') if isinstance(v, dict) else v
    privacy = privacy or ch.get('privacy', 'private')
    status = {'privacyStatus': privacy, 'selfDeclaredMadeForKids': bool(ch.get('made_for_kids', False)),
              'embeddable': True, 'license': 'youtube', 'publicStatsViewable': True,
              'containsSyntheticMedia': False}  # cartoon, not realistic altered media
    if at:
        status['privacyStatus'] = 'private'
        status['publishAt'] = at
    body = {'snippet': {'title': pick(yt.get('title', ep.id))[:100], 'description': pick(yt.get('description', '')),
                        'tags': yt.get('tags', []), 'categoryId': str(ch.get('category', 27)),
                        'defaultLanguage': lang, 'defaultAudioLanguage': lang},
            'status': status,
            'localizations': localizations(yt)}
    tok = access_token()
    size = os.path.getsize(path)
    r = api('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,localizations', tok,
            json.dumps(body).encode('utf-8'), 'POST',
            {'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4',
             'X-Upload-Content-Length': str(size)})
    loc = r.headers['Location']
    with open(path, 'rb') as fh:
        r = api(loc, tok, fh.read(), 'PUT', {'Content-Type': 'video/mp4', 'Content-Length': str(size)})
    vid = json.loads(r.read())
    done[key] = {'id': vid['id'], 'privacy': vid['status'].get('privacyStatus'), 'at': at}
    with open(PUBLISHED, 'w', encoding='utf-8') as fh:
        json.dump(done, fh, ensure_ascii=False, indent=1)
    print('Загружено: https://youtu.be/%s (%s)' % (vid['id'], vid['status'].get('privacyStatus')))
    try:
        set_thumb(ep_path, lang)
    except SystemExit as e:
        print('Обложку поставить не удалось:', e)
    if vid['status'].get('privacyStatus') == 'public' and ch.get('site', True) and ep.cfg.get('site_list', True) and lang == 'en':
        try:  # load by path: the name "site" clashes with Python's own module
            import importlib.util
            spec = importlib.util.spec_from_file_location('st_site', os.path.join(HERE, 'site.py'))
            st_site = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(st_site)
            st_site.add(ep_path, lang)
        except (Exception, SystemExit) as e:
            print('Сайт не обновлён:', e)
    return vid['id']


def set_thumb(ep_path, lang):
    sys.path.insert(0, HERE)
    import engine
    ep = engine.Episode(ep_path)
    vid = published()['%s-%s' % (ep.id, lang)]['id']
    path = engine.thumbnail(ep, lang)
    with open(path, 'rb') as fh:
        data = fh.read()
    api('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=' + vid, access_token(), data, 'POST',
        {'Content-Type': 'image/jpeg', 'Content-Length': str(len(data))})
    print('Обложка установлена:', vid)


def localizations(yt):
    """Title/description in every language of the episode: viewers see their own language."""
    out = {}
    titles, descs = yt.get('title', {}), yt.get('description', {})
    if isinstance(titles, dict):
        for lg, ttl in titles.items():
            d = descs.get(lg, '') if isinstance(descs, dict) else descs
            out[lg] = {'title': ttl[:100], 'description': d}
    return out


def localize(ep_path, lang):
    """Add translated titles/descriptions to an already uploaded video."""
    sys.path.insert(0, HERE)
    import engine
    ep = engine.Episode(ep_path)
    key = '%s-%s' % (ep.id, lang)
    vid = published()[key]['id']
    tok = access_token()
    cur = json.loads(api('https://www.googleapis.com/youtube/v3/videos?part=snippet&id=' + vid, tok).read())['items'][0]
    sn = cur['snippet']
    sn['defaultLanguage'] = lang
    body = {'id': vid, 'snippet': {k: sn[k] for k in ('title', 'description', 'tags', 'categoryId', 'defaultLanguage') if k in sn},
            'localizations': localizations(ep.cfg.get('youtube', {}))}
    r = api('https://www.googleapis.com/youtube/v3/videos?part=snippet,localizations', tok,
            json.dumps(body).encode('utf-8'), 'PUT', {'Content-Type': 'application/json; charset=UTF-8'})
    d = json.loads(r.read())
    print('Переводы добавлены: %s → %s' % (vid, ', '.join(sorted(d.get('localizations', {})))))


def publish_next():
    ch = channel_cfg()
    done = published()
    for ep_file in ch.get('queue', []):
        path = os.path.join(HERE, 'episodes', ep_file)
        with open(path, encoding='utf-8') as fh:
            eid = yaml.safe_load(fh)['id']
        langs = ch.get('langs', ['en'])
        if all('%s-%s' % (eid, lg) in done for lg in langs):
            continue
        for lg in langs:
            upload(path, lg)
        return
    print('Очередь пуста: все серии из channel.yaml уже загружены.')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'whoami'
    if cmd == 'auth':
        auth()
    elif cmd == 'whoami':
        whoami()
    elif cmd == 'upload':
        args = sys.argv[2:]
        privacy = at = None
        if '--privacy' in args:
            privacy = args[args.index('--privacy') + 1]
        if '--at' in args:
            at = args[args.index('--at') + 1]
        upload(args[0], args[1], privacy, at)
    elif cmd == 'publish-next':
        publish_next()
    elif cmd == 'thumb':
        set_thumb(sys.argv[2], sys.argv[3])
    elif cmd == 'localize':
        localize(sys.argv[2], sys.argv[3])
