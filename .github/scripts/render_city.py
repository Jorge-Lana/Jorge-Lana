"""Render a self-contained night city from the pinned, validated GitWorld SVG.

No API requests, credentials, scripts or external assets. Heights retain the
upstream logarithmic weekly peak scale; they cannot recover exact weekly counts.
"""

import math
import re
import sys
import xml.etree.ElementTree as ET
from itertools import takewhile
from pathlib import Path


NS = "{http://www.w3.org/2000/svg}"


def load_activity(source: Path) -> tuple[list[int], int]:
    if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= 1024 * 1024:
        raise ValueError("Expected a bounded regular, validated flat SVG")
    svg = source.read_text(encoding="utf-8")
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?", svg, re.IGNORECASE):
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(svg)
    if (root.tag != NS + "svg" or root.get("viewBox") != "0 0 900 260"
            or root.get("width") != "900" or root.get("height") != "260"):
        raise ValueError("Expected the pinned flat renderer's dimensions")
    totals = re.findall(r"Jorge-Lana's GitWorld · ([0-9]+) contributions", " ".join(root.itertext()))
    if len(totals) != 1 or int(totals[0]) > 10**9:
        raise ValueError("Missing or invalid contribution identity/total")
    heights = [0] * 52
    seen = set()
    for element in root.iter(NS + "g"):
        if "col" not in element.get("class", "").split():
            continue
        index = element.get("data-week", "")
        if not re.fullmatch(r"[0-9]+", index) or not 0 <= int(index) < 52 or int(index) in seen:
            raise ValueError("Invalid or duplicate weekly column")
        body = element.find(NS + "rect")
        height = body.get("height", "") if body is not None else ""
        if not re.fullmatch(r"[0-9]+", height) or not 11 <= int(height) <= 140:
            raise ValueError("Invalid pinned building height")
        seen.add(int(index))
        heights[int(index)] = int(height)
    return heights, int(totals[0])


REAR_ROAD, FRONT_ROAD = 0, 315
SCALE_X, SCALE_Y = .94, .33
GOLD = "#ffcb77"
MINT = "#65f7dc"


def project(u: float, v: float, z: float = 0) -> tuple[float, float]:
    return 486 + (u - v) * SCALE_X, 265 + (u + v) * SCALE_Y - z


def points(vertices) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in vertices)


def polygon(vertices, fill: str, extra: str = "") -> str:
    return f'<polygon points="{points(vertices)}" fill="{fill}" {extra}/>'


def world_line(start, end, color: str, width: float = 1, extra: str = "") -> str:
    segment = points([project(*start), project(*end)])
    return f'<path d="M{segment}" stroke="{color}" stroke-width="{width}" {extra}/>'


def rectangle(u, v, w, d, z=0):
    return [project(u, v, z), project(u+w, v, z), project(u+w, v+d, z), project(u, v+d, z)]


def block(u, v, w, d, bottom, top, left, right, roof) -> str:
    """Draw just the two visible faces and the roof of a solid."""
    _, b, c, e = rectangle(u, v, w, d, bottom)
    rim = rectangle(u, v, w, d, top)
    return (polygon([e, c, rim[2], rim[3]], left)
            + polygon([b, c, rim[2], rim[1]], right)
            + polygon(rim, roof))


def peak_color(intensity: int) -> str:
    if not intensity:
        return "#364668"
    if intensity < 55:
        return "#ab9bff"
    if intensity < 100:
        return "#70caff"
    return MINT


def windows(u, v, w, d, height, week, style, accent) -> str:
    """Batch panes by lighting circuit so dense calendars stay small."""
    panes = [[], [], [], []]
    floors = max(2, int((height - 6) / 8))
    for face, span in enumerate((w, d)):
        columns = (4, 2, 3, 5)[style]
        pitch = (span - 4) / columns
        for floor in range(floors):
            z = 6 + floor * (height - 9) / floors
            for col in range(columns):
                position = 2 + col * pitch
                if face:
                    x, y = project(u+w, v+position, z)
                else:
                    x, y = project(u+position, v+d, z)
                # Keep the pane edges parallel to the world axes.
                width = pitch * (.52, .85, .7, .46)[style]
                height_px = (4, 2.7, 3.5, 5.2)[style]
                dx = width * (-SCALE_X if face else SCALE_X)
                dy = width * SCALE_Y
                code = (week*17 + floor*11 + col*7 + face*3 + floor*col) % 19
                circuit = 0 if code < 9 else 1 if code < 15 else 2 if code < 18 else 3
                panes[circuit].append(f"M{x:.1f},{y:.1f}v-{height_px}l{dx:.1f},{dy:.1f}v{height_px}Z")
    return "".join(
        f'<path d="{"".join(group)}" fill="{color}" {attrs}/>'
        for group, color, attrs in zip(
            panes, ("#101432", accent, "#e3efff", "#ffca8c"),
            ('opacity=".68"', '', f'class="light window" style="animation-delay:-{week%13}s"', '')
        ) if group
    )


