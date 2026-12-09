"""План полной библиотеки (анализ 08.12): что нужно каждому герою, чтобы любое действие выглядело правильно.
Один раз дорисовать недостающее — дальше мультфильмы собираются без Leonardo.

Запуск: python3 agent/art/library_plan.py          — отчёт: что есть, чего не хватает
        python3 agent/art/library_plan.py --queue  — JSON-очередь заказов только по недостающему
Правило: в каждом новом листе панель 1 — герой стоит прямо (масштаб и уровень ног берутся с неё).
"""
import json, os, sys

LIB = 'agent/assets/clay/libg'
HEROES = ['ahmad', 'amina', 'halima', 'mahmud', 'maryam', 'timur', 'yusuf']
KIDS = ['yusuf', 'maryam', 'timur']
WOMEN = ['amina', 'maryam', 'halima']

DESC = {'yusuf': 'Yusuf, Muslim boy, white kufi cap, long blue shirt, dark trousers, white shoes.',
        'maryam': 'Maryam, Muslim girl, white hijab, long pink dress, light shoes.',
        'amina': 'Amina, Muslim mother, cream hijab, long grey-beige dress.',
        'ahmad': 'Ahmad, Muslim father, short black beard, white kufi cap, long white thobe, brown sandals.',
        'mahmud': 'Mahmud, Muslim grandfather, round white beard, white kufi cap, long grey robe, brown sandals.',
        'halima': 'Halima, elderly Muslim grandmother neighbor, beige hijab, long brown-grey dress.',
        'timur': 'Timur, boy, short dark messy hair, red long-sleeve shirt, dark trousers, black shoes.'}

SH = ("Character pose sheet, ONE image, 16:9, 10 numbered panels in a 5x2 grid separated by thin white lines, plain flat solid "
      "bright chroma-key green background (#00B140) in every panel, evenly lit, no shadows, no text except panel numbers 1-10. "
      "Claymation plasticine 3D style exactly like the reference image: EXACTLY the same character as in the reference image, "
      "same face, same proportions, same clothes and colors in every panel. ONE character per panel, full body, feet fully visible, "
      "side view facing RIGHT unless said otherwise, character large in each panel. Character: ")

# лист: (для кого, что даёт движку, позы 1..10)
SHEETS = {
 'M': ('all', 'бег по кадрам, идёт к камере и от камеры (вход/выход вглубь)',
       "1 standing straight side view; 2-7 fast RUNNING cycle side view (NOT walking): body leaning forward, knees high, elbows bent, in phases 3 and 6 BOTH feet are off the ground; "
       "8 walking TOWARD the camera, front view, left leg forward; 9 walking toward the camera, front view, right leg forward; 10 walking AWAY from the camera, back view."),
 'SIT': ('all', 'правильно садится и встаёт, сидит на полу/коленях/табурете, ест, снимает обувь, спит',
       "1 standing straight; 2 starting to sit down, knees bending, hand reaching down; 3 half squat lowering to the floor; 4 sitting cross-legged on the floor, back straight; "
       "5 sitting kneeling on the heels; 6 sitting on a low wooden stool, both feet flat on the floor; 7 getting up from the floor, one knee up, hand on the knee; "
       "8 sitting on the floor eating bread with the RIGHT hand; 9 taking off one shoe, standing on one leg, holding the shoe; 10 lying asleep on the RIGHT side, hand under the cheek."),
 'PP': ('all', 'толкать и тянуть в движении (цикл шагов), поднять и опустить тяжёлое правильно',
       "1 standing straight; 2-5 PUSHING a wooden handcart: the cart is IN FRONT of the character on the RIGHT side, the character walks BEHIND it to the right, body leaning forward, both hands on the cart handles, four step phases; "
       "6-8 PULLING a rope: the rope goes to the LEFT edge, the character FACES LEFT toward the load and steps backward, body leaning back, knees bent, both hands on the rope, three phases; "
       "9 lifting a heavy box from the floor with bent knees and straight back; 10 putting the heavy box down with bent knees."),
 'WU': ('all', 'омовение (вуду) по порядку',
       "Islamic ablution (wudu) at a small water tap, BAREFOOT: 1 standing straight, sleeves rolled up; 2 washing both hands under the tap; 3 rinsing the mouth with water from the right hand; "
       "4 rinsing the nose, water in the right palm; 5 washing the face with both hands; 6 washing the right arm up to the elbow; 7 washing the left arm up to the elbow; "
       "8 wiping over the head with wet hands; 9 wiping the ears with the fingers; 10 washing the right foot, foot raised to the tap."),
 'G': ('all', 'приветствие, жесты, общение',
       "1 standing straight; 2 greeting with the RIGHT hand on the heart, slight bow; 3 reaching the right hand forward for a handshake; 4 waving hello with the right hand; "
       "5 pointing forward with the right index finger; 6 raising the right hand to ask a question; 7 shrugging, palms up; 8 arms open for a hug; "
       "9 comforting gesture, hand forward at shoulder height as if on someone's shoulder; 10 standing with the BACK to the camera, listening."),
 'PL': ('kids', 'детские игры и помощь',
       "1 standing straight; 2 kicking a ball; 3 throwing a ball; 4 catching a ball with both hands; 5 jumping with joy, both feet off the ground; "
       "6 bending down to pick up a fallen apple; 7 watering a plant with a small watering can; 8 feeding a small cat, crouching; "
       "9 carrying a pile of books in both arms; 10 sweeping the floor with a broom."),
}

