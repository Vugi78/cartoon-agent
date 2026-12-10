"""Add an uploaded SafeToon episode to the qhseexpert.com SafeToon section (EPISODES list in index.html).

The site is a GitHub Pages repo (vugarhg-bit/qhseexpert), cloned into ./site (gitignored).
  python safetoon/site.py add safetoon/episodes/E01-manual-lifting.yaml   # uses published.json (en video)
Called automatically by youtube.py after a public upload.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, 'site')
REPO = 'https://github.com/vugarhg-bit/qhseexpert.git'
INDEX = os.path.join(SITE, 'index.html')


def git(*args):
    return subprocess.run(['git', '-C', SITE, '-c', 'user.name=SafeToon agent', '-c', 'user.email=noreply@anthropic.com']
                          + list(args), check=True, capture_output=True, text=True).stdout


def sync():
    if not os.path.isdir(os.path.join(SITE, '.git')):
        subprocess.run(['git', 'clone', '-q', '--depth', '1', REPO, SITE], check=True)
    else:
        git('pull', '-q', '--rebase')


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                         capture_output=True, text=True).stdout.strip()
    s = int(round(float(out or 0)))
    return '%d:%02d' % (s // 60, s % 60)


def js(s):
    return json.dumps(s, ensure_ascii=False)


def add(ep_path, lang='en'):
    sys.path.insert(0, HERE)
    import engine
    import youtube
    ep = engine.Episode(ep_path)
    pub = youtube.published().get('%s-%s' % (ep.id, lang))
    if not pub:
        sys.exit('Серия %s ещё не загружена на YouTube' % ep.id)
    vid = pub['id']
    sync()
    with open(INDEX, encoding='utf-8') as fh:
        html = fh.read()
    if vid in html:
        print('Уже на сайте:', vid)
        return
    num = next((s.cfg.get('number') for s in ep.scenes if s.cfg.get('number')), None)
    no = 'E%02d' % num if num else ep.id.split('-')[0]
    titles = ep.cfg.get('youtube', {}).get('title', {})
    t = {lg: re.sub(r'\s*\|\s*SafeToon\s*$', '', titles.get(lg) or titles.get('en', ep.id)) for lg in ('en', 'az', 'ru')}
    line = ' {no:%s,len:%s,yt:%s,url:%s,t:{en:%s,az:%s,ru:%s}},\n' % (
        js(no), js(duration(engine.out_name(ep, lang))), js(vid), js('https://www.youtube.com/watch?v=' + vid),
        js(t['en']), js(t['az']), js(t['ru']))
    mark = 'const EPISODES = [\n'
    if mark not in html:
        sys.exit('На сайте не найден список EPISODES — разметка изменилась, нужна ручная проверка.')
    html = html.replace(mark, mark + line, 1)
    # the big player shows the newest episode
    html = re.sub(r'(<div class="screen media" id="tplayer" data-yt=")[\w-]{11}("><img src="https://i\.ytimg\.com/vi/)[\w-]{11}',
                  r'\g<1>%s\g<2>%s' % (vid, vid), html, count=1)
    with open(INDEX, 'w', encoding='utf-8', newline='') as fh:
        fh.write(html)
    git('add', 'index.html')
    git('commit', '-q', '-m', 'SafeToon: add %s %s' % (no, t['en']))
    git('push', '-q', 'origin', 'HEAD')
    print('На сайте: %s %s → https://qhseexpert.com/#safetoon' % (no, t['en']))


def missing():
    """List public channel videos that are not in the site's SafeToon list."""
    sys.path.insert(0, HERE)
    import youtube as y
    tok = y.access_token()
    up = json.loads(y.api('https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true', tok).read()
                    )['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    ids, page = [], ''
    while True:
        d = json.loads(y.api('https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50'
                             '&playlistId=%s&pageToken=%s' % (up, page), tok).read())
        ids += [i['contentDetails']['videoId'] for i in d['items']]
        page = d.get('nextPageToken')
        if not page:
            break
    sync()
    with open(INDEX, encoding='utf-8') as fh:
        html = fh.read()
    lost = []
    for k in range(0, len(ids), 50):
        v = json.loads(y.api('https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id=' + ','.join(ids[k:k + 50]),
                             tok).read())['items']
        lost += [(x['id'], x['snippet']['title']) for x in v if x['status']['privacyStatus'] == 'public' and x['id'] not in html]
    for vid, title in lost:
        print('НЕТ НА САЙТЕ: %s  %s' % (vid, title))
    if not lost:
        print('Сайт и канал совпадают.')
    return lost


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'missing':
        missing()
    elif len(sys.argv) >= 3 and sys.argv[1] == 'add':
        add(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'en')
    else:
        print(__doc__)
