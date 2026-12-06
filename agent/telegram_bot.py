"""Бот озвучки (@muslim_cartoon_voice_bot). Запускается сервером каждые ~10 минут.
- когда бота добавили в группу семьи — запоминает группу и присылает пробные реплики;
- присылает реплики из episodes/<id>/lines.json, у каждой — кто читает и как;
- голосовой ответ на реплику (через «Ответить») сохраняет в episodes/<id>/voice/<line>.ogg.
Состояние — episodes/telegram_state.json. Токен — только из TELEGRAM_BOT_TOKEN, не печатается."""
import json, os, sys, urllib.request, urllib.parse

TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
API = f'https://api.telegram.org/bot{TOKEN}'
ROOT = os.path.join(os.path.dirname(__file__), '..', 'episodes')
STATE = os.path.join(ROOT, 'telegram_state.json')
ROLE_ICON = {'Отец': '👨', 'Рассказчик': '📖', 'Мама': '👩', 'Марьям': '👧', 'Юсуф': '👦', 'Дедушка': '👴'}


def call(method, **params):
    data = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()}).encode()
    with urllib.request.urlopen(urllib.request.Request(f'{API}/{method}', data=data), timeout=60) as r:
        res = json.load(r)
    if not res.get('ok'):
        raise RuntimeError(f'{method}: {res.get("description")}')
    return res['result']


def load():
    return json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {'offset': 0, 'chat_id': None, 'sent': {}}


def save(st):
    os.makedirs(ROOT, exist_ok=True)
    json.dump(st, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def send_lines(st, ep):
    """Отправить в группу ещё не отправленные реплики серии ep."""
    path = os.path.join(ROOT, ep, 'lines.json')
    if not (st['chat_id'] and os.path.exists(path)):
        return 0
    lines = json.load(open(path, encoding='utf-8')); n = 0
    done = set(st['sent'].values())
    for ln in lines:
        key = f'{ep}/{ln["id"]}'
        if key in done:
            continue
        icon = ROLE_ICON.get(ln['who'], '🎙')
        how = f'\n<i>Как читать: {ln["how"]}</i>' if ln.get('how') else ''
        msg = call('sendMessage', chat_id=st['chat_id'], parse_mode='HTML',
                   text=f'{icon} <b>{ln["who"]}</b> · реплика {ln["id"]}\n\n«{ln["text"]}»{how}\n\n↩️ Ответьте на это сообщение голосовым.')
        st['sent'][str(msg['message_id'])] = key; n += 1
    return n


def save_voice(st, m):
    key = st['sent'].get(str(m['reply_to_message']['message_id']))
    if not key:
        return False
    media = m.get('voice') or m.get('audio')
    f = call('getFile', file_id=media['file_id'])
    ep, line = key.split('/')
    out = os.path.join(ROOT, ep, 'voice'); os.makedirs(out, exist_ok=True)
    ext = os.path.splitext(f['file_path'])[1] or '.ogg'
    urllib.request.urlretrieve(f'https://api.telegram.org/file/bot{TOKEN}/{f["file_path"]}', os.path.join(out, f'{line}{ext}'))
    call('sendMessage', chat_id=m['chat']['id'], reply_to_message_id=m['message_id'], text=f'✅ Принято: реплика {line}. Спасибо!')
    return True


def poll():
    if not TOKEN:
        print('нет TELEGRAM_BOT_TOKEN'); return
    st = load(); got = 0
    for u in call('getUpdates', offset=st['offset'], timeout=0, allowed_updates=['message', 'my_chat_member']):
        st['offset'] = u['update_id'] + 1
        mcm = u.get('my_chat_member')
        if mcm and mcm['new_chat_member']['status'] in ('member', 'administrator') and mcm['chat']['type'] in ('group', 'supergroup'):
            st['chat_id'] = mcm['chat']['id']
            call('sendMessage', chat_id=st['chat_id'], text='Ассаляму алейкум! Я бот озвучки мультфильмов. Буду присылать реплики — '
                 'отвечайте на них голосовыми через «Ответить». Начнём с пробы 👇')
            continue
        m = u.get('message') or {}
        if m.get('migrate_to_chat_id'):
            st['chat_id'] = m['migrate_to_chat_id']; continue
        if m.get('chat', {}).get('type') in ('group', 'supergroup') and not st['chat_id']:
            st['chat_id'] = m['chat']['id']
        if m.get('reply_to_message') and (m.get('voice') or m.get('audio')):
            got += save_voice(st, m)
    sent = sum(send_lines(st, ep) for ep in sorted(os.listdir(ROOT)) if os.path.isdir(os.path.join(ROOT, ep)))
    save(st)
    print(f'группа: {"есть" if st["chat_id"] else "ещё нет"}, записей получено: {got}, реплик отправлено: {sent}')


if __name__ == '__main__':
    poll()
