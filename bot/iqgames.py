"""Professor Owl game bank. Every generator returns plain JSON data (the puzzle, the right answer worked out in code,
what the owl says) and every drawer paints one game screen from that data. Famous test families:
Muller-Lyer & Ebbinghaus illusions, figure weights (balance scales), mental rotation (Shepard & Metzler), the Stroop test,
Cognitive Reflection Test style trick questions, digit span memory, number series, Raven-style matrices, counting squares, clocks."""
import math, random
from iqkit import *

ORD = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth']
NUMW = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve']
def money_words(cents):
    d, c = divmod(cents, 100)
    if d == 0: return f'{NUMW[c] if c <= 12 else c} cents'
    if c == 0: return f'{NUMW[d]} dollar{"s" if d > 1 else ""}'
    return f'{NUMW[d]} dollar{"s" if d > 1 else ""} {c if c >= 10 else "oh " + NUMW[c]}'
def money_txt(cents): return f'{cents}¢' if cents < 100 else f'${cents / 100:.2f}'
def time_words(h, m):
    hh = NUMW[h] if h <= 12 else str(h)
    return f"{hh} o'clock" if m == 0 else (f'{hh} oh {NUMW[m]}' if m < 10 else f'{hh} {m}')
def opts_around(rng, ans, cands):
    pool = [x for x in dict.fromkeys(cands) if x != ans and x > 0]
    rng.shuffle(pool); o = [ans] + pool[:3]; rng.shuffle(o); assert len(set(o)) == 4; return o

# ------------------------------------------------------------------ generators
def gen_lines(rng):
    top_out = rng.random() < 0.5
    return dict(type='lines', level=1, hook='eyes', title='WHICH LINE IS LONGER?', top_out=top_out, opts=['TOP', 'BOTTOM', 'SAME'], ci=2,
                intro='Which line is longer? The top one, or the bottom one?',
                explain='They are the same length! The arrow ends trick your brain. This is the Muller-Lyer illusion, from eighteen eighty nine.')

def gen_circles(rng):
    big_left = rng.random() < 0.5
    return dict(type='circles', level=1, hook='eyes', title='WHICH ORANGE CIRCLE IS BIGGER?', big_left=big_left, opts=['LEFT', 'RIGHT', 'SAME'], ci=2,
                intro='Which orange circle is bigger? The left one, or the right one?',
                explain='Same size! Your brain compares each circle with its neighbours. This is the Ebbinghaus illusion.')

def gen_scales(rng):
    k = rng.choice([2, 3]); m = rng.choice([1, 2]); ans = k + m          # triangle = square + m circles, square = k circles
    opts = opts_around(rng, ans, [ans - 1, ans + 1, ans + 2, k, k * m + 1])
    return dict(type='scales', level=2, hook=None, title='BALANCE THE SCALE', k=k, m=m, ans=ans, opts=opts, ci=opts.index(ans),
                intro='Look at the two scales. How many circles balance one triangle?',
                explain=f"{ans}! One square is {k} circles. Add {m} more, and you get {ans}.")

PENTS = {'F': [(1, 0), (2, 0), (0, 1), (1, 1), (1, 2)], 'L': [(0, 0), (0, 1), (0, 2), (0, 3), (1, 3)], 'N': [(1, 0), (1, 1), (0, 2), (1, 2), (0, 3)],
         'P': [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2)], 'Y': [(1, 0), (0, 1), (1, 1), (1, 2), (1, 3)], 'S6': [(0, 0), (1, 0), (1, 1), (1, 2), (2, 2), (2, 3)]}
def norm(cs): mx = min(x for x, y in cs); my = min(y for x, y in cs); return frozenset((x - mx, y - my) for x, y in cs)
def rot(cs, k):
    cs = list(cs)
    for _ in range(k): cs = [(-y, x) for x, y in cs]
    return norm(cs)
