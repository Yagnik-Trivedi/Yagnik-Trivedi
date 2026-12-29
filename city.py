"""Draws the profile images from GitHub data. Run by .github/workflows/city.yml every day.

python city.py               fetch live data (needs GITHUB_TOKEN)
python city.py sample.json   use a saved GraphQL answer
"""
import datetime as dt, json, math, os, re, sys, urllib.request
from collections import Counter
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

USER = 'Yagnik-Trivedi'
QUERY = '''query($user: String!, $merged: String!) {
  user(login: $user) { contributionsCollection { contributionCalendar { weeks { contributionDays { date contributionCount } } } } }
  search(query: $merged, type: ISSUE, first: 100) { nodes { ... on PullRequest { repository { nameWithOwner } } } }
}'''
SUN, INK, YELLOW = '#FFE14D', '#12291B', '#FFE766'
# roof, right wall, left wall, windows
GREENS = [('#D9F7C9', '#B4E3A2', '#93CC84', '#FFFFFF'), ('#A6ECA0', '#7CD37D', '#5BB865', '#F1FFE4'), ('#6EDB7C', '#46BF60', '#2FA24E', '#E8FFD9'),
          ('#41C765', '#23A34B', '#17853B', '#FFF3A6'), ('#22A350', '#0F7F3A', '#0A6530', YELLOW), ('#0F7A3D', '#085C2D', '#064624', SUN)]
ORANGE = ('#FF8A5C', '#F4511E', '#C93A0E', '#FFF1C9')
STONE = ('#F0D9C4', '#D9B698', '#BE9678', '#7A4E33')
# day colour -> night colour, used for the banner people see in GitHub's dark theme
NIGHT = {'#FFF7D1': '#2A4350', '#0B4D27': '#0A141B', '#083A1D': '#060D12', '#C9EDB4': '#1E3541', '#8CC47A': '#162933', '#74AE64': '#112029', '#C9A93A': '#6F93A3',
         '#D9F7C9': '#3F7A5C', '#B4E3A2': '#2F6049', '#93CC84': '#234A38', '#F1FFE4': YELLOW, '#E8FFD9': YELLOW, '#fff': '#1B303D', '#FFF1C9': '#FFF1C9',
         '#A6ECA0': '#398A5F', '#7CD37D': '#2A6B49', '#5BB865': '#1F5238', '#7A5A2B': '#3B3A2C'}
STYLE = '''<style>
.up{animation:up .9s cubic-bezier(.2,.9,.3,1) backwards}@keyframes up{from{transform:scaleY(0)}}
.in{animation:in .4s 1.9s backwards}@keyframes in{from{opacity:0}}
.on{animation:on 7s steps(1) infinite}@keyframes on{0%,60%{opacity:1}61%,85%{opacity:.12}}
.car{animation:car 16s linear infinite}@keyframes car{0%{transform:translate(0,0);opacity:0}4%,96%{opacity:1}100%{transform:var(--to);opacity:0}}
.sky{animation:sky 40s ease-in-out infinite alternate}@keyframes sky{to{transform:translateX(70px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
</style>'''


def rnd(a, b):
    x = math.sin(a * 127.1 + b * 311.7) * 43758.5453
    return x - math.floor(x)


