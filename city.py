"""Draws the profile images from GitHub data, in the style of yagnik-trivedi.vercel.app.
Run every 2 hours by .github/workflows/city.yml.

python city.py               fetch live data (needs GITHUB_TOKEN)
python city.py sample.json   use a saved GraphQL answer
"""
import datetime as dt, json, math, os, re, sys, urllib.request
from collections import Counter
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

USER = 'Yagnik-Trivedi'
HERE = os.path.dirname(os.path.abspath(__file__))
QUERY = '''query($user: String!, $merged: String!) {
  user(login: $user) { contributionsCollection { contributionCalendar { weeks { contributionDays { date contributionCount } } } } }
  search(query: $merged, type: ISSUE, first: 100) { nodes { ... on PullRequest { repository { nameWithOwner } } } }
}'''


def palette(text):
    return dict(pair.split(':') for pair in text.split())


# The website's palettes (app/globals.css). Drawings use names like var(--sky); paint() swaps in the colours.
DAY = palette('''sky:#BFE3F0 ink:#1F2A33 soft:#43525E cloud:#FFFFFF btn:#1F2A33 on-btn:#FFFFFF
  road:#FBF1DC edge1:#8C5A3C edge2:#6E432B lot:#E6D3A8 lot1:#C9B07E lot2:#B59A68 paint:#C7A56B leaf1:#5E8F5A leaf2:#86B374
  a0:#FFF8EA a1:#EBDCC0 a2:#D6C19C b0:#F7DDB5 b1:#E3BC86 b2:#CB9F68 c0:#F2B183 c1:#DD8A58 c2:#C06F40
  d0:#E07F55 d1:#C25C37 d2:#A04627 e0:#B5492F e1:#94341F e2:#752615 now0:#FFC94D now1:#F5A915 now2:#D98A00
  win-a:#7FA9BC win-b:#5C3A28 win-c:#FFE9B8 win-now:#6B3D00 off:1''')
NIGHT = DAY | palette('''sky:#0F1D27 ink:#FFF1D9 soft:#B9C6CC cloud:#1B303D btn:#FFF1D9 on-btn:#1F2A33
  road:#2A4350 edge1:#0A141B edge2:#060D12 lot:#1E3541 lot1:#162933 lot2:#112029 paint:#5D7E8D leaf1:#1F4A44 leaf2:#2E635A
  a0:#4E6F7E a1:#3A5766 a2:#2C4553 b0:#46677A b1:#324E5F b2:#253D4C c0:#3D5B70 c1:#2A4457 c2:#1E3444
  d0:#8A4A36 d1:#673223 d2:#4C2317 e0:#A5432B e1:#7C2D1A e2:#5C1F10
  win-a:#FFD978 win-b:#FFCB57 win-c:#FFD978 win-now:#5A3000 off:.28''')
STYLE = '''<style>
.off{opacity:var(--off)}
.up{animation:up .9s cubic-bezier(.2,.9,.3,1) backwards}@keyframes up{from{transform:scaleY(0)}}
.in{animation:in .4s 1.7s backwards}@keyframes in{from{opacity:0}}
.blink{animation:blink 7s steps(1) infinite}@keyframes blink{61%,85%{opacity:.12}86%{opacity:1}}
.car{animation:car 18s linear infinite}@keyframes car{0%{transform:none;opacity:0}4%,96%{opacity:1}100%{transform:var(--to);opacity:0}}
.letter{animation:letter 7s ease-in-out infinite}@keyframes letter{0%,100%{transform:translate(-62px,-14px)}25%,75%{transform:none}50%{transform:translate(62px,-14px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.car{display:none}}
</style>'''


def paint(w, h, label, body, theme):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">{STYLE}<rect width="{w}" height="{h}" fill="var(--sky)"/>{body}</svg>\n'
    return re.sub(r'var\(--([\w-]+)\)', lambda m: theme.get(m[1], m[0]), svg)


def rnd(a, b):
    x = math.sin(a * 127.1 + b * 311.7) * 43758.5453
    return x - math.floor(x)