def mirror(cs): return norm([(-x, y) for x, y in cs])
def gen_rotation(rng):
    name = rng.choice(list(PENTS)); base = PENTS[name]; same = {rot(base, k) for k in range(4)}
    assert mirror(base) not in same                                   # the shape is not its own mirror image
    mrs = [rot(mirror(base), k) for k in rng.sample(range(4), 3)]; mrs = list(dict.fromkeys(mrs))
    while len(mrs) < 3: mrs = list(dict.fromkeys(mrs + [rot(mirror(base), rng.randrange(4))]))
    opts = [rot(base, rng.choice([1, 2, 3]))] + mrs[:3]; rng.shuffle(opts)
    ci = [o in same for o in opts].index(True); assert sum(o in same for o in opts) == 1
    return dict(type='rotation', level=3, hook=None, title='SAME SHAPE, JUST TURNED?', base=base, opts=[sorted(o) for o in opts], ci=ci,
                intro='Which one is the same shape, just turned?',
                explain=f"{'ABCD'[ci]}! The other three are flipped, like in a mirror. No turning can make a mirror image.")

STROOP_COLS = {'RED': '#FF4D4D', 'BLUE': '#3D7BFF', 'GREEN': '#22B866', 'YELLOW': '#F2B705', 'PURPLE': '#9B5BFF'}
def gen_stroop(rng):
    names = rng.sample(list(STROOP_COLS), 4); words = []
    for q in range(9):
        w = rng.choice(names); ink = rng.choice([k for k in names if k != w]); words.append((w, ink))
    return dict(type='stroop', level=1, hook=None, title='SAY THE COLOR, NOT THE WORD', words=words, ci=None,
                intro='Say the color, not the word. Go!', explain='Tricky! Your brain reads words faster than it sees colors. This is the Stroop test.')

