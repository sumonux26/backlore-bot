"""Professor Owl drawing kit: easing, text, cards, option buttons, timer, captions and the owl host (cairo, 1080x1920, light Brain-Talk-Show look)."""
import math, random
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
TAU = 2 * math.pi
def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def seg(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def ease(u): u = clamp(u); return u * u * (3 - 2 * u)
def eio(u): u = clamp(u); return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
def eout(u): u = clamp(u); return 1 - (1 - u) ** 3
def ein(u): u = clamp(u); return u ** 3
def back(u): u = clamp(u); c = 1.9; return max(1e-3, 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2)
def lerp(a, b, u): return a + (b - a) * u
def mix(c1, c2, u): return tuple(lerp(a, b, u) for a, b in zip(c1, c2))
def hx(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

INK = (0.231, 0.122, 0.227); GOLD = hx('#FFC94D'); NAVY = hx('#23245A')
GREEN, RED, BLUE, YEL, PINK, PURP = hx('#3DDC84'), hx('#FF5C6C'), hx('#5B8DEF'), hx('#FFC94D'), hx('#FF7FA2'), hx('#9B7BFF')
DKGREEN = hx('#1E9E5A'); SKY = hx('#3D7BFF')
SHAPE_COL = {'circle': BLUE, 'square': YEL, 'triangle': PINK}

def rr_(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def fs(c, fill, lw=8, a=1.0):
    c.set_source_rgba(*fill, a); c.fill_preserve(); c.set_source_rgba(*INK, a); c.set_line_width(lw); c.stroke()
def txt(c, s, x, y, size, col=INK, stroke=None, sw=10, a=1.0, face='Inter Black', anchor='c'):
    c.select_font_face(face); c.set_font_size(size)
    xb, yb, tw, th, xa, ya = c.text_extents(s); ox = {'c': -tw / 2 - xb, 'l': -xb, 'r': -tw - xb}[anchor]
    c.move_to(x + ox, y - yb - th / 2); c.text_path(s)
    if stroke: c.set_source_rgba(*stroke, a); c.set_line_width(sw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
    c.set_source_rgba(*col, a); c.fill(); return tw
def fit(c, s, size, maxw, face='Inter Black'):
    c.select_font_face(face); c.set_font_size(size); w = c.text_extents(s)[2]; return size * min(1, maxw / max(1, w))
def pill(c, s, x, y, size, bg, fg=(1, 1, 1), k=1.0):
    if k <= 0.01: return
    c.save(); c.translate(x, y); sc = back(min(1, k)); c.scale(sc, sc)
    size = fit(c, s, size, 980 - size * 1.1)
    c.select_font_face('Inter Black'); c.set_font_size(size); tw = c.text_extents(s)[2]; pw, ph = tw + size * 1.1, size * 1.7
    rr_(c, -pw / 2, -ph / 2, pw, ph, ph / 2); fs(c, bg, 7); txt(c, s, 0, 0, size, fg); c.restore()
def stamp(c, s, x, y, size, col, k, rot=-0.06):
    if k <= 0: return
    size = fit(c, s, size, 980)
    c.save(); c.translate(x, y); c.rotate(rot); sc = lerp(1.8, 1.0, ein(min(1, k))) if k < 1 else 1.0; c.scale(sc, sc)
    txt(c, s, 0, 0, size, col, stroke=(1, 1, 1), sw=size * 0.14, a=min(1, k * 2)); c.restore()

def shape(c, kind, x, y, r, col, lw=7):
    c.new_path()
    if kind == 'circle': c.arc(x, y, r, 0, TAU)
    elif kind == 'square': rr_(c, x - r * 0.9, y - r * 0.9, r * 1.8, r * 1.8, r * 0.2)
    else: c.move_to(x, y - r); c.line_to(x + r * 1.0, y + r * 0.8); c.line_to(x - r * 1.0, y + r * 0.8); c.close_path()
    fs(c, col, lw)
def dots(c, n, x, y, r):
    for q in range(n):
        dx = (q - (n - 1) / 2) * r * 0.55; c.new_path(); c.arc(x + dx, y + r * 0.12, r * 0.17, 0, TAU); c.set_source_rgba(*INK); c.fill()
def poly(c, cells, x, y, u, col):
    cells = [tuple(p) for p in cells]
    w = max(a for a, b in cells) + 1; h = max(b for a, b in cells) + 1
    for a, b in cells: rr_(c, x + (a - w / 2) * u, y + (b - h / 2) * u, u, u, u * 0.12); fs(c, col, 6)

BGS = [('#FFE9C7', '#FFC59A'), ('#EAF2FF', '#C9DCFF'), ('#FFF6D8', '#FFE1A8'), ('#F0E8FF', '#D6C4FF'), ('#E3FFF0', '#BDEFD5'), ('#FFE8EE', '#FFC9D6'), ('#FFF1D6', '#FFD2B0')]
def background(c, tt, pal, rays=False):
    a, b = pal; g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hx(a)); g.add_color_stop_rgb(1, *hx(b)); c.set_source(g); c.paint()
    if rays:
        c.save(); c.translate(W / 2, 760); c.rotate(tt * 0.25)
        for q in range(16): c.move_to(0, 0); c.arc(0, 0, 1800, q / 16 * TAU, (q + 0.5) / 16 * TAU); c.close_path(); c.set_source_rgba(1, 1, 1, 0.28); c.fill()
        c.restore()
    off = (tt * 18) % 90
    for y in range(-90, H + 90, 90):
        for x in range(0, W + 90, 90): c.new_path(); c.arc(x + ((y // 90) % 2) * 45, y + off, 5, 0, TAU); c.set_source_rgba(1, 1, 1, 0.3); c.fill()
    for q in range(12):
        r_ = random.Random(q * 7 + 1); x = r_.uniform(40, W - 40); sp = r_.uniform(20, 45); y = (r_.uniform(0, H + 200) - tt * sp) % (H + 200) - 100
        c.save(); c.translate(x + 18 * math.sin(tt * 0.8 + q), y); c.rotate(0.3 * math.sin(tt * 0.6 + q))
        txt(c, '?+★'[q % 3], 0, 0, r_.uniform(50, 90), (1, 1, 1), a=0.45); c.restore()

def card(c, tt, t0, y0, h):
    a = seg(tt, t0, t0 + 0.3); c.save(); c.translate(W / 2, y0 + h / 2); sc = back(a); c.scale(sc, sc)
    rr_(c, -480, -h / 2, 960, h, 40); fs(c, (1, 1, 1), 9); c.restore(); return a

def options(c, tt, t0, trev, ci, draw_opt, y0=1050, ch=150):
    rev = seg(tt, trev, trev + 0.3)
    for k in range(4):
        col, row = k % 2, k // 2; x = 80 + col * 480; y = y0 + row * (ch + 24)
        a = seg(tt, t0 + k * 0.06, t0 + 0.22 + k * 0.06); right = k == ci
        if a <= 0: continue
        shk = 0 if right else 9 * math.sin((tt - trev) * 60) * (0 < tt - trev < 0.35)
        c.save(); c.translate(x + 220 + shk, y + ch / 2); sc = back(a) * (1 + 0.05 * rev * right * (0.5 + 0.5 * math.sin(tt * 12))); c.scale(sc, sc)
        fade = 1 - 0.55 * rev * (not right)
        rr_(c, -220, -ch / 2, 440, ch, 30); fs(c, mix((1, 1, 1), GREEN, rev) if right else (1, 1, 1), 8, fade)
        c.new_path(); c.arc(-155, 0, 40, 0, TAU); fs(c, [YEL, BLUE, PINK, PURP][k], 6, fade); txt(c, 'ABCD'[k], -155, 2, 44, (1, 1, 1), a=fade)
        c.push_group(); draw_opt(c, k, 40, 0); c.pop_group_to_source(); c.paint_with_alpha(fade)
        if right and rev > 0: c.move_to(150, -8); c.line_to(172, 20); c.line_to(208, -36); c.set_source_rgba(*INK, rev); c.set_line_width(12); c.stroke()
        c.restore()
    return (80 + (ci % 2) * 480 + 220, y0 + (ci // 2) * (ch + 24) + ch / 2)

def options3(c, tt, t0, trev, ci, labels, y0=1060, ch=150):
    rev = seg(tt, trev, trev + 0.3)
    for k, lab in enumerate(labels):
        x = 50 + k * 335; a = seg(tt, t0 + k * 0.06, t0 + 0.22 + k * 0.06); right = k == ci
        if a <= 0: continue
        shk = 0 if right else 9 * math.sin((tt - trev) * 60) * (0 < tt - trev < 0.35)
        c.save(); c.translate(x + 155 + shk, y0 + ch / 2); sc = back(a) * (1 + 0.05 * rev * right * (0.5 + 0.5 * math.sin(tt * 12))); c.scale(sc, sc)
        fade = 1 - 0.55 * rev * (not right)
        rr_(c, -155, -ch / 2, 310, ch, 30); fs(c, mix((1, 1, 1), GREEN, rev) if right else (1, 1, 1), 8, fade)
        txt(c, lab, 0, 4, fit(c, lab, 58, 270), INK, a=fade); c.restore()
    return (50 + ci * 335 + 155, y0 + ch / 2)

def burst(c, tt, t0, x, y, n=18):
    u = tt - t0
    if not (0 <= u < 0.9): return
    for q in range(n):
        a = q / n * TAU + 0.3; d = 60 + 340 * eout(u / 0.9); col = [YEL, GREEN, PINK, BLUE][q % 4]
        c.save(); c.translate(x + math.cos(a) * d, y + math.sin(a) * d); c.rotate(u * 6 + q); sc = 1 - u / 0.9
        txt(c, '★', 0, 0, 46 * sc + 1, col, stroke=INK, sw=4, a=1 - (u / 0.9) ** 2); c.restore()

def game_title(c, tt, t0, n, name):
    pill(c, f'TEST {n}', W / 2, 225, 40, RED, k=seg(tt, t0, t0 + 0.3))
    s = fit(c, name, 64, 940); txt(c, name, W / 2, 320, s, INK, stroke=(1, 1, 1), sw=14, a=seg(tt, t0 + 0.1, t0 + 0.35))

def timer(c, x, y, tt, tm):
    if not (tm[0] - 0.2 < tt < tm[1] + 0.4): return
    left = max(0.0, tm[1] - tt); k = clamp((tt - tm[0]) / (tm[1] - tm[0]))
    c.save(); c.translate(x, y); sc = 1.25 * back(min(1, (tt - tm[0] + 0.2) / 0.25)) * (1 + 0.1 * (1 - (left % 1)) * (k < 1)); c.scale(sc, sc)
    c.new_path(); c.arc(0, 0, 84, 0, TAU); fs(c, (1, 1, 1), 8)
    if k < 1: c.new_path(); c.arc(0, 0, 70, -math.pi / 2, -math.pi / 2 + TAU * (1 - k)); c.set_source_rgba(*(RED if left < 1.5 else BLUE)); c.set_line_width(18); c.stroke()
    txt(c, str(int(math.ceil(left))) if k < 1 else '0', 0, 3, 80, RED if left < 1.5 else INK); c.restore()

def captions(c, tt, groups, y):
    for g in groups:
        if g[0][1] <= tt < g[-1][2] + 0.05:
            sc = 0.86 + 0.14 * ease(min(1, (tt - g[0][1]) / 0.12))
            c.save(); c.translate(W / 2, y); c.select_font_face('Anton'); c.set_font_size(90)
            ws = [w.upper() for w, _, _ in g]; sp = 24; widths = [c.text_extents(w)[4] for w in ws]; tot = sum(widths) + sp * (len(ws) - 1)
            k = min(1.0, 980 / max(1, tot)); c.scale(sc * k, sc * k); x = -tot / 2
            for (w, s0, e0), ww, wd in zip(g, ws, widths):
                txt(c, ww, x, 0, 90, GOLD if s0 <= tt < e0 + 0.05 else (1, 1, 1), stroke=INK, sw=16, face='Anton', anchor='l'); x += wd + sp
            c.restore(); return

# ------------------------------------------------------------------ the host: Professor Owl (round glasses + graduation cap)
BROWN, DARK, FACE, BELLY, ORANGE = hx('#C48A55'), hx('#8A5530'), hx('#F8E3C2'), hx('#FFF3DE'), hx('#FF9F1C')
LIGHT = hx('#E0B07C')
def wing(c, root, tip, w=60, flip=1):
    (x0, y0), (x1, y1) = root, tip; dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy) or 1; nx, ny = -dy / L, dx / L
    def path():
        c.new_path(); c.move_to(x0 + nx * w, y0 + ny * w)
        c.curve_to(x0 + dx * 0.5 + nx * w * 1.25, y0 + dy * 0.5 + ny * w * 1.25, x1 + nx * 22, y1 + ny * 22, x1, y1)
        c.curve_to(x1 - nx * 22, y1 - ny * 22, x0 + dx * 0.5 - nx * w * 0.95, y0 + dy * 0.5 - ny * w * 0.95, x0 - nx * w * 0.75, y0 - ny * w * 0.75)
        c.close_path()
    path(); g = cairo.LinearGradient(x0, y0, x1, y1); g.add_color_stop_rgb(0, *hx('#9C6238')); g.add_color_stop_rgb(1, *hx('#7A4826')); c.set_source(g); c.fill_preserve()
    c.set_source_rgba(*INK); c.set_line_width(8); c.stroke()
    c.save(); path(); c.clip()   # layered feather tips
    for q, kq in enumerate((0.62, 0.78, 0.92)):
        px, py = x0 + dx * kq, y0 + dy * kq
        c.new_path(); c.arc(px, py, w * (0.95 - q * 0.22), 0, TAU); c.set_source_rgba(*LIGHT, 0.22 + 0.1 * q); c.fill()
        c.new_path(); c.arc(px - dx / L * 8, py - dy / L * 8, w * (0.95 - q * 0.22), math.atan2(dy, dx) - 1.2, math.atan2(dy, dx) + 1.2); c.set_source_rgba(*INK, 0.35); c.set_line_width(5); c.stroke()
    c.restore()

def owl(c, tt, x, y, s, mood='happy', pose='idle', look=(0, 0), hop=0.0, tilt=0.0, talk=0.0):
    bob = math.sin(tt * 2 * math.pi * 1.4) * 8 - hop * 70
    c.save(); c.translate(x, y + 262 * s); c.scale(1, 0.16); c.new_path(); c.arc(0, 0, 175 * s * (1 - hop * 0.3), 0, TAU); c.restore(); c.set_source_rgba(*INK, 0.16); c.fill()
    c.save(); c.translate(x, y + bob); c.rotate(tilt + 0.03 * math.sin(tt * 2.1)); c.scale(s, s * (1 + 0.015 * math.sin(tt * 2 * math.pi * 1.4) + 0.02 * talk))
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    wave = math.sin(tt * 2 * math.pi * 2.2)
    tips = {'idle': ((-210, 175), (210, 175)), 'wave': ((-210, 175), (295, -110 + wave * 30)), 'point': ((-210, 175), (325, -20)),
            'cheer': ((-285, -130 - wave * 20), (285, -130 + wave * 20)), 'think': ((-210, 175), (70, 55)), 'shock': ((-295, -95), (295, -95)),
            'you': ((-210, 175), (250, 120))}[pose]
    # ear tufts
    for sd in (-1, 1):
        c.new_path(); c.move_to(sd * 60, -165); c.curve_to(sd * 110, -215, sd * 150, -250, sd * 168, -262); c.curve_to(sd * 172, -200, sd * 165, -150, sd * 150, -110); c.close_path(); fs(c, hx('#B97C48'), 8)
        c.new_path(); c.move_to(sd * 95, -168); c.curve_to(sd * 125, -200, sd * 145, -222, sd * 152, -228); c.curve_to(sd * 152, -190, sd * 148, -160, sd * 138, -138); c.close_path(); c.set_source_rgb(*LIGHT); c.fill()
    # body
    c.new_path(); c.save(); c.translate(0, 30); c.scale(1, 218 / 188); c.arc(0, 0, 188, 0, TAU); c.restore()
    g = cairo.LinearGradient(0, -200, 0, 250); g.add_color_stop_rgb(0, *hx('#D9A26A')); g.add_color_stop_rgb(1, *hx('#A96B3B')); c.set_source(g); c.fill_preserve()
    c.set_source_rgba(*INK); c.set_line_width(9); c.stroke()
    # belly with scalloped feathers
    c.save(); c.new_path(); c.translate(0, 118); c.scale(1, 1.12); c.arc(0, 0, 118, 0, TAU); c.restore(); c.set_source_rgb(*BELLY); c.fill()
    c.save(); c.new_path(); c.translate(0, 118); c.scale(1, 1.12); c.arc(0, 0, 118, 0, TAU); c.restore(); c.save(); c.clip()
    for row in range(4):
        for col in range(-3, 4):
            fx = col * 46 + (23 if row % 2 else 0); fy = 50 + row * 48
            c.new_path(); c.arc(fx, fy, 20, 0.2, math.pi - 0.2); c.set_source_rgba(*hx('#C89766'), 0.75); c.set_line_width(5); c.stroke()
    c.restore()
    # feet
    for fx in (-58, 58):
        for q in (-1, 0, 1):
            c.move_to(fx, 236); c.line_to(fx + q * 22, 262); c.set_source_rgba(*INK); c.set_line_width(20); c.stroke()
            c.move_to(fx, 236); c.line_to(fx + q * 22, 262); c.set_source_rgba(*ORANGE); c.set_line_width(12); c.stroke()
    # face disc (heart shape, soft edge)
    for ex in (-70, 70): c.new_path(); c.arc(ex, -60, 104, 0, TAU); c.set_source_rgba(*INK, 0.22); c.fill()
    for ex in (-70, 70): c.new_path(); c.arc(ex, -60, 99, 0, TAU); c.set_source_rgb(*FACE); c.fill()
    c.new_path(); c.move_to(0, -150); c.curve_to(-10, -120, 10, -120, 0, -90); c.set_source_rgba(*hx('#E7C79C')); c.set_line_width(10); c.stroke()
    # wings
    wing(c, (-160, 20), tips[0]); wing(c, (160, 20), tips[1])
    # eyes
    blink = 0.1 if ((tt + 10) % 3.7) / 3.7 > 0.96 else 1.0
    happy_eyes = mood == 'proud'
    for ex in (-70, 70):
        if happy_eyes:
            c.new_path(); c.arc(ex, -48, 34, math.pi + 0.3, TAU - 0.3); c.set_source_rgba(*INK); c.set_line_width(10); c.stroke(); continue
        c.save(); c.translate(ex, -58); c.scale(1, blink); c.new_path(); c.arc(0, 0, 58, 0, TAU); c.restore(); fs(c, (1, 1, 1), 6)
        if blink > 0.3:
            pr = 33 if mood != 'shock' else 20; px, py = ex + look[0] * 13, -54 + look[1] * 11
            c.new_path(); c.arc(px, py, pr, 0, TAU); c.set_source_rgb(*hx('#2B2140')); c.fill()
            c.new_path(); c.arc(px, py, pr * 0.55, 0, TAU); c.set_source_rgb(*hx('#4A3A6B')); c.fill()
            c.new_path(); c.arc(px + 12, py - 12, 11, 0, TAU); c.set_source_rgb(1, 1, 1); c.fill()
            c.new_path(); c.arc(px - 11, py + 11, 5, 0, TAU); c.set_source_rgb(1, 1, 1); c.fill()
    # glasses
    for ex in (-70, 70):
        c.new_path(); c.arc(ex, -58, 76, 0, TAU); c.set_source_rgba(1, 1, 1, 0.14); c.fill()
        c.save(); c.new_path(); c.arc(ex, -58, 76, 0, TAU); c.clip()
        c.move_to(ex - 52, -64); c.line_to(ex - 14, -108); c.set_source_rgba(1, 1, 1, 0.8); c.set_line_width(11); c.stroke()
        c.move_to(ex - 40, -40); c.line_to(ex - 28, -54); c.set_line_width(6); c.stroke(); c.restore()
        c.new_path(); c.arc(ex, -58, 76, 0, TAU); c.set_source_rgba(*NAVY); c.set_line_width(13); c.stroke()
        c.new_path(); c.arc(ex + (72 if ex > 0 else -72), -70, 6, 0, TAU); c.set_source_rgb(*GOLD); c.fill()
    c.move_to(-12, -66); c.curve_to(-6, -82, 6, -82, 12, -66); c.set_source_rgba(*NAVY); c.set_line_width(11); c.stroke()
    # brows
    dy, sl = {'shock': (-20, 0), 'think': (0, -12), 'proud': (-10, 0)}.get(mood, (0, 0))
    for ex in (-70, 70):
        sg = 1 if ex > 0 else -1; c.move_to(ex + 38 * sg, -150 + dy - 6); c.curve_to(ex + 10 * sg, -160 + dy, ex - 15 * sg, -156 + dy - sl * sg, ex - 34 * sg, -146 + dy - sl * sg)
        c.set_source_rgba(*hx('#6B3F22')); c.set_line_width(15); c.stroke()
    # blush
    for ex in (-134, 134): c.save(); c.translate(ex, 12); c.scale(1.3, 0.8); c.new_path(); c.arc(0, 0, 21, 0, TAU); c.restore(); c.set_source_rgba(*hx('#FF6B9A'), 0.55); c.fill()
    # beak
    op = max(talk, 0.75 if mood == 'shock' else 0.0) * 30
    c.new_path(); c.move_to(-26, 4); c.curve_to(-10, -6, 10, -6, 26, 4); c.line_to(0, 40); c.close_path(); fs(c, ORANGE, 6)
    for sd in (-1, 1): c.new_path(); c.arc(sd * 8, 6, 2.5, 0, TAU); c.set_source_rgba(*INK); c.fill()
    if op > 2: c.new_path(); c.move_to(-17, 16 + op * 0.25); c.line_to(17, 16 + op * 0.25); c.line_to(0, 30 + op); c.close_path(); fs(c, hx('#E07A00'), 6)
    # graduation cap with a swinging tassel
    c.save(); c.translate(0, -206); c.rotate(-0.08)
    rr_(c, -82, -10, 164, 46, 10); fs(c, NAVY, 7)
    c.new_path(); c.move_to(-158, -14); c.line_to(0, -66); c.line_to(158, -14); c.line_to(0, 38); c.close_path(); fs(c, hx('#2E3170'), 7)
    c.move_to(-110, -18); c.line_to(0, -54); c.set_source_rgba(1, 1, 1, 0.18); c.set_line_width(8); c.stroke()
    sw_ = math.sin(tt * 3.2) * 0.3 - hop * 0.5
    c.new_path(); c.arc(0, -14, 10, 0, TAU); c.set_source_rgb(*GOLD); c.fill()
    c.move_to(0, -14); c.line_to(118, 2); c.line_to(118 + 46 * math.sin(sw_), 66); c.set_source_rgba(*GOLD); c.set_line_width(8); c.stroke()
    c.save(); c.translate(118 + 46 * math.sin(sw_), 76); c.rotate(-sw_); rr_(c, -12, -12, 24, 42, 7); fs(c, GOLD, 4); c.restore()
    c.restore()
    c.restore()