def tower(u: float, v: float, height: float, week: int, accent: str) -> str:
    # Fit a service penthouse, a glass crown or a stepped roof inside the
    # same activity-derived height. Aerials are decorative.
    style = week % 4
    w, d = ((29, 29), (31, 37), (30, 32), (23, 35))[style]
    u, v = u + (30-w)/2, v + (38-d)/2
    body = height - min(height*.26, (6, 3, 19, 10)[style])
    parts = [
        polygon([project(u, v+d), project(u+w, v), project(u+w+16, v+15),
                 project(u+w+13, v+d+7), project(u+14, v+d+7)], "#060b21", 'opacity=".6"'),
        block(u, v, w, d, 0, body, "url(#glass)", "url(#shade)", "#566498"),
        windows(u, v, w, d, body, week, style, accent),
        world_line((u+w, v+d, 0), (u+w, v+d, body), "#758ad0", .9),
        polygon(rectangle(u, v, w, d, body), "none", f'stroke="{accent}" stroke-width="1.6"'),
    ]
    if style in (0, 3):
        for x in (u+1, u+w-1):
            parts.append(world_line((x, v+d, body*.24), (x, v+d, body-1), accent, 1.3))
    elif style == 1:
        for z in range(12, int(body-4), 24):
            parts.append(world_line((u, v+d, z), (u+w, v+d, z), "#758bd0", 1.4))
            parts.append(world_line((u+w, v+d, z), (u+w, v, z), "#415582", 1.4))
    inset = (7, 2, 4, 5)[style]
    parts.append(block(u+inset, v+inset, w-2*inset, d-2*inset, body, height,
                       "#455982", "#253461", "#7686ba"))
    if style == 2:
        parts.append(polygon(rectangle(u+inset, v+inset, w-2*inset, d-2*inset, height),
                             "none", f'stroke="{accent}" stroke-width="1.6"'))
    if height > 100 and style != 1:
        z = height + (22 if style == 3 else 14)
        a, b = u+w/2, v+d/2
        parts.append(world_line((a, b, height), (a, b, z), "#a5bce7", 1.2))
        x, y = project(a, b, z)
        parts.append(f'<circle class="light beacon" cx="{x:.1f}" cy="{y:.1f}" r="2.3" fill="#ff91ae" filter="url(#glow)"/>')
    return "".join(parts)


def tree(u, v, seed) -> str:
    x, y = project(u, v)
    h = 12 + seed * 7 % 15
    left, right = (("#ac78b1", "#704c96") if seed % 11 == 0 else
                   ("#4db9a1", "#207e7d") if seed % 3 else ("#32a19b", "#1a656c"))
    return (f'<ellipse cx="{x+2:.1f}" cy="{y:.1f}" rx="8" ry="2.8" fill="#08182c"/>'
            + world_line((u, v, 0), (u, v, 9), "#a09184", 1.7)
            + polygon([(x, y-h), (x-7, y-7), (x, y-4)], left)
            + polygon([(x, y-h), (x+7, y-7), (x, y-4)], right))


def park(u, v, week) -> str:
    parts = [polygon(rectangle(u, v, 30, 38), "#173f4b"),
             world_line((u, v+17, 0), (u+30, v+17, 0), "#527881", 2.3)]
    if week % 4 == 0:
        parts.append(polygon(rectangle(u+3, v+21, 23, 14), "#2182a0", 'stroke="#58bac3"'))
        parts.append(world_line((u+6, v+29, 0), (u+13, v+29, 0), "#77d3dd"))
    else:
        parts.append(tree(u+6, v+30, week+3))
    parts.append(tree(u+9, v+8, week))
    parts.append(tree(u+23, v+12, week+7))
    return "".join(parts)


