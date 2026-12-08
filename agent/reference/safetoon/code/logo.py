import cairo, math
import anim
from anim import col, rrect, FONTS, YEL, WHT, hx
import explainer as E
from explainer import OUT, otext, P0, thumbs, wave, outlined, draw_char, to_world, sunburst

PI = math.pi

def wordmark(ctx, x, y, size, t=0.6, helmet=True):
    fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(size)
    w1 = ctx.text_extents('Safe').x_advance; w2 = ctx.text_extents('Toon').x_advance; x0 = x - (w1 + w2) / 2
    ol = size * 0.085
    # drop shadow
    ctx.save(); ctx.translate(size * 0.03, size * 0.05)
    otext(ctx, 'Safe', x0, y, size, OUT, align='l', ol=ol); otext(ctx, 'Toon', x0 + w1, y, size, OUT, align='l', ol=ol)
    ctx.restore()
    otext(ctx, 'Safe', x0, y, size, '#FF5A36', align='l', ol=ol); otext(ctx, 'Toon', x0 + w1, y, size, WHT, align='l', ol=ol)
    if helmet:
        s = size / 150
        ctx.save(); ctx.translate(x0 + 70 * s, y - 112 * s); ctx.rotate(-0.28); ctx.scale(s, s)
        ctx.new_path(); ctx.arc(0, 10, 52, PI, 2 * PI); ctx.close_path(); rrect(ctx, -68, 4, 136, 18, 9)
        col(ctx, OUT); ctx.set_line_width(12); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve(); col(ctx, YEL); ctx.fill()
        ctx.new_path(); rrect(ctx, -9, -44, 18, 50, 8); col(ctx, '#E0A800'); ctx.fill()
        col(ctx, WHT, 0.5); ctx.arc(-22, -18, 9, 0, 2 * PI); ctx.fill()
        ctx.restore()
    return w1 + w2

def avatar(path, N=1024):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N); ctx = cairo.Context(surf)
    ctx.save(); ctx.arc(N / 2, N / 2, N / 2, 0, 2 * PI); ctx.clip()
    ctx.scale(N / 1080, N / 1080); ctx.translate(-420, 0)
    sunburst(ctx, 0.5, '#FFC93C', '#FFD866', cx=960, cy=560, n=16)
    p = P0(x=960, y=960, s=2.35, gy=None, mood='happy', look=0)
    thumbs(p); p['ra1'] = 1.2; p['ra2'] = 1.6
    p['la1'] = -0.25
    outlined(ctx, lambda c: draw_char(c, 'ali', p, 0.6), *to_world(p, 0, -150), 600, 9)
    ctx.restore()
    ctx.arc(N / 2, N / 2, N / 2 - 14, 0, 2 * PI); col(ctx, OUT); ctx.set_line_width(28); ctx.stroke()
    surf.write_to_png(path)

def logo_png(path):
    Wd, Hd = 2400, 900
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, Wd, Hd); ctx = cairo.Context(surf)
    wordmark(ctx, Wd / 2, 480, 400)
    otext(ctx, 'SAFETY AT WORK · IN CARTOONS', Wd / 2, 760, 80, YEL, ol=12)
    surf.write_to_png(path)

def banner(path):
    Wd, Hd = 2560, 1440
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, Wd, Hd); ctx = cairo.Context(surf)
    sunburst(ctx, 0.3, '#FFC93C', '#FFD866', cx=Wd / 2, cy=Hd / 2, n=22)
    # hazard stripes top/bottom
    for y in (0, Hd - 60):
        anim.stripes(ctx, 0, y, Wd, 60, sw=60)
    wordmark(ctx, Wd / 2, 650, 230)
    otext(ctx, 'Safety at work — in cartoons', Wd / 2, 820, 70, WHT, ol=11)
    g = 1300
    for nm, x, f, act in (('boss', 300, 1, 'wave'), ('leyla', 560, 1, 'thumb'), ('ali', 2000, -1, 'thumb'), ('rauf', 2260, -1, 'wave')):
        q = P0(x=x, gy=None, s=1.25, y=g - 1.25 * 124, f=f, mood='happy')
        wave(q, 0.3) if act == 'wave' else thumbs(q)
        outlined(ctx, lambda c, q=q, nm=nm: draw_char(c, nm, q, 0.6), *to_world(q, 0, -110), 330 * 1.25 / 0.8, 8)
    surf.write_to_png(path)

if __name__ == '__main__':
    avatar('SafeToon-avatar.png'); logo_png('SafeToon-logo.png'); banner('SafeToon-banner.png')
