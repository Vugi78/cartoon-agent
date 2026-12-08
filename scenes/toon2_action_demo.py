"""Пробный мультик toon2 без звука, ~30 с, много действия. python3 scenes/toon2_action_demo.py out.mp4 [--qa]"""
import sys
sys.path.insert(0, 'agent')
from toon2.director import Director

S = {
 "scene": {
  "sky": "sunny",
  "houses": [
   "house_a_01",
   "mosque_02",
   "house_b_03",
   "shop_02"
  ],
  "trees": [
   "tree_b_04"
  ],
  "seed": 11
 },
 "cast": {
  "yusuf": {
   "x": -0.06,
   "lane": 0
  },
  "maryam": {
   "x": -0.12,
   "lane": 1
  },
  "ali": {
   "x": 1.08,
   "face": -1,
   "lane": 1
  },
  "ahmad": {
   "x": 0.94,
   "face": -1,
   "lane": 0
  },
  "halima": {
   "x": 1.15,
   "face": -1,
   "lane": 1
  },
  "safiya": {
   "x": -0.2,
   "lane": 0
  }
 },
 "props": {
  "stone": {
   "kind": "stone",
   "x": 0.38,
   "size": 0.62,
   "for": "yusuf",
   "lane": 0
  },
  "basket": {
   "kind": "basket",
   "x": 0.1,
   "size": 0.18,
   "for": "maryam",
   "lane": 1
  },
  "box": {
   "kind": "box",
   "x": 0.64,
   "size": 0.25,
   "for": "ahmad",
   "lane": 0
  },
  "tree": {
   "kind": "fruit_tree",
   "x": 0.7,
   "sprite": "tree_a_05",
   "h": 0.5
  }
 },
 "beats": [
  {
   "who": "yusuf",
   "do": "run_to",
   "x": 0.2
  },
  {
   "who": "maryam",
   "do": "skip_to",
   "x": 0.08,
   "with": 0
  },
  {
   "who": "ali",
   "do": "run_to",
   "x": 0.58,
   "with": 0
  },
  {
   "who": "yusuf",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "ali",
   "do": "jump",
   "dur": 1.1,
   "with": 3
  },
  {
   "who": "yusuf",
   "do": "push",
   "obj": "stone",
   "to": 0.48
  },
  {
   "who": "maryam",
   "do": "take",
   "obj": "basket",
   "with": 5
  },
  {
   "who": "ahmad",
   "do": "pull",
   "obj": "box",
   "to": 0.72,
   "rope": 0.35,
   "at": 2.0
  },
  {
   "who": "ali",
   "do": "pick_fruit",
   "tree": "tree"
  },
  {
   "who": "halima",
   "do": "elderly_to",
   "x": 0.78,
   "at": 6.0
  },
  {
   "who": "safiya",
   "do": "run_to",
   "x": 0.03,
   "at": 9.0
  },
  {
   "who": "maryam",
   "do": "give",
   "obj": "basket",
   "to": "yusuf"
  },
  {
   "who": "ali",
   "do": "wave",
   "dur": 2.0
  },
  {
   "who": "safiya",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "ahmad",
   "do": "salam_hand",
   "dur": 2.0
  },
  {
   "who": "halima",
   "do": "salam_hand",
   "dur": 2.0,
   "with": 14
  },
  {
   "who": "safiya",
   "do": "skip_to",
   "x": 0.22
  },
  {
   "who": "ali",
   "do": "run_to",
   "x": 0.42
  },
  {
   "who": "ali",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "safiya",
   "do": "jump",
   "dur": 1.1,
   "with": 18
  },
  {
   "who": "yusuf",
   "do": "put",
   "obj": "basket",
   "x": 0.3
  },
  {
   "who": "yusuf",
   "do": "skip_to",
   "x": 0.36
  },
  {
   "who": "maryam",
   "do": "clap",
   "dur": 3.0
  },
  {
   "who": "safiya",
   "do": "laugh",
   "dur": 2.0
  },
  {
   "who": "ali",
   "do": "wave",
   "dur": 2.0
  },
  {
   "who": "yusuf",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "yusuf",
   "do": "turn",
   "view": "front",
   "dur": 0.6
  },
  {
   "who": "yusuf",
   "do": "wave",
   "dur": 2.0
  },
  {
   "who": "yusuf",
   "do": "turn",
   "view": "side",
   "face": 1,
   "dur": 0.6
  },
  {
   "who": "yusuf",
   "do": "run_to",
   "x": 0.62
  },
  {
   "who": "maryam",
   "do": "hold_hands_to",
   "with_actor": "safiya",
   "x": 0.2,
   "at": 14.5
  },
  {
   "who": "ali",
   "do": "skip_to",
   "x": 0.56,
   "at": 14.0
  },
  {
   "who": "halima",
   "do": "elderly_to",
   "x": 1.15,
   "at": 12.5
  },
  {
   "who": "ahmad",
   "do": "take",
   "obj": "box",
   "at": 13.0
  },
  {
   "who": "ahmad",
   "do": "walk_to",
   "x": 0.95
  },
  {
   "who": "yusuf",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "ali",
   "do": "jump",
   "dur": 1.1
  },
  {
   "who": "safiya",
   "do": "jump",
   "dur": 1.1,
   "at": 19.5
  },
  {
   "who": "maryam",
   "do": "jump",
   "dur": 1.1,
   "at": 19.5
  },
  {
   "who": "yusuf",
   "do": "wave",
   "dur": 2.5
  },
  {
   "who": "ali",
   "do": "wave",
   "dur": 2.5
  },
  {
   "who": "safiya",
   "do": "clap",
   "dur": 3.0
  },
  {
   "who": "maryam",
   "do": "clap",
   "dur": 3.0
  },
  {
   "who": "ahmad",
   "do": "put",
   "obj": "box",
   "x": 0.9
  },
  {
   "who": "ahmad",
   "do": "salam_hand",
   "dur": 2.0
  },
  {
   "who": "yusuf",
   "do": "laugh",
   "dur": 2.5
  },
  {
   "who": "ali",
   "do": "clap",
   "dur": 2.5
  },
  {
   "who": "safiya",
   "do": "wave",
   "dur": 2.5
  },
  {
   "who": "maryam",
   "do": "wave",
   "dur": 2.5
  },
  {
   "who": "yusuf",
   "do": "wait",
   "dur": 2.0
  }
 ]
}

if __name__ == '__main__':
    d = Director(S); errs = d.run_qa()
    print('длительность', round(d.duration, 1), 'с; ошибок', len(errs)); [print(' ', e) for e in errs[:15]]
    if errs or '--qa' in sys.argv: sys.exit(1 if errs else 0)
    print('рендер…'); e2 = d.render(sys.argv[1] if len(sys.argv) > 1 else '/tmp/action.mp4'); print('готово, ошибок при рендере', len(e2))