# Letters are drawn as shapes, so they look the same wherever GitHub shows the image.
class Font:
    def __init__(self, path):
        f = TTFont(path)
        self.cmap, self.glyphs, self.upm = f.getBestCmap(), f.getGlyphSet(), f['head'].unitsPerEm

    def width(self, s, size, track=0):
        return sum(self.glyphs[self.cmap[ord(c)]].width * size / self.upm + track * size for c in s)

    def draw(self, s, x, y, size, fill, anchor='start', track=0, extra=''):
        k = size / self.upm
        x -= self.width(s, size, track) * {'start': 0, 'middle': .5}[anchor]
        pen = SVGPathPen(self.glyphs, lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
        for c in s:
            g = self.glyphs[self.cmap[ord(c)]]
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += g.width * k + track * size
        return f'<path d="{pen.getCommands()}" fill="var(--{fill})" {extra}/>'


BOLD, TEXT = Font(HERE + '/fonts/Sora-800.ttf'), Font(HERE + '/fonts/Sora-600.ttf')


class Iso:
    """The website's drawing kit (app/lib/iso.ts): x runs down-right, y runs down-left, z is up."""

    def __init__(self, cx, cy, tw):
        self.cx, self.cy, self.tw = cx, cy, tw

    def p(self, x, y, z=0):
        return self.cx + (x - y) * self.tw / 2, self.cy + (x + y) * self.tw / 4 - z

    def d(self, *pts):
        return 'M' + 'L'.join(f'{a:.1f} {b:.1f}' for a, b in (self.p(*q) for q in pts)) + 'z'

    def poly(self, fill, *pts, extra=''):
        return f'<path d="{self.d(*pts)}" fill="var(--{fill})" {extra}/>'

    def box(self, x, y, w, d, z, h, c):
        t = z + h
        roof, right, left = c if isinstance(c, tuple) else (c + '0', c + '1', c + '2')
        return (self.poly(left, (x, y + d, z), (x + w, y + d, z), (x + w, y + d, t), (x, y + d, t))
                + self.poly(right, (x + w, y, z), (x + w, y + d, z), (x + w, y + d, t), (x + w, y, t))
                + self.poly(roof, (x, y, t), (x + w, y, t), (x + w, y + d, t), (x, y + d, t)))

    def windows(self, x, y, w, z0, z1, n, fill, seed, size=1):
        step = .52 / n * w
        dx, dy, tall = step * self.tw / 2, step * self.tw / 4, 4.8 * size
        paths, z, q = {True: '', False: ''}, z0 + 5 * size, 0
        while z + 6 * size < z1:
            for k in range(n):
                a = (k + .24) / n * w
                for lit, pt, sx in ((rnd(seed + k, q) < .55, (x + a, y + w, z), 1), (rnd(seed + k + 9, q) < .5, (x + w, y + a, z), -1)):
                    px, py = self.p(*pt)
                    paths[lit] += f'M{px:.1f} {py:.1f}l{sx * dx:.1f} {dy:.1f}v{-tall:.1f}l{-sx * dx:.1f} {-dy:.1f}z'
            z, q = z + 9.5 * size, q + 1
        return f'<path d="{paths[True]}" fill="var(--{fill})"/><path class="off" d="{paths[False]}" fill="var(--{fill})"/>'

    def tree(self, x, y, s):
        a, b = self.p(x, y)
        return (f'<path d="M{a:.1f} {b:.1f}v{-s:.1f}" stroke="#7A5A2B" stroke-width="{s * .25:.1f}"/><circle cx="{a:.1f}" cy="{b - s * 1.6:.1f}" r="{s:.1f}" fill="var(--leaf1)"/>'
                f'<circle cx="{a + s * .24:.1f}" cy="{b - s * 1.9:.1f}" r="{s * .6:.1f}" fill="var(--leaf2)"/>')


def city(days, phone, theme):
    """The website's hero: 12 calendar months, 4 across and 3 deep, one building per active day."""
    last = max(days)
    months = [((last.year * 12 + last.month - 1 - k) // 12, (last.year * 12 + last.month - 1 - k) % 12 + 1) for k in range(11, -1, -1)]
    active = {d: n for d, n in days.items() if n and (d.year, d.month) in months}
    peak, latest, top = max(active, key=active.get), max(active), max(active.values())

    W, H, cx, cy, tw = (640, 800, 257, 450, 22) if phone else (1200, 830, 500, 238, 40)
    iso, k, GAP = Iso(cx, cy, tw), tw / 41, 1.45
    LX, LY = 4 * 7 + 3 * GAP, 3 * 6 + 2 * GAP
    if theme is NIGHT:
        # stars stay clear of the text
        free = lambda x, y: y > 350 if phone else (x > 1000 or (y > 170 and x > 560))
        stars = [(rnd(i, 1) * W, rnd(i, 2) * H * .6, 1 + rnd(i, 3) * 1.6) for i in range(80)]
        moon = (560, 390, 26) if phone else (1105, 92, 38)
        out = '<g fill="#FFF1D9">' + ''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}"/>' for x, y, r in stars + [moon] if free(x, y)) + '</g>'
    else:
        out = f'<path transform="translate({"430 385) scale(.5" if phone else "870 205) scale(.9"})" d="M0 52h52v-26h40v-26h92v26h52v26h46v26h-282z" fill="var(--cloud)"/>'
    out += iso.box(-.7, -.7, LX + 1.4, LY + 2.1, -34 * k, 34 * k, ('road', 'edge1', 'edge2'))
    rows = [[], [], []]
    for m, (yr, mo) in enumerate(months):
        ox, oy, first = (m % 4) * (7 + GAP), (m // 4) * (6 + GAP), dt.date(yr, mo, 1)
        out += iso.box(ox - .1, oy - .1, 7.2, 6.2, 0, 3 * k, ('lot', 'lot1', 'lot2'))
        u, (a, b) = tw / 100, iso.p(ox + .1, oy + 7.15)
        out += BOLD.draw(f'{first:%b}'.upper(), 0, 0, 92, 'paint', extra=f'transform="matrix({u / 2:.4f} {u / 4:.4f} {-u / 2:.4f} {u / 4:.4f} {a:.1f} {b:.1f})"')
        lead, d = first.isoweekday() % 7, first
        while d.month == mo:
            rows[m // 4].append((ox + (lead + d.day - 1) % 7, oy + (lead + d.day - 1) // 7, d))
            d += dt.timedelta(1)

    flags = ''
    for r, row in enumerate(rows):
        for x, y, d in sorted(row, key=lambda c: (c[0] + c[1], c[0])):
            n, q, q2 = days.get(d, 0), rnd(d.day, d.month), rnd(d.month + 5, d.day)
            if d > last:
                out += iso.poly('road', (x + .12, y + .12, 3 * k), (x + .88, y + .12, 3 * k), (x + .88, y + .88, 3 * k), (x + .12, y + .88, 3 * k), extra='stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="4 3"')
                continue
            if not n:
                if q < .42: out += iso.tree(x + .3 + .4 * q2, y + .3 + .8 * q, (6 + 2.5 * q2) * k)
                continue
            tier = sum(n >= t for t in (3, 6, 15, 30))
            c, win = ('now', 'win-now') if d == latest else ('abcde'[tier], 'win-' + 'aabcc'[tier])
            h, m = (12 + 330 * math.sqrt(n / top)) * k, .08 + .06 * q2
            w, z, two, seed = 1 - 2 * m, 3 * k, tier >= 3 and q > .3, d.month * 40 + d.day
            h1 = h * .74 if two else h
            g = iso.box(x + m, y + m, w, w, z, h1, c) + iso.windows(x + m, y + m, w, z, z + h1, 3, win, seed, k)
            if two:
                g += iso.box(x + m + w * .16, y + m + w * .16, w * .68, w * .68, z + h1, h - h1, c) + iso.windows(x + m + w * .16, y + m + w * .16, w * .68, z + h1, z + h, 2, win, seed + 40, k)
            gx, gy = iso.p(x + .5, y + 1)
            out += f'<g class="up" style="transform-origin:{gx:.0f}px {gy:.0f}px;animation-delay:{(x + y) * .02:.2f}s">{g}</g>'
            if d in (peak, latest):
                px, py = iso.p(x + .5, y + .5, z + h)
                s, fs, left = f'{n:,} on {d.day} {d:%b}', 17, d == peak and d != latest
                bg, fg = ('btn', 'on-btn') if left else ('now0', 'win-now')
                fw = TEXT.width(s, fs) + 24
                fx = px + 1.5 - fw if left else px - 1.5
                flags += f'<g class="in"><path d="M{px - 1.5:.1f} {py:.1f}v-34h3v34z M{fx:.1f} {py - 68:.1f}h{fw:.1f}v35h{-fw:.1f}z" fill="var(--{bg})"/>{TEXT.draw(s, fx + 12, py - 44.5, fs, fg)}</g>'
        # cars on the street in front of this row, hidden by the next row's buildings
        for j in range(2):
            (x0, y0), (x1, y1) = iso.p(0 if j else LX, 0), iso.p(LX if j else 0, 0)
            car = iso.box(0 if j else LX, r * (6 + GAP) + 6.35 + .5 * j, .62, .27, 0, 7 * k, 'now' if (r + j) % 2 else 'a')
            out += f'<g class="car" style="--to:translate({x1 - x0:.0f}px,{y1 - y0:.0f}px);animation-delay:-{r * 5 + j * 8}s">{car}</g>'

    total = f'{sum(active.values()):,} contributions since {dt.date(*months[0], 1):%B %Y}.'
    if phone:
        title, lines = ["Hi, I'm", 'Yagnik.'], ['One building for every', 'day I showed up.', total]
    else:
        title, lines = ["Hi, I'm Yagnik."], ['One building for every day I showed up.', total]
    x, y, size, step, small, gap = (34, 112, 100, 92, 23, 34) if phone else (54, 124, 112, 0, 20, 31)
    for i, s in enumerate(title): out += BOLD.draw(s, x - 4, y + i * step, size, 'ink', track=-.05)
    for i, s in enumerate(lines): out += TEXT.draw(s, x, y + step + (58 if phone else 50) + i * gap, small, 'soft')
    return paint(W, H, f'Hi, I am Yagnik. A city with one building for each day I was active on GitHub. {total}', out + flags, theme)


# picture in art/<slug>.txt, then the title and up to three short lines
LANDMARKS = {
    'twine': ('Twine', ['Two AI agents have the', 'first chat, then write you', 'an honest letter.']),
    'pk-sompura': ('PK Sompura', ['The website for a temple', 'architecture firm in', 'Palitana.']),
    'privacy-toolkit': ('Privacy Toolkit', ['Clean photos and links', 'before you share them. Send', 'notes that burn.']),
    'shilpshastra': ('Shilpshastra', ['A desktop app for temple', 'measurements, in client', 'use.']),
    'documind': ('DocuMind', ['Ask your documents. Get', 'answers that cite the', 'exact page.']),
    'sitetailor': ('SiteTailor', ['Describe a business, get a', 'website. The AI runs on', 'your own computer.']),
    'kaagazkit': ('KaagazKit', ['Checklists and correctly', 'sized files for Indian', 'government forms.']),
    'temple-cad': ('Temple CAD', ['Turns AutoCAD drawings of', 'temples into 3D files for', 'carving. In progress.']),
    'bluesync': ('BlueSync', ["One laptop's audio, in", 'sync on several devices.', 'In progress.']),
    'ball-possession': ('Ball possession', ['Which team has the ball?', '32nd of 759 entries at', 'More than a Hack 2027.']),
    'route-optimization': ('Route optimization', ['Finds routes on real road', 'networks. Course project,', 'team of 5.']),
    'empty-lot': ('Empty lot', ['This plot is free. Your', 'project could be the next', 'building.']),
}


def landmark(slug, theme):
    title, lines = LANDMARKS[slug]
    art = open(f'{HERE}/art/{slug}.txt', encoding='utf-8').read().strip()
    out = f'<g transform="translate(0 6)">{art}</g>' + BOLD.draw(title, 26, 406, 38, 'ink', track=-.03)
    out += ''.join(TEXT.draw(s, 26, 444 + i * 32, 25, 'soft') for i, s in enumerate(lines))
    return paint(420, 532, f'{title}. {" ".join(lines)}', out, theme)


def tower(name, floors, seed, most, theme):
    """The website's open source street: one floor per merged pull request, over a shop."""
    FLOOR, SHOP = 25, 34
    H = SHOP + most * FLOOR + 72 + 52
    k = Iso(60, H - 52 - 64, 100)
    c = 'dbeca'[seed % 5]
    win = 'win-a' if c in 'ab' else 'win-c'
    out = k.box(0, 0, 1, 1, -12, 12, ('lot', 'lot1', 'lot2')) + k.box(.12, .12, .76, .76, 0, SHOP, 'a')
    out += k.poly('edge1', (.2, .88, 0), (.4, .88, 0), (.4, .88, 22), (.2, .88, 22))
    out += k.poly('win-c', (.48, .88, 6), (.82, .88, 6), (.82, .88, 21), (.48, .88, 21)) + k.poly('win-c', (.88, .2, 6), (.88, .8, 6), (.88, .8, 21), (.88, .2, 21))
    out += k.poly('d1', (.12, .88, 30), (.88, .88, 30), (.88, 1, 22), (.12, 1, 22)) + k.poly('d0', (.88, .12, 30), (.88, .88, 30), (1, .88, 22), (1, .12, 22))
    for i in range(floors):
        z = SHOP + i * FLOOR
        out += k.box(.17, .17, .66, .66, z, FLOOR - 4, c) + k.windows(.17, .17, .66, z + 1, z + FLOOR, 4, win, seed * 9 + i * 5, 1.7) + k.box(.14, .14, .72, .72, z + FLOOR - 4, 4, c)
    size = min(15, 15 * 112 / TEXT.width(name, 15))
    out += TEXT.draw(name, 60, H - 30, size, 'ink', 'middle') + TEXT.draw(f'{floors} merged', 60, H - 11, 13, 'soft', 'middle')
    return paint(120, H, f'{name}: {floors} merged pull requests', out, theme)


def button(label, main):
    w = round(TEXT.width(label, 20) + 52)
    fill, ink = ('now0', 'win-now') if main else ('b0', 'win-b')
    return paint(w, 52, label, f'<rect width="{w}" height="52" fill="var(--{fill})"/>' + TEXT.draw(label, w / 2, 33, 20, ink, 'middle'), DAY)


def fetch():
    body = json.dumps({'query': QUERY, 'variables': {'user': USER, 'merged': f'author:{USER} is:pr is:merged is:public -user:{USER}'}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', body, {'Authorization': 'bearer ' + os.environ['GITHUB_TOKEN']})
    return json.load(urllib.request.urlopen(req))


def picture(name, attrs):
    return f'<picture><source media="(prefers-color-scheme: dark)" srcset="img/{name}-night.svg"><img src="img/{name}.svg" {attrs}></picture>'


def main():
    data = (json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch())['data']
    weeks = data['user']['contributionsCollection']['contributionCalendar']['weeks']
    days = {dt.date.fromisoformat(d['date']): d['contributionCount'] for w in weeks for d in w['contributionDays']}
    merged = Counter(n['repository']['nameWithOwner'] for n in data['search']['nodes'])
    shown = merged.most_common(7)

    files = {label.lower(): button(name, label == 'website') for label, name in (('website', 'My website'), ('resume', 'Résumé'), ('linkedin', 'LinkedIn'), ('email', 'Email me'))}
    for theme, end in ((DAY, ''), (NIGHT, '-night')):
        files |= {'city' + end: city(days, False, theme), 'city-phone' + end: city(days, True, theme)}
        files |= {slug + end: landmark(slug, theme) for slug in LANDMARKS}
        files |= {f'street-{repo.split("/")[1]}{end}': tower(repo.split('/')[1], n, i, shown[0][1], theme) for i, (repo, n) in enumerate(shown)}
    for name, text in files.items():
        with open(f'{HERE}/img/{name}.svg', 'w', encoding='utf-8', newline='\n') as f: f.write(text)

    # links are kept on one line with no spaces, so the buildings stand side by side
    street = ''.join(f'<a href="https://github.com/{repo}/pulls?q=is%3Apr+is%3Amerged+author%3A{USER}">' + picture('street-' + repo.split('/')[1], f'width="87" alt="{repo}: {n} merged"') + '</a>' for repo, n in shown)
    block = f'## Open source contributions\n\n{merged.total()} pull requests merged into external projects. Each floor represents one merged pull request. Select a building to view them.\n\n<p align="center">{street}</p>'
    path = HERE + '/README.md'
    readme = open(path, encoding='utf-8').read()
    readme = re.sub(r'(<!-- street -->).*?(<!-- /street -->)', lambda m: f'{m[1]}\n{block}\n{m[2]}', readme, flags=re.S)
    with open(path, 'w', encoding='utf-8', newline='\n') as f: f.write(readme)


if __name__ == '__main__':
    main()
