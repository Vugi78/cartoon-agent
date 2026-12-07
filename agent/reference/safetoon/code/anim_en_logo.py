import math
from anim import text, text_w, icon, YEL, WHT
def logo2(ctx, x, y, s, t, a=1.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    w1 = text_w(ctx, 'Safe', 150, 'black'); w2 = text_w(ctx, 'Toon', 150, 'black')
    tot = 150 + w1 + w2; x0 = -tot / 2
    ctx.save(); ctx.translate(x0 + 62, -14); ctx.rotate(-0.12 + 0.05 * math.sin(t * 2)); icon(ctx, 'helmet', 0, 0, 1.25, YEL); ctx.restore()
    text(ctx, 'Safe', x0 + 150, 0, 150, YEL, 'black', 'l', a)
    text(ctx, 'Toon', x0 + 150 + w1, 0, 150, WHT, 'black', 'l', a)
    ctx.restore()
