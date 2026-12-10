# SafeToon — формат сценария (safetoon/episodes/*.yaml)

Серия = YAML-файл. Движок `safetoon/engine.py` сам считает время, подходы, шаги, звуки, камеру и проверяет каждый кадр.
Образцы: `E01-manual-lifting.yaml`, `E02-ppe.yaml`.

```yaml
id: E03-Topic                      # имя файлов: out/SafeToon-E03-Topic-EN.mp4
text:                              # все надписи серии, 3 языка (общие — safetoon/text.yaml)
  title: {en: "...", ru: "...", az: "..."}     # значения с , ? : — в кавычках!
youtube: {title: {en,ru,az}, description: {en,ru,az}, tags: [...]}
scenes:
  - {type: title, dur: 3.5, text: title, number: 3, cast: [ali, sam]}
  - name: wrong                    # сцена на площадке (type: site по умолчанию)
    chip: wrong | right | info     # плашка сверху; info + chip_text: ключ
    items:                         # предметы, x — в пикселях кадра 1920 (земля y=900)
      box1: {kind: box, x: 1000}
      bench: {kind: bench, x0: 1400}          # верстак шириной 240
      cart: {kind: trolley, gx: 260}          # ручка тележки в x=260, едет вправо
      c1: {kind: cone, x: 1500}
      rack: {kind: rack, x0: 380, x1: 620}    # стенд СИЗ; крючки x0+40, +70, +70
      hat1: {kind: helmet, x: 420}            # gloves, glasses — так же
      scaff: {kind: scaffold, x0: 900, x1: 1300}
    actors:
      sam: {x: 240, ppe: none, do: [walk 900, lift box1 bad !lift]}
    freeze: lift.end               # стоп-кадр + красный фон + крест (для wrong)
    captions: [[lift.end+0.5, key]]          # [время, ключ текста, (конец)]
    checks: [[lift+2.6, key1], [lift+3.9, key2]]   # пункты с галочками
    camera: {lead: 160, zoom: 1.3}           # необязательно
  - {type: outro, dur: 3.5, text: slogan, cast: [sam, ali]}
```

## Действия героя (`do:`), выполняются по очереди
| Команда | Что делает |
|---|---|
| `walk X` | идёт к x (шаги без скольжения) |
| `lift ITEM` / `lift ITEM bad` | сам подходит; правильно (присед) / неправильно (прямые ноги, боль) |
| `put ITEM BENCH` / `put ITEM ground X` | несёт и ставит на верстак / на землю (присед) |
| `push CART X` | подходит к ручке, толкает тележку до X, отпускает |
| `put_on ITEM` | подходит к стенду, берёт и надевает (helmet, gloves, glasses) |
| `take ITEM`, `wear ITEM` | то же по шагам |
| `bonk` | на голову падает болт: в каске — «дзынь», без каски — звёздочки |
| `wave [с]`, `thumbs`, `point`, `talk [с]`, `wait [с]` | жесты, речь (рот), пауза |
| `mood M`, `turn` | настроение (happy, focus, shock, pain, dizzy, joy), развернуться |

- `!имя` — метка начала действия; `имя.end` — конец; во времени можно `имя+0.5`.
- `@5.0 walk 900` — начать не раньше 5.0 с.
- Герои: ali, sam, leyla, boss, rauf. `ppe: none` — без каски и перчаток.

## Команды
```
python safetoon/engine.py safetoon/episodes/E03.yaml qa          # проверка всех кадров (~20 с)
python safetoon/engine.py safetoon/episodes/E03.yaml sheet       # один лист кадров out/E03-sheet.png
python safetoon/engine.py safetoon/episodes/E03.yaml render en,ru,az
python safetoon/youtube.py upload safetoon/episodes/E03.yaml en
python safetoon/youtube.py publish-next                          # следующая серия из channel.yaml
```
Новое действие или предмет — дописать в engine.py (a_*) и world.py, затем qa на всех сериях.