def lot(week: int, intensity: int) -> str:
    row, column = divmod(week, 13)
    u, v = 10 + column * 48, 13 + row * 78
    latest = week == 51
    rim = GOLD if latest else "#3d5677"
    parts = [polygon(rectangle(u-4, v-4, 38, 46), "#182f45",
                     f'stroke="{rim}" stroke-width="{2.5 if latest else .8}"')]
    if intensity:
        height = 25 + (intensity - 10) / 130 * 150
        parts.append(tower(u, v, height, week, GOLD if latest else peak_color(intensity)))
    else:
        parts.append(park(u, v, week))
    if latest:
        # Keep the marker outside the building silhouettes, even for a park.
        x, y = project(u+34, v+19, 2)
        parts.append(f'<g class="latest"><path d="M{x:.1f},{y:.1f}l44,31h24" fill="none" stroke="{GOLD}" stroke-width="1.5"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{GOLD}" filter="url(#glow)"/>'
                     f'<text x="{x+77:.1f}" y="{y+36:.1f}" font-family="monospace" font-size="16" '
                     f'font-weight="700" fill="{GOLD}" letter-spacing="1.6">LATEST</text></g>')
    return f'<g class="lot" data-week="{week}" data-intensity="{intensity}">{"".join(parts)}</g>'


def skyline() -> str:
    """Distant silhouettes and reflections sit behind the 52 data lots."""
    parts = []
    for i in range(88):
        x, y = 20 + (i * 173) % 1160, 106 + (i * 71) % 162
        parts.append(f'<circle class="light star" cx="{x}" cy="{y}" r="{1.4 if i%6==0 else .8}" '
                     f'fill="#c3d4ff" style="animation-delay:-{i%13}s"/>')
    parts.append('''<circle cx="999" cy="182" r="58" fill="#c3caff" filter="url(#haze)" opacity=".26"/>
<path d="M1015 146A39 39 0 1 0 1035 195A34 34 0 0 1 1015 146Z" fill="#f6f0ff"/>
<path d="M69 179h124l65 4H126ZM912 199h133l-51 4h-127ZM1002 213h119l39 3h-128Z" fill="#aca0e4" opacity=".32"/>''')
    # The back layer fades into the sky. Reflections end well above the timeline.
    for layer, (count, color) in enumerate(((54, "#373765"), (38, "#1b2048"))):
        for i in range(count):
            x = i * 1200 // count
            w = 1200 // count - 3
            h = 24 + (i * (53 + i) + 17 * layer) % (103 - 26 * layer)
            y = 338 - h
            parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
            if i % 3 == 0:
                parts.append(f'<path d="M{x+5} {y}v-9h{w-10}v9Z" fill="{color}"/>')
                parts.append(f'<path d="M{x+10} {y-9}v-12" stroke="{color}" stroke-width="1.5"/>')
            if layer:
                parts.append(f'<path d="M{x+6} {y+7}v{h-12}M{x+w-7} {y+12}v{h-18}" '
                             f'stroke="#8c91ca" stroke-width="3" stroke-dasharray="2 6" opacity=".4"/>')
    parts.append('<rect x="0" y="338" width="1200" height="192" fill="url(#water)"/>')
    for i in range(105):
        x, y = 8 + i*151 % 1154, 342 + (i*73 % 91)
        parts.append(f'<path d="M{x} {y}h{6+i%25}" stroke="#a7aaff" opacity="{.33 if i%5 else .1}"/>')
    return "".join(parts)


def island() -> str:
    roof = rectangle(-34, -30, 694, 387)
    base = rectangle(-34, -30, 694, 387, -19)
    parts = [
        polygon([roof[1], roof[2], base[2], base[1]], "#252f57"),
        polygon([roof[2], roof[3], base[3], base[2]], "#101938"),
        polygon(roof, "url(#ground)", 'stroke="#687da9" stroke-width="1.2"'),
        world_line((-33, 357, -5), (660, 357, -5), "#675ddd", 2),
        world_line((660, 357, -5), (660, -30, -5), "#65bedb", 2),
    ]
    for u in range(0, 625, 48):
        parts.append(world_line((u, -22, 1), (u, 316, 1), "#364568", 1))
    for v in (REAR_ROAD, 64, 142, 220, 301, FRONT_ROAD):
        parts.append(world_line((-24, v, 1), (652, v, 1), "#0a1229", 9, 'class="street"'))
        parts.append(world_line((-24, v, 1), (652, v, 1), "#7082a8", .9, 'stroke-dasharray="5 10"'))
    for u in range(-10, 652, 96):
        for v in (-12, 326):
            x, y = project(u, v, 15)
            parts.append(world_line((u, v, 0), (u, v, 15), "#8896bc", 1.2))
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="#ffe0a6" filter="url(#glow)"/>')
    return "".join(parts)


