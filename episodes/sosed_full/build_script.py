"""Собирает episodes/sosed_full/script.json: кадры (фон, герои) + реплики из lines.py по номерам."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lines import SCENES

L = [l for _, _, _, ls in SCENES for l in ls]          # все реплики по порядку, 1..153
H1 = ["house_b_03", "house_a_01", "house_b_05"]         # улица у дома Халимы
H2 = ["house_a_06", "house_b_02", "house_a_02"]         # улица у дома Тимура
H3 = ["house_b_04", "house_a_07", "house_b_06"]         # дорога с рынка
T1 = ["tree_a_07", "tree_b_05"]
YARD = "interiors/courtyard.jpg"; KITCHEN = "interiors/kitchen.jpg"; BED = "interiors/bedroom.jpg"; ROOM = "interiors/poor_room.jpg"
K, M, Y, T = 0.66, 0.74, 0.66, 0.68                     # рост детей относительно взрослого

# (id, первая, последняя реплика, параметры кадра)
SHOTS = [
 ("title", 1, 1, dict(type="title", sky="sunny")),
 ("yard_morning", 2, 8, dict(bg=YARD, light="day", amb="birds", actors=[["amina", 0.14, 0.92, "right"], ["maryam", 0.50, M, "right"],
      ["yusuf", 0.59, Y, "right"], ["halima", 0.72, 0.88, "left"]])),
 ("yard_gift", 9, 10, dict(bg=YARD, light="day", amb="birds", actors=[["maryam", 0.50, M, "right"], ["yusuf", 0.59, Y, "right"],
      ["mahmud", 0.70, 1.0, "left"], ["halima", 0.14, 0.88, "right"]])),
 ("yard_rights", 11, 14, dict(bg=YARD, light="day", amb="birds", actors=[["amina", 0.14, 0.92, "right"], ["maryam", 0.50, M, "right"],
      ["yusuf", 0.59, Y, "right"], ["mahmud", 0.70, 1.0, "left"]])),
 ("street_plan", 15, 23, dict(type="exterior", sky="sunny", light="day", amb="birds", houses=H1, trees=T1,
      actors=[["timur", 0.40, T, "left"], ["yusuf", 0.04, Y, "right", {"walk": [0.28, 0.3, 3.0]}]])),
 ("street_fort", 24, 26, dict(type="exterior", sky="sunny", light="day", amb="birds", houses=H1, trees=T1, stone={"x": 0.50},
      actors=[["timur", 0.36, T, "right"], ["yusuf", 0.25, Y, "right"]])),
 ("street_halima", 27, 34, dict(type="exterior", sky="sunny", light="day", amb="wind", houses=H1, trees=T1, stone={"x": 0.50},
      actors=[["timur", 0.36, T, "right"], ["yusuf", 0.25, Y, "right"], ["halima", 1.10, 0.88, "left", {"walk": [0.68, 1.0, 6.0]}]])),
 ("street_alone", 35, 37, dict(type="exterior", sky="sunny", light="day", amb="wind", houses=H1, trees=T1, stone={"x": 0.50},
      actors=[["halima", 0.68, 0.88, "left"], ["timur", 0.36, T, "left", {"walk": [-0.15, 1.0, 4.0]}], ["yusuf", 0.25, Y, "left", {"walk": [-0.25, 1.2, 4.2]}]])),
 ("street_maryam", 38, 41, dict(type="exterior", sky="sunny", light="day", amb="wind", houses=H1, trees=T1, stone={"x": 0.50},
      actors=[["halima", 0.68, 0.88, "left"], ["maryam", -0.10, M, "right", {"walk": [0.34, 0.5, 4.5]}]])),
 ("street_father", 42, 46, dict(type="exterior", sky="sunny", light="day", amb="birds", houses=H1, trees=T1,
      actors=[["halima", 0.62, 0.88, "left"], ["ahmad", 0.40, 1.0, "right"], ["maryam", 0.24, M, "right"]])),
 ("kitchen_talk", 47, 52, dict(bg=KITCHEN, light="day", amb="fire", actors=[["amina", 0.85, 0.92, "left"], ["maryam", 0.30, M, "right"]])),
 ("kitchen_dinner", 53, 59, dict(bg=KITCHEN, light="evening", amb="fire", actors=[["ahmad", 0.86, 1.0, "left"], ["amina", 0.12, 0.92, "right"],
      ["yusuf", 0.30, Y, "right"], ["maryam", 0.42, M, "right"]])),
 ("bedroom_night", 60, 69, dict(bg=BED, light="night_lamp", amb="crickets", actors=[["yusuf", 0.36, Y, "right"], ["maryam", 0.62, M, "left"]])),
 ("yard_dawn", 70, 78, dict(bg=YARD, light="dawn", amb="birds", actors=[["mahmud", 0.62, 1.0, "left"], ["yusuf", 0.42, Y, "right"]])),
 ("hadith_6014", 79, 81, dict(type="quote", sky="sunset", amb="wind", head="Хадис · Сахих аль-Бухари, 6014",
      text=["«Джибриль так часто наставлял меня о соседе,", "что я подумал: он сделает его наследником»."])),
 ("hadith_6016", 82, 84, dict(type="quote", sky="sunset", amb="wind", head="Хадис · Сахих аль-Бухари, 6016",
      text=["«Клянусь Аллахом, не уверует…»", "— Кто, о Посланник Аллаха?", "«Тот, чей сосед не в безопасности от его зла»."])),
 ("hadith_6018", 85, 88, dict(type="quote", sky="sunset", amb="wind", head="Хадис · Сахих аль-Бухари, 6018",
      text=["«Кто верует в Аллаха и в Последний день,", "пусть не причиняет вреда соседу,", "пусть оказывает почёт гостю", "и пусть говорит благое или молчит»."])),
 ("yard_fix", 89, 98, dict(bg=YARD, light="day", amb="birds", actors=[["mahmud", 0.62, 1.0, "left"], ["yusuf", 0.42, Y, "right"], ["maryam", 0.30, M, "right"]])),
 ("yard_father", 99, 104, dict(bg=YARD, light="day", amb="birds", actors=[["ahmad", 0.62, 1.0, "left"], ["yusuf", 0.42, Y, "right"]])),
 ("street_timur", 105, 117, dict(type="exterior", sky="sunny", light="day", amb="birds", houses=H2, trees=["tree_b_01", "tree_b_08"],
      actors=[["timur", 0.62, T, "left"], ["yusuf", 0.10, Y, "right", {"walk": [0.44, 0.5, 4.0]}], ["hasan", 0.82, 1.0, "left"]])),
 ("street_sorry", 118, 129, dict(type="exterior", sky="cloudy", light="day", amb="birds", houses=H1, trees=T1,
      actors=[["halima", 0.70, 0.88, "left"], ["maryam", 0.50, M, "right"], ["yusuf", 0.38, Y, "right"], ["timur", 0.26, T, "right"]])),
 ("halima_room", 130, 136, dict(bg=ROOM, light="day", amb="birds", actors=[["halima", 0.48, 0.88, "left"], ["maryam", 0.34, M, "right"],
      ["yusuf", 0.22, Y, "right"], ["timur", 0.10, T, "right"]])),
 ("street_market", 137, 143, dict(type="exterior", sky="sunny", light="day", amb="birds", houses=H3, trees=["tree_a_04", "tree_b_05"],
      actors=[["yusuf", 0.30, Y, "right"], ["timur", 0.42, T, "right"], ["amir", 1.10, 0.64, "left", {"walk": [0.66, 2.0, 7.0]}]])),
 ("yard_sunset", 144, 148, dict(bg=YARD, light="evening", amb="crickets", actors=[["amina", 0.14, 0.92, "right"], ["maryam", 0.50, M, "right"],
      ["yusuf", 0.59, Y, "right"], ["mahmud", 0.70, 1.0, "left"]])),
 ("yard_sunset2", 149, 151, dict(bg=YARD, light="evening", amb="crickets", actors=[["ahmad", 0.14, 1.0, "right"], ["maryam", 0.50, M, "right"],
      ["yusuf", 0.59, Y, "right"], ["mahmud", 0.70, 1.0, "left"]])),
 ("end", 152, 153, dict(type="quote", sky="sunset", amb="wind", head="Чему учит история",
      text=["Не обижай соседа ни делом, ни словом.", "Ошибся — признайся и исправь.", "Говори благое или молчи."])),
]

shots = []
assert sum(b - a + 1 for _, a, b, _ in SHOTS) == len(L), 'реплики должны покрываться ровно один раз'
for sid, a, b, p in SHOTS:
    sh = dict(id=sid, **p); sh['lines'] = [list(L[i - 1]) for i in range(a, b + 1)]; sh['line_no'] = list(range(a, b + 1))
    shots.append(sh)
J = dict(title="Добрый сосед", subtitle="Мультфильм по хадисам", source="Сахих аль-Бухари, 6014–6018",
         voice="family", approved=True, shots=shots)
json.dump(J, open(os.path.join(os.path.dirname(__file__), 'script.json'), 'w'), ensure_ascii=False, indent=1)
print(len(shots), 'кадров,', len(L), 'реплик')