# Letters are drawn as shapes, so they look the same wherever GitHub shows the image.
class Font:
    def __init__(self, path):
        self.f = TTFont(path)
        self.cmap, self.glyphs, self.upm = self.f.getBestCmap(), self.f.getGlyphSet(), self.f['head'].unitsPerEm

    def width(self, s, size):
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in s) * size / self.upm

    def draw(self, s, x, y, size, fill, anchor='start', extra=''):
        k = size / self.upm
        x -= self.width(s, size) * {'start': 0, 'middle': .5, 'end': 1}[anchor]
        pen = SVGPathPen(self.glyphs, lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
        for c in s:
            g = self.glyphs[self.cmap[ord(c)]]
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += g.width * k
        return f'<path d="{pen.getCommands()}" fill="{fill}" {extra}/>'


HERE = os.path.dirname(os.path.abspath(__file__))
HEAD, MONO = Font(HERE + '/fonts/GasoekOne.ttf'), Font(HERE + '/fonts/MartianMono.ttf')


class Iso:
    """Isometric drawing: ground x runs down-right, ground y runs down-left, z is up."""

    def __init__(self, cx, cy, tw):
        self.cx, self.cy, self.tw = cx, cy, tw

    def p(self, x, y, z=0):
        return self.cx + (x - y) * self.tw / 2, self.cy + (x + y) * self.tw / 4 - z

    def d(self, *pts):
        return 'M' + 'L'.join(f'{a:.1f} {b:.1f}' for a, b in (self.p(*q) for q in pts)) + 'z'

    def poly(self, fill, *pts, extra=''):
        return f'<path d="{self.d(*pts)}" fill="{fill}" {extra}/>'

    def box(self, x, y, w, d, z, h, c):
        t = z + h
        return (self.poly(c[2], (x, y + d, z), (x + w, y + d, z), (x + w, y + d, t), (x, y + d, t))
                + self.poly(c[1], (x + w, y, z), (x + w, y + d, z), (x + w, y + d, t), (x + w, y, t))
                + self.poly(c[0], (x, y, t), (x + w, y, t), (x + w, y + d, t), (x, y + d, t)))

    def windows(self, x, y, w, z0, z1, n, step, fill, seed):
        steady, blink, z, q = '', '', z0 + step * .5, 0
        while z + step * .6 < z1:
            for k in range(n):
                a, b, t = x + (k + .24) / n * w, x + (k + .76) / n * w, z + step * .5
                e, f = y + (k + .24) / n * w, y + (k + .76) / n * w
                for lit, pts in ((rnd(seed + k, q), ((a, y + w, z), (b, y + w, z), (b, y + w, t), (a, y + w, t))),
                                 (rnd(seed + k + 9, q), ((x + w, e, z), (x + w, f, z), (x + w, f, t), (x + w, e, t)))):
                    if lit < .1: blink += self.d(*pts)
                    elif lit < .7: steady += self.d(*pts)
            z, q = z + step, q + 1
        out = f'<path d="{steady}" fill="{fill}"/>' if steady else ''
        return out + (f'<path class="on" style="animation-delay:-{rnd(seed, 3) * 7:.1f}s" d="{blink}" fill="{fill}"/>' if blink else '')

    def tree(self, x, y, s, light):
        a, b = self.p(x, y)
        c1, c2 = ('#2FA24E', '#6EDB7C') if light else ('#17853B', '#41C765')
        return (f'<path d="M{a:.1f} {b:.1f}v{-s:.1f}" stroke="#7A5A2B" stroke-width="{s * .22:.1f}"/><circle cx="{a:.1f}" cy="{b - s * 1.6:.1f}" r="{s:.1f}" fill="{c1}"/>'
                f'<circle cx="{a + s * .24:.1f}" cy="{b - s * 1.9:.1f}" r="{s * .6:.1f}" fill="{c2}"/>')


def svg(w, h, label, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">{STYLE}{body}</svg>\n'


def cloud(x, y, k, delay):
    return f'<g class="sky" style="animation-delay:-{delay}s"><path transform="translate({x} {y}) scale({k})" d="M0 52h52v-26h40v-26h92v26h52v26h46v26h-282z" fill="#fff"/></g>'


def day_name(d):
    return f'{d.day} {d:%b}'


def hero(days, phone, night=False):
    last = max(days)
    months = [((last.year * 12 + last.month - 1 - k) // 12, (last.year * 12 + last.month - 1 - k) % 12 + 1) for k in range(11, -1, -1)]
    days = {d: n for d, n in days.items() if (d.year, d.month) in months}
    active = {d: n for d, n in days.items() if n}
    peak, latest, top = max(active, key=active.get), max(active), max(active.values())

    W, H, cx, cy, tw = (640, 725, 257, 376, 22) if phone else (1200, 850, 492, 250, 40.5)
    iso, k, GAP = Iso(cx, cy, tw), tw / 42, 1.45
    out = cloud(440, 84, .55, 10) if phone else cloud(850, 215, .9, 10) + cloud(20, 330, .62, 25)

    LX, LY = 4 * 7 + 3 * GAP, 3 * 6 + 2 * GAP
    out += iso.box(-.7, -.7, LX + 1.4, LY + 2.1, -34 * k, 34 * k, ('#FFF7D1', '#0B4D27', '#083A1D'))
    cells = [[], [], []]
    for m, (yr, mo) in enumerate(months):
        ox, oy = (m % 4) * (7 + GAP), (m // 4) * (6 + GAP)
        out += iso.box(ox - .1, oy - .1, 7.2, 6.2, 0, 3 * k, ('#C9EDB4', '#8CC47A', '#74AE64'))
        # month name painted on the road, following the ground
        u = tw / 100
        a, b = iso.p(ox + .1, oy + 7.2)
        out += HEAD.draw(dt.date(yr, mo, 1).strftime('%b').upper(), 0, 0, 100, '#C9A93A', extra=f'transform="matrix({u / 2:.4f} {u / 4:.4f} {-u / 2:.4f} {u / 4:.4f} {a:.1f} {b:.1f})"')
        first = dt.date(yr, mo, 1)
        d = first
        while d.month == mo:
            col, row = d.isoweekday() % 7, (d.day - 1 + first.isoweekday() % 7) // 7
            cells[m // 4].append((ox + col, oy + row, d))
            d += dt.timedelta(1)

    flags = ''
    for r, row in enumerate(cells):
        for x, y, d in sorted(row, key=lambda c: (c[0] + c[1], c[0])):
            n, q, q2 = days.get(d, 0), rnd(d.day, d.month), rnd(d.month + 5, d.day)
            if d > last:
                out += iso.poly('none', (x + .15, y + .15, 3 * k), (x + .85, y + .15, 3 * k), (x + .85, y + .85, 3 * k), (x + .15, y + .85, 3 * k), extra=f'stroke="#17853B" stroke-width="{1.6 * k:.1f}" stroke-dasharray="4 3"')
                continue
            if not n:
                if q < .5: out += iso.tree(x + .3 + .4 * q2, y + .3 + .8 * q, (6 + 2.5 * q2) * k, q2 > .5)
                continue
            tier = sum(n >= t for t in (3, 6, 15, 30, 100))
            c = ORANGE if d == latest else GREENS[tier]
            h, m = (12 + 335 * math.sqrt(n / top)) * k, .08 + .06 * q2
            w, z = 1 - 2 * m, 3 * k
            two = tier >= 3 and q > .3
            h1 = h * .74 if two else h
            seed = d.toordinal() % 997
            g = iso.box(x + m, y + m, w, w, z, h1, c) + iso.windows(x + m, y + m, w, z, z + h1, 3, 9.5 * k, c[3], seed)
            tx, ty, t = x + m, y + m, z + h
            if two:
                tx, ty, w = tx + w * .16, ty + w * .16, w * .68
                g += iso.box(tx, ty, w, w, z + h1, h - h1, c) + iso.windows(tx, ty, w, z + h1, t, 2, 9.5 * k, c[3], seed + 40)
            px, py = iso.p(tx + w / 2, ty + w / 2, t)
            if d not in (peak, latest) and tier >= 3:
                L = (12 + 14 * q) * k
                g += f'<path d="M{px:.1f} {py:.1f}v{-L:.1f}" stroke="{INK}" stroke-width="{1.8 * k:.1f}"/><circle cx="{px:.1f}" cy="{py - L:.1f}" r="{2.8 * k:.1f}" fill="#F4511E"/>'
            elif 1 <= tier < 3 and q < .5:
                g += iso.box(tx + w * .2, ty + w * .25, w * .4, w * .4, t, 5 * k, c)
            gx, gy = iso.p(x + .5, y + 1)
            out += f'<g class="up" style="transform-origin:{gx:.0f}px {gy:.0f}px;animation-delay:{(x + y) * .022:.2f}s">{g}</g>'
            if d in (peak, latest):
                fs = 17
                s = f'{n:,} on {day_name(d)}'
                fw, L, left = MONO.width(s, fs) + 24, 34, d == peak
                bg, fg = (INK, SUN) if d == peak else (ORANGE[1], '#fff')
                fx = px + 1.5 - fw if left else px - 1.5
                flags += f'<g class="in"><path d="M{px - 1.5:.1f} {py:.1f}v{-L}h3v{L}z M{fx:.1f} {py - L - 34:.1f}h{fw:.1f}v35h{-fw:.1f}z" fill="{bg}"/>{MONO.draw(s, fx + 12, py - L - 11, fs, fg)}</g>'
        # a car on the street in front of this row, drawn before the next row so buildings hide it
        for j in range(2):
            cyr = r * (6 + GAP) + 6.35 + .5 * j
            start, end = (0, LX) if j else (LX, 0)
            (x0, y0), (x1, y1) = iso.p(start, 0), iso.p(end, 0)
            cc = [('#FFFFFF', '#D8D8C6', '#BDBDA8'), ORANGE, ('#4F8FE8', '#1E5FBF', '#174A96')][(r + j) % 3]
            out += f'<g class="car" style="--to:translate({x1 - x0:.0f}px,{y1 - y0:.0f}px);animation-delay:-{r * 5 + j * 8}s">{iso.box(start, cyr, .62, .27, 0, 7 * k, cc)}</g>'
    if night:
        out = re.sub('#[0-9A-Fa-f]{3,6}', lambda m: NIGHT.get(m[0], m[0]), out)
        dots = ''.join(f'<circle cx="{rnd(i, 1) * W:.0f}" cy="{rnd(i, 2) * H * .5:.0f}" r="{1 + rnd(i, 3) * 1.5:.1f}"/>' for i in range(70)
                       if rnd(i, 2) * H * .5 > (330 if phone else 270) or rnd(i, 1) * W > (580 if phone else 980))
        moon = (560, 90, 34) if phone else (1090, 110, 42)
        out = f'<g fill="#FFF1D9">{dots}<circle cx="{moon[0]}" cy="{moon[1]}" r="{moon[2]}"/></g>' + out[out.index('</g>', 0 if phone else out.index('</g>') + 4) + 4:]
    sky, text = ('#0F1D27', '#FFF1D9') if night else (SUN, INK)
    out = f'<rect width="{W}" height="{H}" fill="{sky}"/>' + out + flags

    total = f'{sum(active.values()):,} contributions since {dt.date(*months[0], 1):%B %Y}.'
    if phone:
        out += HEAD.draw('Yagnik', 36, 108, 92, text) + HEAD.draw('Trivedi', 36, 192, 92, text)
        lines, fs, y = [total, 'Every building is a day.', 'More work, taller building.'], 22, 246
        out += ''.join(MONO.draw(s, 38, y + i * 34, fs, text) for i, s in enumerate(lines))
    else:
        out += HEAD.draw('Yagnik Trivedi', 54, 132, 112, text)
        out += MONO.draw(total, 58, 182, 19, text) + MONO.draw('Every building is a day.', 58, 212, 19, text) + MONO.draw('More work, taller building.', 58, 242, 19, text)
    return svg(W, H, f'Yagnik Trivedi. A city with one building for each day with GitHub activity. {total}', out)


def shop(name, n, i, most):
    """One open source project: a tower with one floor per merged pull request."""
    W, w, FL = 210, 150, min(46, 380 / most)
    base = round(56 + most * FL + 60)
    H = base + 100
    c = GREENS[[5, 3, 4, 2][i % 4]]
    x, top = (W - w) / 2, base - 56 - n * FL
    out = f'<rect width="{W}" height="{H}" fill="#E6F8DC"/><path d="M0 {base}h{W}v12h-{W}z" fill="{INK}"/>'
    g = f'<path d="M{x} {base}V{top}h{w}V{base}z" fill="{c[1]}"/>'
    for f in range(n):
        y = base - 56 - (f + 1) * FL
        g += f'<path d="M{x} {y + FL - 4}h{w}v4h-{w}z" fill="{c[2]}"/>'
        for k in range(4):
            g += f'<rect x="{x + 13 + k * 33}" y="{y + FL * .2:.1f}" width="24" height="{FL * .52:.1f}" fill="{SUN if rnd(i * 9 + k, f) < .74 else c[2]}"/>'
    # shop front with an awning
    g += f'<rect x="{x}" y="{base - 56}" width="{w}" height="56" fill="{INK}"/><rect x="{x + 12}" y="{base - 30}" width="80" height="30" fill="#FFF7D1"/><rect x="{x + 104}" y="{base - 34}" width="32" height="34" fill="{c[0]}"/>'
    g += ''.join(f'<path d="M{x - 8 + k * 16.6:.1f} {base - 56}h16.6v14a8.3 8.3 0 0 1 -16.6 0z" fill="{"#F4511E" if k % 2 else "#fff"}"/>' for k in range(10))
    if i % 3 == 0: g += f'<path d="M{W / 2} {top}v-34" stroke="{INK}" stroke-width="4"/><circle cx="{W / 2}" cy="{top - 36}" r="7" fill="#F4511E"/>'
    elif i % 3 == 1: g += f'<path d="M{x + 18} {top}v-18h42v18z" fill="{INK}"/>'
    else: g += f'<path d="M{x + 86} {top}v-12h46v12z" fill="#1E5FBF"/>'
    out += f'<g class="up" style="transform-origin:0 {base}px;animation-delay:{i * .1:.1f}s">{g}</g>'
    fs = min(25, 25 * 196 / MONO.width(name, 25))
    out += MONO.draw(name, W / 2, base + 46, fs, INK, 'middle') + MONO.draw(f'{n} merged', W / 2, base + 78, 21, '#3F5A48', 'middle')
    return svg(W, H, f'{name}: {n} merged pull requests', out)


def project(name, lines, bg, scene):
    out = f'<rect width="420" height="500" fill="{bg}"/>{scene}<rect y="352" width="420" height="148" fill="#fff"/><path d="M0 352h420" stroke="{INK}" stroke-width="5"/>'
    out += HEAD.draw(name, 22, 398, 34, INK) + ''.join(MONO.draw(s, 22, 429 + i * 27, 21, INK) for i, s in enumerate(lines))
    out += f'<rect x="2.5" y="2.5" width="415" height="495" fill="none" stroke="{INK}" stroke-width="5"/>'
    return svg(420, 500, f'{name}. {" ".join(lines)}', out)


def projects():
    g = Iso(210, 256, 130)
    ground = g.box(-1.1, -1.1, 2.2, 2.2, -12, 12, ('#D9F7C9', '#8CC47A', '#74AE64'))
    # Twine: two towers, one thread, a letter travelling between them
    a, b = g.p(-.62, .62, 168), g.p(.62, -.62, 168)
    twine = ground + g.box(.24, -1, .74, .74, 0, 160, ORANGE) + g.windows(.24, -1, .74, 0, 160, 4, 20, ORANGE[3], 5)
    twine += g.box(-1, .24, .74, .74, 0, 160, GREENS[5]) + g.windows(-1, .24, .74, 0, 160, 4, 20, SUN, 9)
    thread = f'M{a[0]:.0f} {a[1]:.0f}Q210 {a[1] + 78:.0f} {b[0]:.0f} {b[1]:.0f}'
    twine += f'<path d="{thread}" fill="none" stroke="{INK}" stroke-width="4"/><circle cx="{a[0]:.0f}" cy="{a[1]:.0f}" r="7" fill="{INK}"/><circle cx="{b[0]:.0f}" cy="{b[1]:.0f}" r="7" fill="{INK}"/>'
    twine += f'<g transform="translate(210 {a[1] + 39:.0f})"><g><animateTransform attributeName="transform" type="translate" values="-62 -14;0 0;62 -14;0 0;-62 -14" dur="7s" repeatCount="indefinite"/><rect x="-24" y="-16" width="48" height="32" fill="#fff" stroke="{INK}" stroke-width="4"/><path d="M-22 -14l22 17l22 -17" fill="none" stroke="{INK}" stroke-width="4"/></g></g>'
    twine += g.tree(.75, .75, 15, True)
    # PK Sompura: a stone temple with a stepped spire
    t = ground + g.box(-.95, -.95, 1.9, 1.9, 0, 12, STONE) + g.box(-.78, -.78, 1.56, 1.56, 12, 10, STONE) + g.box(-.55, -.55, 1.1, 1.1, 22, 48, STONE)
    for wall in (((-.17, .55, 22), (.17, .55, 22), (.17, .55, 56), (0, .55, 66), (-.17, .55, 56)), ((.55, -.17, 22), (.55, .17, 22), (.55, .17, 56), (.55, 0, 66), (.55, -.17, 56))):
        t += g.poly(STONE[3], *wall)
    z = 70
    for i in range(7):
        w = 1.16 * (1 - (i / 7) ** 1.7 * .74)
        t += g.box(-w / 2, -w / 2, w, w, z, 11, STONE) + g.box(-w / 2 + .05, -w / 2 + .05, w - .1, w - .1, z + 11, 3, (STONE[1], STONE[2], STONE[3]))
        z += 14
    x, y = g.p(0, 0, z)
    t += f'<ellipse cx="{x}" cy="{y - 4}" rx="25" ry="10" fill="{STONE[2]}"/><ellipse cx="{x}" cy="{y - 8}" rx="25" ry="9" fill="{STONE[0]}"/><path d="M{x - 8} {y - 14}q8 -20 8 -26q0 6 8 26z" fill="#D1A835"/>'
    t += f'<path d="M{x} {y - 34}v-34" stroke="{INK}" stroke-width="3"/><path d="M{x} {y - 68}l40 11l-40 11z" fill="#F4511E"/>'
    # Privacy Toolkit: a tower with every shutter closed and one keyhole
    DARK = ('#2B4A37', '#1B3526', INK)
    v = ground + g.box(-.62, -.62, 1.24, 1.24, 0, 186, DARK)
    for z in range(16, 180, 14):
        v += g.poly('#2B4A37', (-.5, .62, z), (.5, .62, z), (.5, .62, z + 5), (-.5, .62, z + 5)) + g.poly('#3B5F49', (.62, -.5, z), (.62, .5, z), (.62, .5, z + 5), (.62, -.5, z + 5))
    x, y = g.p(0, .62, 108)
    v += f'<g transform="matrix(1 .5 0 1 {x:.1f} {y:.1f})"><rect x="-26" y="-40" width="52" height="84" fill="{INK}"/><path class="on" d="M0 -26a14 14 0 0 1 7 26l5 28h-24l5 -28a14 14 0 0 1 7 -26z" fill="{SUN}"/></g>'
    v += g.tree(.9, .5, 13, True) + g.tree(-.5, .95, 14, False)
    return {
        'twine': project('Twine', ['Two AI agents have the', 'first chat, then write you', 'an honest letter.'], SUN, twine),
        'pk-sompura': project('PK Sompura', ['A website for temple', 'architects in Palitana,', 'Gujarat.'], '#BFE3F5', t),
        'privacy-toolkit': project('Privacy Toolkit', ['Hide notes in images, strip', 'photo metadata, send notes', 'that burn after reading.'], '#A6ECA0', v),
    }


def button(label, bg, fg):
    w = round(MONO.width(label, 20) + 52)
    return svg(w, 56, label, f'<rect x="2" y="2" width="{w - 4}" height="52" fill="{bg}" stroke="{INK}" stroke-width="4"/>' + MONO.draw(label, w / 2, 35, 20, fg, 'middle'))


def fetch():
    body = json.dumps({'query': QUERY, 'variables': {'user': USER, 'merged': f'author:{USER} is:pr is:merged is:public -user:{USER}'}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', body, {'Authorization': 'bearer ' + os.environ['GITHUB_TOKEN']})
    return json.load(urllib.request.urlopen(req))


def main():
    data = (json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch())['data']
    weeks = data['user']['contributionsCollection']['contributionCalendar']['weeks']
    days = {dt.date.fromisoformat(d['date']): d['contributionCount'] for w in weeks for d in w['contributionDays']}
    merged = Counter(n['repository']['nameWithOwner'] for n in data['search']['nodes']).most_common(7)

    files = {'city': hero(days, False), 'city-phone': hero(days, True), 'city-night': hero(days, False, True), 'city-phone-night': hero(days, True, True), 'linkedin': button('LinkedIn', INK, '#fff'), 'email': button('Email me', ORANGE[0], INK), **projects()}
    street = ''
    for i, (repo, n) in enumerate(merged):
        files[f'street-{i + 1}'] = shop(repo.split('/')[1], n, i, merged[0][1])
        street += f'<a href="https://github.com/{repo}/pulls?q=is%3Apr+is%3Amerged+author%3A{USER}"><img src="img/street-{i + 1}.svg" width="97" alt="{repo}: {n} merged"></a>'
    for name, text in files.items():
        with open(f'{HERE}/img/{name}.svg', 'w', encoding='utf-8', newline='\n') as f: f.write(text)

    # links are kept on one line with no spaces, so the buildings stand side by side
    path = HERE + '/README.md'
    readme = open(path, encoding='utf-8').read()
    readme = re.sub(r'(<!-- street -->).*?(<!-- /street -->)', lambda m: f'{m[1]}\n<p align="center">{street}</p>\n{m[2]}', readme, flags=re.S)
    with open(path, 'w', encoding='utf-8', newline='\n') as f: f.write(readme)


main()
