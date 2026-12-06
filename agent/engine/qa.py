"""Покадровая проверка качества. Любая ошибка — сцена переделывается до показа человеку."""


class QA:
    def __init__(self, ground_y, light_dir):
        self.ground_y, self.light_dir = ground_y, light_dir
        self.errors, self.signatures, self.frames = [], {}, 0

    def err(self, frame, msg):
        self.errors.append((frame, msg))

    def check(self, frame, infos, crop, light):
        self.frames += 1
        x0, y0, x1, y1 = crop
        for inf in infos:
            n = inf['name']
            if inf['feet_y'] < self.ground_y - 40:                                         # опора
                self.err(frame, f'{n}: висит в воздухе')
            if not inf['reach_ok']:                                                        # рука достаёт до предмета
                self.err(frame, f'{n}: рука не дотягивается до предмета')
            if inf.get('elbow_ok') is False:                                              # анатомия рук
                self.err(frame, f'{n}: локоть согнут в обратную сторону')
            sig = self.signatures.setdefault(n, inf['signature'])                          # одежда не меняется
            if sig != inf['signature']:
                self.err(frame, f'{n}: изменилась внешность/одежда')
            bx0, by0, bx1, by1 = inf['head_bbox']                                          # голова не обрезана
            inside = bx0 >= x0 and bx1 <= x1 and by0 >= y0 and by1 <= y1
            outside = bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1
            if not inside and not outside and not inf.get('walking') and not inf.get('background'):   # вход/выход из кадра шагом допустим
                self.err(frame, f'{n}: голова обрезана краем кадра')
        for owner, dx in light.cast_log:                                                   # тени в одну сторону
            if dx * self.light_dir < 0:
                self.err(frame, f'тень «{owner}» падает не в ту сторону')
        light.cast_log.clear()

    def report(self):
        if not self.errors:
            return f'QA: {self.frames} кадров проверено, ошибок нет'
        uniq = {}
        for f, m in self.errors:
            uniq.setdefault(m, []).append(f)
        lines = [f'QA: найдено {len(self.errors)} ошибок']
        for m, fs in uniq.items():
            lines.append(f'  - {m}: кадры {fs[0]}–{fs[-1]} ({len(fs)} шт.)')
        return '\n'.join(lines)