# где Leonardo уже рисовал «женскую» одежду: подсказка, чтобы при вуду платок не снимался
EXTRA = {'WU': {h: ' She keeps her hijab on all the time; wiping is done over the hijab; the dress stays long.' for h in WOMEN}}

BG_PRE = ("Empty background plate for a claymation plasticine stop-motion children's film, 16:9, same plasticine miniature style as the reference image. "
          "NO people, NO animals, NO characters, NO figures, NO crosses, no text, no letters, no signs. Camera at child eye level, straight-on view, "
          "wide flat open walkable floor across the whole lower third, free of objects. Old Middle-Eastern town. ")
BACKGROUNDS = {
 'kitchen_day': 'Day. Cosy clay house kitchen: clay oven, shelves with pots and jars, a low wooden table at the side, window with daylight.',
 'classroom_inside': 'Day. Simple traditional classroom: low wooden desks along the back wall, a blackboard with nothing written, window with daylight.',
 'shop_inside': 'Day. Inside a small shop: wooden counter at the back, shelves with jars, sacks of grain and baskets of fruit along the walls.',
 'bedroom_day': 'Day. Simple bedroom: a low bed with a blanket at the back wall, a small rug, a window with sunlight.',
 'sick_room': 'Day. Calm room of a sick person: a bed with a pillow and blanket at the back right, a small table with a cup of water and a bowl, soft light from a window.',
 'library_room': 'Day. Quiet reading room: wooden shelves with closed books, a low reading stand, floor cushions.',
 'mosque_inside2': 'Day. Inside a small mosque: arched mihrab niche in the back wall, a small wooden minbar with steps at the side, green prayer carpet with rows, hanging lamps. No writing.',
 'animal_pen': 'Day. Farmyard with a low wooden fence, a hay pile, a water trough, a small shed, sandy ground. No animals.',
 'street_rain': 'Rainy day, grey clouds, wet shiny cobblestone street with small puddles, houses with closed shutters.',
 'garden_well': 'Day. Green garden with a stone well at the right side, fruit trees, grass ground, flowers.',
}
PROPS_HOME = ("Plasticine claymation props sheet, same style as reference, 10 separate objects in a 5x2 grid separated by thin white lines, each whole, side view, "
              "on flat pure bright green chroma key background (#00FF00), no shadows, NO people, no text, no numbers. Objects: 1 low round wooden table; 2 floor cushion; "
              "3 copper water jug; 4 plate of dates; 5 bowl of soup; 6 wooden book stand with a closed book; 7 broom; 8 low bed with blanket; 9 cat sitting; 10 basket of bread")


def have(hero, sheet):
    return os.path.exists(f'{LIB}/{hero}_{sheet}.jpg')


def missing():
    out = []
    for s, (who, _, _) in SHEETS.items():
        for h in (KIDS if who == 'kids' else HEROES):
            if not have(h, s): out.append(('hero', h, s))
    for b in BACKGROUNDS:
        if not os.path.exists(f'agent/assets/clay/bg/bg_{b}.jpg'): out.append(('bg', None, b))
    if not os.path.exists('agent/assets/clay/bg/bg_props_home.jpg'): out.append(('bg', None, 'props_home'))
    # намаз: у каждого должен быть полный набор босиком (salah_map.map_barefoot)
    sm = json.load(open('agent/assets/clay/salah_map.json'))
    for h in HEROES:
        if h not in sm.get('map_barefoot', {}): out.append(('salah', h, 'P2'))
    return out


def queue():
    q = []
    for kind, h, s in missing():
        if kind == 'hero':
            q.append({'name': f'G_{h}_{s}', 'hero': h, 'prompt': SH + DESC[h] + ' POSES: ' + SHEETS[s][2] + EXTRA.get(s, {}).get(h, '')})
        elif kind == 'bg':
            q.append({'name': f'bg_{s}', 'hero': None, 'prompt': PROPS_HOME if s == 'props_home' else BG_PRE + BACKGROUNDS[s]})
    return q


if __name__ == '__main__':
    if '--queue' in sys.argv: print(json.dumps(queue(), ensure_ascii=False)); sys.exit()
    m = missing()
    print(f'не хватает: {len(m)} листов (~{len(m) * 17} кредитов Leonardo)')
    for k, h, s in m: print(' ', k, h or '', s, '—', SHEETS[s][1] if k == 'hero' else '')