def vehicle(kind: str, start, end, duration: int, body: str) -> str:
    """Anchor the vehicle on its lane even in viewers without SMIL."""
    x, y = project(*start)
    x2, y2 = project(*end)
    angle = math.degrees(math.atan2(y2-y, x2-x))
    distance = math.hypot(x2-x, y2-y)
    return (f'<g class="moving {kind}" transform="translate({x:.2f} {y:.2f}) rotate({angle:.3f})">'
            f'<g><animateMotion dur="{duration}s" repeatCount="indefinite" path="M0 0H{distance:.2f}"/>'
            f'{body}</g></g>')


def traffic(road: int, reverse: bool) -> str:
    # Use the road's actual projected centerline, including its elevation.
    start, end = (-15, road, 1), (643, road, 1)
    if reverse:
        start, end = end, start
    car = '''
<rect x="-7" y="-3" width="14" height="6" rx="2" fill="#b5aeff"/>
<rect x="-4" y="-2" width="7" height="4" rx="1" fill="#32456c"/>
<path d="M6 -2v4" stroke="#c1ffef" stroke-width="2"/>
<path d="M-6 -2v4" stroke="#ff816f" stroke-width="1.5"/>'''
    return vehicle("traffic", start, end, 23 if reverse else 19, car)


def railway() -> str:
    parts = []
    for v in (337, 345):
        parts.append(world_line((-28, v, 2), (652, v, 2), "#98a4c7", 1.1))
    for u in range(-24, 652, 14):
        parts.append(world_line((u, 335, 2), (u, 347, 2), "#475378", 1.8))
    # Leave room on the track for the entire train at both ends of the path.
    cars = []
    for x in (-73, -47, -21):
        cars.append(f'<rect x="{x}" y="-7" width="24" height="10" rx="2" fill="#e4eaff"/>'
                    f'<rect x="{x+1}" y="-5" width="22" height="5" fill="#32456b"/>'
                    f'<path d="M{x+3} -2.5h18" stroke="#77fff0" stroke-width="3" stroke-dasharray="3 2"/>'
                    f'<path d="M{x+1} 1h22" stroke="#e763a0" stroke-width="1.5"/>')
    cars.append('<circle cx="4" cy="-2" r="2" fill="#d4fff9" filter="url(#glow)"/>')
    parts.append(vehicle("train", (52, 341, 5), (638, 341, 5), 28, "".join(cars)))
    return "".join(parts)