def gen_crt(rng):
    kind = rng.choice(['batball', 'machines', 'lily'])
    if kind == 'batball':
        tot = rng.choice([110, 120, 130, 150]); ball = (tot - 100) // 2; trap = tot - 100
        opts = [money_txt(x) for x in opts_around(rng, ball, [trap, ball * 3, ball + 10 if ball < 20 else ball - 5, 1])]
        return dict(type='crt', kind=kind, level=3, hook='fail', title="THE WORLD'S SHORTEST IQ TEST", tot=tot, ans=ball, opts=opts, ci=opts.index(money_txt(ball)),
                    lines_txt=[f'BAT + BALL = {money_txt(tot)}', 'BAT = BALL + $1.00', 'BALL = ?'], ans_txt=f'BALL = {money_txt(ball)}  ·  BAT = {money_txt(ball + 100)}',
                    intro=f'A bat and a ball cost {money_words(tot)}. The bat costs one dollar more than the ball. How much is the ball?',
                    explain=f"Not {money_words(trap)}! It's {money_words(ball)}. Then the bat is {money_words(ball + 100)}.")
    if kind == 'machines':
        n = rng.choice([3, 4, 5, 6]); ans = n
        vals = opts_around(rng, ans, [100, 1, 20, n * 10]); opts = [f'{v} MIN' for v in vals]
        return dict(type='crt', kind=kind, level=3, hook='fail', title='A FAMOUS TRICK QUESTION', ans=ans, opts=opts, ci=vals.index(ans),
                    lines_txt=[f'{n} MACHINES · {n} MIN · {n} TOYS', '100 MACHINES · ? MIN · 100 TOYS', 'HOW LONG?'], ans_txt=f'STILL {n} MINUTES',
                    intro=f'{n} machines take {n} minutes to make {n} toys. How long do 100 machines take to make 100 toys?',
                    explain=f"Not 100! It's {n} minutes. Each machine makes one toy in {n} minutes, so 100 machines make 100 toys in the same time.")
    d = rng.choice([30, 40, 48, 60]); ans = d - 1
    vals = opts_around(rng, ans, [d // 2, d - 2, d // 4]); opts = [f'DAY {v}' for v in vals]
    return dict(type='crt', kind='lily', level=3, hook='fail', title='A FAMOUS TRICK QUESTION', ans=ans, opts=opts, ci=vals.index(ans),
                lines_txt=['LILY PADS DOUBLE EVERY DAY', f'FULL LAKE ON DAY {d}', 'HALF THE LAKE = ?'], ans_txt=f'DAY {d - 1}',
                intro=f'Lily pads on a lake double every day. On day {d} they cover the whole lake. On which day did they cover half of it?',
                explain=f"Not day {d // 2}! It's day {d - 1}. They double every day, so one day before the lake is full, it's half full.")

def gen_memory(rng):
    digits = rng.sample(range(1, 10), 6); p = rng.choice([2, 3, 4]); ans = digits[p]
    vals = [ans] + rng.sample([d for d in digits if d != ans], 3); rng.shuffle(vals)
    return dict(type='memory', level=2, hook=None, title='MEMORY TEST', digits=digits, p=p, ans=ans, opts=[str(v) for v in vals], ci=vals.index(ans),
                intro='Remember these numbers!', q2=f'What was the {ORD[p]} number?',
                explain=f"{ans}! Most people can hold only about seven numbers at once.")

def gen_sequence(rng):
    fam = rng.choice(['grow', 'double', 'square', 'fib', 'alt'])
    if fam == 'grow':
        a = rng.randint(1, 5); d = rng.choice([2, 3, 4]); s = [a]
        for k in range(5): s.append(s[-1] + d + 2 * k)
        why = 'The gaps grow by two each time.'
    elif fam == 'double':
        a = rng.choice([1, 2, 3, 5]); s = [a * 2 ** k for k in range(6)]; why = 'Each number doubles.'
    elif fam == 'square':
        a = rng.randint(1, 4); s = [(a + k) ** 2 for k in range(6)]; why = f'They are square numbers, {a + 5} times {a + 5}.'
    elif fam == 'fib':
        a, b = rng.choice([(1, 1), (1, 2), (2, 3)]); s = [a, b]
        while len(s) < 6: s.append(s[-1] + s[-2])
        why = 'Each number is the sum of the two before it.'
    else:
        a = rng.randint(5, 12); u, dn = rng.choice([(3, 1), (4, 2), (5, 2)]); s = [a]
        for k in range(5): s.append(s[-1] + (u if k % 2 == 0 else -dn))
        why = f'Plus {u}, minus {dn}, again and again.'
    ans = s[-1]; shown = s[:-1]
    opts = opts_around(rng, ans, [ans + 1, ans - 1, ans + 2, ans - 2, ans + 4])
    return dict(type='sequence', level=2, hook=None, title='WHAT COMES NEXT?', shown=shown, ans=ans, opts=[str(o) for o in opts], ci=opts.index(ans),
                intro='What comes next in this sequence?', explain=f'{ans}! {why}')

SHAPES = ['circle', 'square', 'triangle']
def gen_matrix(rng):
    perm = rng.sample(SHAPES, 3); cells = {}
    for i in range(3):
        for j in range(3): cells[f'{i}{j}'] = (perm[(i + j) % 3], j + 1)
    ans = cells['22']
    opts = [ans, (ans[0], 2 if ans[1] != 2 else 1), (perm[(perm.index(ans[0]) + 1) % 3], ans[1]), (perm[(perm.index(ans[0]) + 2) % 3], ans[1])]
    rng.shuffle(opts); assert len(set(opts)) == 4
    return dict(type='matrix', level=3, hook=None, title='WHICH ONE FITS THE EMPTY BOX?', cells=cells, opts=opts, ci=opts.index(ans),
                intro='Which shape fits the empty box?', explain=f"{'ABCD'[opts.index(ans)]}! Every row has all three shapes, and the dots go one, two, three.")

def gen_squares(rng):
    n = rng.choice([3, 4]); ans = sum(k * k for k in range(1, n + 1))
    vals = opts_around(rng, ans, [n * n, n * n + 1, ans - 1, ans + 2]); parts = ', '.join(f'{(n - k + 1) ** 2}' for k in range(1, n + 1))
    return dict(type='squares', level=2, hook='fail', title='HOW MANY SQUARES?', n=n, ans=ans, opts=[str(v) for v in vals], ci=vals.index(ans),
                intro='How many squares can you find in this grid?',
                explain=f"{ans}! Not just the small ones. Count every size: {parts}. Together that's {ans}.")

def gen_clock(rng):
    h = rng.randint(1, 12); m = rng.choice([0, 10, 15, 20, 30, 40, 45]); ah = rng.choice([2, 3, 4]); am = rng.choice([15, 20, 30, 45])
    tot = (h % 12) * 60 + m + ah * 60 + am; nh = (tot // 60) % 12 or 12; nm = tot % 60
    fmt = lambda a, b: f'{a}:{b:02d}'
    ans = fmt(nh, nm); wrong = [fmt(((nh + 1 - 1) % 12) + 1, nm), fmt(nh, (nm + 15) % 60), fmt(((nh - 2) % 12) + 1, nm), fmt(nh, (nm + 30) % 60)]
    pool = [w for w in dict.fromkeys(wrong) if w != ans]; rng.shuffle(pool); opts = [ans] + pool[:3]; rng.shuffle(opts)
    return dict(type='clock', level=2, hook=None, title=f'WHAT TIME IN {ah}H {am}M?', h=h, m=m, ah=ah, am=am, opts=opts, ci=opts.index(ans),
                intro=f'It is {time_words(h, m)} now. What time will it be in {ah} hours and {am} minutes?',
                explain=f"{time_words(nh, nm)}! Add the hours first, then the minutes.")

GENS = {'lines': gen_lines, 'circles': gen_circles, 'scales': gen_scales, 'rotation': gen_rotation, 'stroop': gen_stroop, 'crt': gen_crt,
        'memory': gen_memory, 'sequence': gen_sequence, 'matrix': gen_matrix, 'squares': gen_squares, 'clock': gen_clock}
WEIGHT = {'lines': 1, 'circles': 1, 'scales': 2, 'rotation': 2, 'stroop': 1, 'crt': 2, 'memory': 2, 'sequence': 2, 'matrix': 2, 'squares': 2, 'clock': 1}

def pick_games(rng, recent=()):
    """3 different games: at most one illusion, at most one of stroop/memory, not the same mix as the last videos; a trap game in the middle when there is one"""
    for _ in range(200):
        types = rng.choices(list(WEIGHT), weights=list(WEIGHT.values()), k=3)
        if len(set(types)) < 3: continue
        if sum(t in ('lines', 'circles') for t in types) > 1 or sum(t in ('stroop', 'memory') for t in types) > 1: continue
        if tuple(sorted(types)) in recent: continue
        break
    games = sorted([GENS[t](rng) for t in types], key=lambda g: g['level'])
    traps = [g for g in games if g.get('hook')]
    if traps and not games[1].get('hook'):
        g = traps[0]; games.remove(g); games.insert(1, g)
    return games

# ------------------------------------------------------------------ drawers (tl = the game's timeline)
def arrow_line(c, x0, x1, y, out, col, lw=18, fin=95):
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x0, y); c.line_to(x1, y); c.set_source_rgba(*col); c.set_line_width(lw); c.stroke()
    for x, sd in ((x0, -1), (x1, 1)):
        d = sd if out else -sd
        for vy in (-1, 1): c.move_to(x, y); c.line_to(x - d * fin * 0.75, y + vy * fin * 0.75); c.stroke()

def draw_lines(c, tt, g, tl):
    rev = seg(tt, tl['tm'][1], tl['tm'][1] + 0.4); L = 460
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        x0, x1 = W / 2 - L / 2, W / 2 + L / 2
        for y, out, t0 in ((570, g['top_out'], 0.3), (840, not g['top_out'], 0.45)):
            a = seg(tt, tl['g0'] + t0, tl['g0'] + t0 + 0.25)
            if a <= 0: continue
            c.save(); c.translate(W / 2, y); c.scale(back(a), back(a)); c.translate(-W / 2, -y); arrow_line(c, x0, x1, y, out, INK); c.restore()
        if rev > 0:
            for x in (x0, x1):
                c.set_dash([18, 14]); c.move_to(x, 480); c.line_to(x, 480 + 460 * rev); c.set_source_rgba(*RED); c.set_line_width(6); c.stroke(); c.set_dash([])
            txt(c, 'SAME LENGTH!', W / 2, 705, 64, DKGREEN, stroke=(1, 1, 1), sw=12, a=seg(tt, tl['tm'][1] + 0.3, tl['tm'][1] + 0.6))
    return options3(c, tt, tl['intro'][1] - 0.8, tl['tm'][1], g['ci'], g['opts'])

def draw_circles(c, tt, g, tl):
    rev = seg(tt, tl['tm'][1], tl['tm'][1] + 0.4); R = 52
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        for k, (cx, big) in enumerate(((290, g['big_left']), (790, not g['big_left']))):
            a = seg(tt, tl['g0'] + 0.3 + k * 0.15, tl['g0'] + 0.55 + k * 0.15)
            if a <= 0: continue
            c.save(); c.translate(cx, 710); c.scale(back(a), back(a))
            n, r2, d = (6, 66, 146) if big else (8, 22, 92)
            for q in range(n):
                an = q / n * TAU; c.new_path(); c.arc(math.cos(an) * d, math.sin(an) * d, r2, 0, TAU); fs(c, hx('#9BB8E8'), 5)
            c.new_path(); c.arc(0, 0, R, 0, TAU); fs(c, hx('#FF9F1C'), 6); c.restore()
        if rev > 0:
            for cx in (290, 790):
                c.new_path(); c.arc(cx, 710, R + 10, 0, TAU * rev); c.set_source_rgba(*RED); c.set_line_width(7); c.set_dash([14, 10]); c.stroke(); c.set_dash([])
            txt(c, 'SAME SIZE!', W / 2, 470, 64, DKGREEN, stroke=(1, 1, 1), sw=12, a=seg(tt, tl['tm'][1] + 0.3, tl['tm'][1] + 0.6))
    return options3(c, tt, tl['intro'][1] - 0.8, tl['tm'][1], g['ci'], g['opts'])

def scale_(c, x, y, left, right):
    c.move_to(x - 70, y + 190); c.line_to(x + 70, y + 190); c.line_to(x, y); c.close_path(); fs(c, hx('#C9CDD8'), 7)
    rr_(c, x - 165, y - 12, 330, 24, 12); fs(c, hx('#8E96AA'), 7)
    c.new_path(); c.arc(x, y, 14, 0, TAU); fs(c, GOLD, 5)
    for px, items in ((x - 148, left), (x + 148, right)):
        c.move_to(px, y); c.line_to(px - 56, y + 90); c.move_to(px, y); c.line_to(px + 56, y + 90); c.set_source_rgba(*INK); c.set_line_width(5); c.stroke()
        c.new_path(); c.arc(px, y + 90, 66, 0, math.pi); c.close_path(); fs(c, hx('#EEF1F7'), 6)
        n = len(items); sp = 54 if n <= 2 else 40; r = 25 if n <= 2 else 19
        for q, kind in enumerate(items): shape(c, kind, px + (q - (n - 1) / 2) * sp, y + 66, r, SHAPE_COL[kind], 5)

def draw_scales(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        for k, (x, L, R) in enumerate(((288, ['triangle'], ['square'] + ['circle'] * g['m']), (792, ['square'], ['circle'] * g['k']))):
            a = seg(tt, tl['g0'] + 0.3 + k * 0.2, tl['g0'] + 0.55 + k * 0.2)
            if a > 0: c.save(); c.translate(0, 40 * (1 - a)); c.push_group(); scale_(c, x, 520, L, R); c.pop_group_to_source(); c.paint_with_alpha(a); c.restore()
        a3 = seg(tt, tl['intro'][0] + 1.6, tl['intro'][0] + 1.9)
        if a3 > 0:
            ans = tt > tl['tm'][1] + 0.2
            shape(c, 'triangle', 360, 905, 44, PINK, 6); txt(c, '=', 470, 908, 90, INK, a=a3)
            txt(c, str(g['ans']) if ans else '?', 580, 908, 100, DKGREEN if ans else RED, a=a3); shape(c, 'circle', 700, 905, 44, BLUE, 6)
    return options(c, tt, tl['intro'][1] - 0.8, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, str(g['opts'][k]), x + 40, y + 4, 90), y0=1040)

def draw_rotation(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 300) >= 1:
        poly(c, g['base'], 300, 550, 46, PURP); txt(c, '= THIS SHAPE', 680, 515, 52, INK); txt(c, 'FIND IT TURNED', 680, 585, 52, INK)
    def opt(cc, k, x, y): poly(cc, g['opts'][k], x + 40, y, 38, hx('#B9A6FF'))
    p = options(c, tt, tl['g0'] + 0.6, tl['tm'][1], g['ci'], opt, y0=740, ch=290)
    return p

def draw_stroop(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 760) >= 1:
        rev = seg(tt, tl['tm'][1], tl['tm'][1] + 0.3)
        for q, (w, ink) in enumerate(g['words']):
            x = 230 + (q % 3) * 310; y = 520 + (q // 3) * 230; a = seg(tt, tl['g0'] + 0.3 + q * 0.04, tl['g0'] + 0.5 + q * 0.04)
            if a <= 0: continue
            col = hx(STROOP_COLS[ink]); c.save(); c.translate(x, y); c.scale(back(a), back(a))
            txt(c, w, 0, 0, fit(c, w, 62, 280), col, stroke=INK, sw=4)
            if rev > 0: txt(c, ink, 0, 78, 34, col, stroke=(1, 1, 1), sw=8, a=rev)
            c.restore()
    tm = tl['tm']
    if tm[0] - 0.3 < tt < tm[0] + 0.7: pill(c, 'GO!', W / 2, 1240, 80, GREEN, k=seg(tt, tm[0] - 0.3, tm[0] - 0.1))
    if tt > tm[1]: pill(c, 'THE STROOP TEST · 1935', W / 2, 1240, 40, PURP, k=seg(tt, tm[1] + 0.2, tm[1] + 0.5))
    return (W / 2, 780)

def ball_bat(c, x, y, s):
    c.save(); c.translate(x, y); c.rotate(-0.5); c.scale(s, s)
    c.move_to(-110, -14); c.line_to(80, -26); c.curve_to(110, -28, 110, 28, 80, 26); c.line_to(-110, 14); c.close_path(); fs(c, hx('#E0A060'), 7); c.restore()
    c.new_path(); c.arc(x + 150 * s, y + 20 * s, 34 * s, 0, TAU); fs(c, (1, 1, 1), 6)
    c.move_to(x + 125 * s, y); c.curve_to(x + 145 * s, y + 20 * s, x + 145 * s, y + 30 * s, x + 128 * s, y + 46 * s); c.set_source_rgba(*RED); c.set_line_width(4); c.stroke()

def draw_crt(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 600) >= 1:
        if g['kind'] == 'batball': ball_bat(c, 450, 500, 0.9)
        elif g['kind'] == 'machines':
            for q in range(3): rr_(c, 330 + q * 150, 460, 110, 90, 14); fs(c, hx('#C9CDD8'), 6); c.new_path(); c.arc(385 + q * 150, 505, 22, 0, TAU); fs(c, GOLD, 5)
        else:
            for q in range(5): c.new_path(); c.arc(330 + q * 105, 505, 40 + q * 4, 0.3, TAU - 0.2); c.line_to(330 + q * 105, 505); c.close_path(); fs(c, hx('#5FCB7A'), 5)
        dur = tl['intro'][1] - tl['intro'][0]
        for q, s in enumerate(g['lines_txt']):
            t0 = tl['intro'][0] + dur * [0.0, 0.35, 0.75][q]; col = RED if q == 2 else INK
            if q == 2 and tt > tl['tm'][1] + 0.2: s, col = g['ans_txt'], DKGREEN
            size = fit(c, s, 72 if q < 2 else 88, 880)
            txt(c, s, W / 2, [660, 780, 910][q], size, col, a=seg(tt, t0, t0 + 0.3))
    p = options(c, tt, tl['intro'][1] - 1.0, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, g['opts'][k], x + 25, y + 4, fit(cc, g['opts'][k], 80, 215)), y0=1040)
    trap = [k for k in range(4) if k != g['ci']][0]
    if tt > tl['explain'][0] and g['kind'] == 'batball':
        tv = money_txt(g['tot'] - 100)
        if tv in g['opts']:
            k = g['opts'].index(tv); kx = 80 + (k % 2) * 480 + 300; ky = 1040 + (k // 2) * 174 + 75; a = seg(tt, tl['explain'][0], tl['explain'][0] + 0.25)
            c.save(); c.translate(kx, ky); c.scale(max(a, 1e-3), max(a, 1e-3))
            for sd in (-1, 1): c.move_to(-70, -55 * sd); c.line_to(70, 55 * sd); c.set_source_rgba(*RED); c.set_line_width(14); c.stroke()
            c.restore()
    return p

def draw_memory(c, tt, g, tl):
    rev = seg(tt, tl['tm'][1], tl['tm'][1] + 0.3); mem = tl['mem']
    if card(c, tt, tl['g0'] + 0.1, 400, 560) >= 1:
        hide = seg(tt, mem[1], mem[1] + 0.2) * (1 - rev)
        for q, d in enumerate(g['digits']):
            x = 175 + q * 146; y = 640; a = seg(tt, tl['g0'] + 0.3 + q * 0.06, tl['g0'] + 0.5 + q * 0.06)
            if a <= 0: continue
            c.save(); c.translate(x, y); c.scale(back(a), back(a) * (1 - 2 * min(hide, 1 - hide) if 0 < hide < 1 else 1))
            hl = rev > 0 and q == g['p']
            rr_(c, -62, -85, 124, 170, 22); fs(c, GREEN if hl else ((1, 0.95, 0.85) if hide < 0.5 else hx('#D6C4FF')), 7)
            txt(c, str(d) if hide < 0.5 else '?', 0, 4, 100, INK); c.restore()
        if mem[0] <= tt < mem[1]:
            k = (tt - mem[0]) / (mem[1] - mem[0]); rr_(c, 140, 800, 800, 26, 13); c.set_source_rgba(*INK, 0.12); c.fill()
            rr_(c, 140, 800, 800 * (1 - k), 26, 13); c.set_source_rgba(*BLUE); c.fill(); txt(c, 'MEMORIZE!', W / 2, 870, 52, BLUE)
        if tt >= mem[1]: txt(c, f'{ORD[g["p"]].upper()} NUMBER = ?', W / 2, 850, 66, RED, a=seg(tt, mem[1], mem[1] + 0.3))
    return options(c, tt, mem[1] + 0.2, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, g['opts'][k], x + 40, y + 4, 90), y0=1000)

def draw_sequence(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        for k, n in enumerate(g['shown'] + ['?']):
            x = 200 + (k % 3) * 340; y = 560 + (k // 3) * 300; a = seg(tt, tl['g0'] + 0.3 + k * 0.08, tl['g0'] + 0.5 + k * 0.08)
            if a <= 0: continue
            c.save(); c.translate(x, y); c.scale(back(a), back(a))
            c.new_path(); c.arc(0, 0, 115, 0, TAU); fs(c, hx('#FFE7A3') if n != '?' else hx('#FFB3C6'), 8)
            if n == '?' and tt > tl['tm'][1]: txt(c, str(g['ans']), 0, 4, fit(c, str(g['ans']), 92, 190), DKGREEN)
            else: txt(c, str(n), 0, 4, fit(c, str(n), 92, 190))
            c.restore()
    return options(c, tt, tl['intro'][1] - 0.6, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, g['opts'][k], x + 40, y + 4, 90), y0=1040)

def draw_matrix(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        for key, (kind, n) in g['cells'].items():
            i, j = int(key[0]), int(key[1]); x = 300 + j * 240; y = 510 + i * 200
            a = seg(tt, tl['g0'] + 0.3 + (i * 3 + j) * 0.04, tl['g0'] + 0.5 + (i * 3 + j) * 0.04)
            if a <= 0: continue
            c.save(); c.translate(x, y); c.scale(back(a), back(a))
            if key == '22' and tt < tl['tm'][1] + 0.2: rr_(c, -80, -80, 160, 160, 24); c.set_source_rgba(*INK, 0.08); c.fill(); txt(c, '?', 0, 4, 100, RED)
            else: shape(c, kind, 0, 0, 70, SHAPE_COL[kind]); dots(c, n, 0, 0, 70)
            c.restore()
    def opt(cc, k, x, y): kind, n = g['opts'][k]; shape(cc, kind, x + 40, y, 56, SHAPE_COL[kind], 6); dots(cc, n, x + 40, y, 56)
    return options(c, tt, tl['g0'] + 0.7, tl['tm'][1], g['ci'], opt)

def draw_squares(c, tt, g, tl):
    n = g['n']; S = 480; x0, y0 = W / 2 - S / 2, 470; u = S / n
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        a = seg(tt, tl['g0'] + 0.3, tl['g0'] + 0.6)
        c.save(); c.translate(W / 2, y0 + S / 2); c.scale(back(a), back(a)); c.translate(-W / 2, -(y0 + S / 2))
        rr_(c, x0, y0, S, S, 6); c.set_source_rgb(*hx('#FFF6E0')); c.fill()
        for q in range(n + 1):
            c.move_to(x0 + q * u, y0); c.line_to(x0 + q * u, y0 + S); c.move_to(x0, y0 + q * u); c.line_to(x0 + S, y0 + q * u)
        c.set_source_rgba(*INK); c.set_line_width(10); c.stroke(); c.restore()
        ex = tl['explain']
        if tt > ex[0]:   # flash one square of each size while he counts
            k = min(n, 1 + int((tt - ex[0]) / max(0.5, (ex[1] - ex[0]) / (n + 1))))
            sz = u * k; c.new_path(); rr_(c, x0 + 6, y0 + 6, sz - 12, sz - 12, 8); c.set_source_rgba(*RED); c.set_line_width(10); c.stroke()
    return options(c, tt, tl['intro'][1] - 0.6, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, g['opts'][k], x + 40, y + 4, 90), y0=1040)

def draw_clock(c, tt, g, tl):
    if card(c, tt, tl['g0'] + 0.1, 400, 620) >= 1:
        a = seg(tt, tl['g0'] + 0.3, tl['g0'] + 0.6); cx, cy, R = 380, 710, 230
        c.save(); c.translate(cx, cy); c.scale(back(a), back(a))
        c.new_path(); c.arc(0, 0, R, 0, TAU); fs(c, (1, 1, 1), 12)
        for q in range(12):
            an = q / 12 * TAU; c.move_to(math.sin(an) * R * 0.82, -math.cos(an) * R * 0.82); c.line_to(math.sin(an) * R * 0.93, -math.cos(an) * R * 0.93)
            c.set_source_rgba(*INK); c.set_line_width(8 if q % 3 == 0 else 4); c.stroke()
        hrs = (g['h'] % 12) + g['m'] / 60
        for frac, L, lw in ((hrs / 12, 0.5, 16), (g['m'] / 60, 0.75, 10)):
            an = frac * TAU; c.move_to(0, 0); c.line_to(math.sin(an) * R * L, -math.cos(an) * R * L); c.set_source_rgba(*INK); c.set_line_width(lw); c.stroke()
        c.new_path(); c.arc(0, 0, 14, 0, TAU); fs(c, RED, 5); c.restore()
        txt(c, f'+{g["ah"]}H', 790, 620, 90, BLUE, a=a); txt(c, f'+{g["am"]}M', 790, 760, 90, PINK, a=a)
    return options(c, tt, tl['intro'][1] - 0.6, tl['tm'][1], g['ci'], lambda cc, k, x, y: txt(cc, g['opts'][k], x + 40, y + 4, 84), y0=1040)

DRAW = {'lines': draw_lines, 'circles': draw_circles, 'scales': draw_scales, 'rotation': draw_rotation, 'stroop': draw_stroop, 'crt': draw_crt,
        'memory': draw_memory, 'sequence': draw_sequence, 'matrix': draw_matrix, 'squares': draw_squares, 'clock': draw_clock}
