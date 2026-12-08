"""Камера: планы, плавный наезд, параллакс между дальним и ближним слоями."""
from PIL import Image


class Shot:
    def __init__(self, cx, cy, zoom, W, H):
        self.cx, self.cy, self.zoom, self.W, self.H = cx, cy, zoom, W, H

    def crop_box(self):
        w = self.W / self.zoom; h = self.H / self.zoom
        x0 = min(max(0, self.cx - w / 2), self.W - w); y0 = min(max(0, self.cy - h / 2), self.H - h)
        return (x0, y0, x0 + w, y0 + h)

    def render(self, canvas, out_size):
        return canvas.resize(out_size, Image.LANCZOS, box=self.crop_box())


def compose_far(far, shot, factor, base=1.08):
    """Дальний слой двигается медленнее: его эффективный зум меньше зума камеры."""
    eff = base * (1 + (shot.zoom - 1) * factor)
    pre = max(1.0, eff / shot.zoom)
    W, H = far.size
    w, h = W / pre, H / pre
    x0 = shot.cx - (shot.cx - 0) / pre; y0 = shot.cy - shot.cy / pre
    x0 = min(max(0, x0), W - w); y0 = min(max(0, y0), H - h)
    return far.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h))
