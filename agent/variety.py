"""Выбор оформления серии: максимально непохожего на последние серии.
Использование: style = choose_style(episode_id) → словарь параметров; история хранится в episodes/history.json."""
import json, os, random
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = yaml.safe_load(open(os.path.join(HERE, 'rules', 'variety.yaml'), encoding='utf-8'))
HIST = os.path.join(HERE, '..', 'episodes', 'history.json')
KEYS = ['time_of_day', 'weather', 'season', 'palette', 'architecture', 'title_card', 'transitions', 'camera_style',
        'background_life', 'props_theme']


def load_history():
    return json.load(open(HIST, encoding='utf-8')) if os.path.exists(HIST) else []


def _distance(a, b):
    d = sum(a[k] != b[k] for k in KEYS)
    d += len(set(a['locations']) ^ set(b['locations'])) / 2
    return d


def choose_style(episode_id, available_locations=None, tries=400):
    opt = RULES['options']; hist = load_history()[-RULES['avoid_repeat_last']:]
    locs = available_locations or opt['locations']
    rnd = random.Random(str(episode_id))
    best, best_score = None, -1
    for _ in range(tries):
        cand = {k: rnd.choice(opt[k]) for k in KEYS}
        cand['locations'] = rnd.sample(locs, k=min(len(locs), rnd.choice([2, 3])))
        cand['seed'] = rnd.randint(1, 10 ** 9)                  # разные детали внутри генераторов
        if not hist:
            return cand
        score = min(_distance(cand, h) for h in hist)
        last_ok = _distance(cand, hist[-1]) >= RULES['min_difference']
        if last_ok and score > best_score:
            best, best_score = cand, score
    return best or cand


def remember(episode_id, style):
    hist = load_history(); hist.append(dict(style, episode=episode_id))
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    json.dump(hist, open(HIST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    for i in range(3):                                          # пример: три серии подряд
        s = choose_style(f'demo-{i}', ['market', 'courtyard']); remember(f'demo-{i}', s)
        print(i, {k: s[k] for k in ('locations', 'time_of_day', 'weather', 'palette', 'title_card', 'camera_style')})
    os.remove(HIST)