def timeline(heights: list[int]) -> str:
    """A second, unobstructed view of the same lots, oldest first."""
    parts = ['<g id="timeline" font-family="monospace" font-size="15" fill="#b3c6e8">']
    for i, value in enumerate(heights):
        x = 52 + i * 21 + (i // 13) * 3
        h = 5 if not value else 10 + round((value - 10) * 30 / 130)
        parts.append(f'<rect class="week" x="{x}" y="{665-h}" width="16" height="{h}" '
                     f'rx="2" fill="{peak_color(value)}"/>')
        if i == 51:
            parts.append(f'<rect x="{x-3}" y="{662-h}" width="22" height="{h+6}" rx="4" '
                         f'fill="none" stroke="{GOLD}" stroke-width="2"/>')
    parts.append(f'''<text x="52" y="696" letter-spacing="1.8">OLDEST</text>
<text x="1148" y="696" text-anchor="end" letter-spacing="1.8" fill="{GOLD}">LATEST</text>
<text x="440" y="696" letter-spacing="1.5">WEEKLY PEAK</text>
<path d="M582 683v15" stroke="#566588"/>
<text x="600" y="696">LOW</text><text x="714" y="696">HIGH</text>''')
    for index, level in enumerate((11, 70, 140)):
        parts.append(f'<rect x="{640+index*21}" y="684" width="16" height="12" rx="2" fill="{peak_color(level)}"/>')
    return "".join(parts) + "</g>"


def header(total: int, active: int, streak: int) -> str:
    # The total is the entire GitHub calendar, independently of the 52-lot window.
    parts = ['''<g font-family="Arial, sans-serif" fill="#eef4ff">
<path d="M52 62V43l9-4v23ZM65 62V28l9-4v38ZM78 62V37l9 4v21Z" fill="#65f7dc"/>
<text x="102" y="62" font-size="42" font-weight="700" letter-spacing="3">NIGHT CITY</text>
<text x="52" y="94" fill="#adbfe9" font-family="monospace" font-size="16" letter-spacing="2">JORGE LANA / GITHUB ACTIVITY</text>
<path d="M785 31v60M983 31v60" stroke="#334262" stroke-width="1.5"/>''']
    metrics = [
        (665, total, "CONTRIBUTIONS", "#eef4ff"),
        (884, f"{active} / 52", "ACTIVE WEEKS", MINT),
        (1079, streak, "WEEK STREAK", GOLD),
    ]
    for x, count, label, color in metrics:
        parts.append(f'<text x="{x}" y="61" text-anchor="middle" font-size="36" font-weight="700" fill="{color}">{count}</text>'
                     f'<text x="{x}" y="91" text-anchor="middle" font-family="monospace" letter-spacing="1.5" '
                     f'font-size="15" fill="#b2c4e6">{label}</text>')
    return "".join(parts) + "</g>"


def render_svg(heights: list[int], total: int) -> str:
    if (len(heights) != 52 or any(type(h) is not int or not (h == 0 or 11 <= h <= 140) for h in heights)
            or type(total) is not int or not 0 <= total <= 10**9):
        raise ValueError("Expected 52 bounded integer intensities and a contribution total")
    # Painter's order follows world depth. Compute the streak in calendar order.
    order = sorted(range(52), key=lambda i: (i % 13) * 48 + (i // 13) * 78)
    buildings = "".join(lot(i, heights[i]) for i in order)
    active = sum(h > 0 for h in heights)
    streak = sum(1 for _ in takewhile(bool, reversed(heights)))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="720" viewBox="0 0 1200 720" data-theme="dark-isometric-v1" id="night-city-v2" role="img" aria-label="Night City for Jorge-Lana. {total} calendar contributions. {active} active weeks of 52. Weekly streak: {streak}.">
<title>Night City — Jorge-Lana</title>
<desc>Jorge-Lana's GitWorld · {total} contributions across the GitHub calendar.
{active} of 52 weeks active. Consecutive active weeks ending at the latest lot: {streak}.
Towers and bars show relative weekly peaks. Parks indicate zero activity. The timeline runs from oldest to latest. The skyline is decorative.</desc>
<defs>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#080d23"/><stop offset="24%" stop-color="#222855"/><stop offset="47%" stop-color="#8c699f"/><stop offset="68%" stop-color="#0b142d"/><stop offset="100%" stop-color="#080f25"/></linearGradient>
<linearGradient id="water" x2="0" y2="1"><stop stop-color="#36376d"/><stop offset="60%" stop-color="#141e42"/><stop offset="100%" stop-color="#0b142d"/></linearGradient>
<linearGradient id="ground" x2="0" y2="1"><stop stop-color="#24375e"/><stop offset="100%" stop-color="#122041"/></linearGradient>
<linearGradient id="glass" x2="0" y2="1"><stop stop-color="#535baf"/><stop offset="100%" stop-color="#253660"/></linearGradient>
<linearGradient id="shade" x2="0" y2="1"><stop stop-color="#293b75"/><stop offset="100%" stop-color="#101d39"/></linearGradient>
<filter id="glow" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="2.5" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="haze" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="18"/></filter>
</defs>
<rect width="1200" height="720" rx="18" fill="url(#sky)"/>
{skyline()}
<ellipse cx="580" cy="464" rx="420" ry="108" fill="#040916" opacity=".7" filter="url(#haze)"/>
{island()}{traffic(REAR_ROAD, False)}
{buildings}
{traffic(FRONT_ROAD, True)}{railway()}
<g class="moving fog" opacity=".06" filter="url(#haze)"><ellipse cx="570" cy="337" rx="380" ry="14" fill="#9f9bdd"/><ellipse cx="550" cy="485" rx="220" ry="9" fill="#7e9bce"/></g>
{header(total, active, streak)}
{timeline(heights)}
<rect x=".5" y=".5" width="1199" height="719" rx="18" fill="none" stroke="#364669"/>
<style>
.star {{ animation: breathe 9s ease-in-out infinite alternate; }}
.window {{ animation: windows 19s ease-in-out infinite; }}
.beacon {{ animation: breathe 4s ease-in-out infinite alternate; }}
.fog {{ animation: mist 24s ease-in-out infinite alternate; }}
@keyframes breathe {{ from {{opacity:0.35}} to {{opacity:0.85}} }}
@keyframes windows {{ 0%,90%,100% {{opacity:0.85}} 94% {{opacity:0.35}} }}
@keyframes mist {{ from {{transform:translateX(-10px)}} to {{transform:translateX(12px)}} }}
@media (prefers-reduced-motion: reduce) {{ .moving {{display:none}} .light {{animation:none}} }}
</style>
</svg>
'''


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: render_city.py VALIDATED_FLAT.svg DARK.svg")
    activity, total = load_activity(Path(sys.argv[1]))
    output = Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_svg(activity, total), encoding="utf-8")
