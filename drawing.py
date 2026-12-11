# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The dance pictures (SVG) in Emkay's style, drawn from the step data.

    python tools/draw.py            # writes docs/steps.svg, a sheet of every dance

On the left the floor seen from above with two feet: where every step of
the dance goes, faint, with its count; the feet where they are now (the
one with your weight on it filled); the foot that moves lit, with an arrow
to where it goes, and the count big in the corner. On the right a dancing
figure with Emkay's face, its feet where the footprints are, the weight
shifting from foot to foot, the knees giving, the arms in the dance's hold.

A frame is the picture at one moment (`beat`: beats since the dance began).
The skill draws one a few times a second and sends it to the system image
page, in time with the count, so it moves on every screen - also those
that do not play SVG animation. No words in the pictures, only the counts
(1, 2, 3, &), so every language uses them as they are.

The picture is mirrored like a teacher facing the class: your left foot is
on the left of the screen, a step forward goes up (towards the screen).
mirror=False shows it the other way round.

Positions in the step data are in foot lengths: x to your right, y
forward. A dance file (dances/<id>.json) has the steps of one round; it is
danced round after round.
"""
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DANCE_DIR = ROOT / "dances"

W, H = 480, 400
WHITE, GREY, DIM, LIT, FLOOR = "#fff", "#555", "#2e3238", "#ffcc33", "#1c1f24"
#: the leader's colour and the follower's, when the picture shows a couple's parts
LEADER, FOLLOWER = LIT, "#ff5c9a"
PARTS = ("leader", "follower", "both")
FONT = 'font-family="system-ui,sans-serif"'
#: the footprints' part of the picture
PANEL = (12, 96, 268, 360)            # left, top, right, bottom
#: the figure's part: its middle, and how far a foot length goes there
FIG_X, FIG_SCALE, FIG_UNIT = 376, 0.82, 26
SWING_AND = 2 / 3                     # a swung "and" comes a triplet late

STYLE = (".blink{animation:blink 6s infinite;transform-box:fill-box;transform-origin:center}"
         "@keyframes blink{0%,90%,100%{transform:scaleY(1)}93%{transform:scaleY(.35)}"
         "96%{transform:scaleY(1)}}")


# ---------------------------------------------------------------------------
# The data
# ---------------------------------------------------------------------------

def load_dance(path):
    """A dance from its file, its steps in time order (a swung "and" moved)."""
    d = {k: v for k, v in json.loads(Path(path).read_text(encoding="utf-8")).items() if not k.startswith("_")}
    d["id"] = Path(path).stem
    if d.get("kind") == "set":
        return load_set(d)
    steps = []
    for s in d["steps"]:
        at = float(s["at"])
        if d.get("swing") and abs(at % 1 - 0.5) < 1e-6:
            at = math.floor(at) + SWING_AND
        steps.append({"at": at, "foot": s["foot"], "to": tuple(s["to"]), "count": str(s["count"]),
                      "weight": bool(s.get("weight", True))})
    d["steps"] = sorted(steps, key=lambda s: s["at"])
    d["start"] = {f: tuple(p) for f, p in d["start"].items()}
    d["beats"] = float(d["beats"])
    d["travel"] = tuple(d.get("travel") or (0.0, 0.0))
    if d.get("couple", True):
        d["follower"] = follower_of(d)
    return d


def follower_of(dance):
    """The follower's part of a couple dance in a closed hold: the other
    foot, the other way - the leader's left forward is the follower's right
    back (in the follower's own directions: x to their right, y forward).
    A dance file can write it out instead ("follower_steps")."""
    swap = {"L": "R", "R": "L"}
    f = dict(dance)
    f.pop("follower", None)
    if dance.get("follower_steps"):
        steps = [{"at": float(s["at"]), "foot": s["foot"], "to": tuple(s["to"]), "count": str(s["count"]),
                  "weight": bool(s.get("weight", True))} for s in dance["follower_steps"]]
    else:
        steps = [dict(s, foot=swap[s["foot"]], to=(-s["to"][0], -s["to"][1])) for s in dance["steps"]]
    f["steps"] = sorted(steps, key=lambda s: s["at"])
    f["start"] = {swap[foot]: (-x, -y) for foot, (x, y) in dance["start"].items()}
    f["weight"] = swap[dance.get("weight", "R")]
    f["travel"] = (-dance["travel"][0], -dance["travel"][1])
    f["part"] = "follower"
    return f


def part_of(dance, part):
    """The dance as one part dances it: the leader's (as written) or the follower's."""
    if part == "follower" and dance.get("follower"):
        return dance["follower"]
    return dance


def load_dances(folder=DANCE_DIR):
    return {p.stem: load_dance(p) for p in sorted(Path(folder).glob("*.json"))}




def _angle(dance, rnd, at=0.0):
    """How far the dancer has turned (degrees, to the right) at beat `at` of
    round `rnd`: a dance that turns `wall_turn` a round - all at once at the
    end of the round (a line dance facing a new wall), or all through it
    (`"turning": "continuous"`, a turning waltz)."""
    turn = float(dance.get("wall_turn") or 0.0)
    if not turn:
        return 0.0
    if dance.get("turning") == "continuous":
        return turn * (rnd + at / dance["beats"])
    return turn * rnd


def _off(point, dance, rnd, at=0.0):
    """A place in round `rnd`: the step data's place, turned as the dancer
    has turned, and moved on for a dance that travels (`travel` a round)."""
    a = math.radians(_angle(dance, rnd, at))
    x, y = point
    if a:
        x, y = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    tx, ty = dance.get("travel") or (0.0, 0.0)
    return x + rnd * tx, y + rnd * ty


def _round_end(dance):
    """Where the feet are, and which has the weight, after a whole round
    (and the beat each foot was last put down on)."""
    pos, weight = dict(dance["start"]), dance.get("weight", "R")
    last = {f: 0.0 for f in pos}
    for s in dance["steps"]:
        pos[s["foot"]] = s["to"]
        last[s["foot"]] = s["at"]
        if s["weight"]:
            weight = s["foot"]
    return pos, weight, last


def _transit(gap):
    """How long (beats) a foot takes to get where it goes: most of the time
    since the step before, at most a beat."""
    return max(0.2, min(1.0, 0.7 * gap))


def state_at(dance, beat):
    """Everything about the dance at `beat` (beats since it began; before 0
    the feet stand ready): {"feet": {foot: (x, y, lift)}, "weight": 0-1 (0
    all on L, 1 all on R), "moving": the step in focus or None, "from": where
    its foot came from, "landed": the last step done, "round"}."""
    steps, beats = dance["steps"], dance["beats"]
    if beat < 0 or not steps:
        w = 1.0 if dance.get("weight", "R") == "R" else 0.0
        return {"feet": {f: (x, y, 0.0) for f, (x, y) in dance["start"].items()}, "weight": w,
                "moving": None, "from": None, "landed": None, "round": -1, "pos": 0.0,
                "angles": {f: 0.0 for f in dance["start"]}}
    rnd = int(beat // beats)
    pos_in = beat - rnd * beats
    if rnd == 0:
        pos, weight = dict(dance["start"]), dance.get("weight", "R")
    else:
        pos, weight, last = _round_end(dance)
        angles = {f: _angle(dance, rnd - 1, last[f]) for f in pos}
        pos = {f: _off(p, dance, rnd - 1, last[f]) for f, p in pos.items()}
    if rnd == 0:
        angles = {f: 0.0 for f in pos}
    # the steps of this round already done
    landed = None
    for s in steps:
        if s["at"] <= pos_in + 1e-9:
            pos[s["foot"]] = _off(s["to"], dance, rnd, s["at"])
            angles[s["foot"]] = _angle(dance, rnd, s["at"])
            if s["weight"]:
                weight = s["foot"]
            landed = s
    w = 1.0 if weight == "R" else 0.0
    feet = {f: (x, y, 0.0) for f, (x, y) in pos.items()}
    # the next step: is its foot on the way?
    later = [s for s in steps if s["at"] > pos_in + 1e-9]
    nxt = later[0] if later else steps[0]
    nxt_at = nxt["at"] if later else nxt["at"] + beats
    before = landed["at"] if landed else (steps[-1]["at"] - beats if rnd > 0 else nxt_at - 1.0)
    length = _transit(nxt_at - before)
    moving, came_from, moving_to = None, None, None
    if pos_in > nxt_at - length:
        f = min(1.0, (pos_in - (nxt_at - length)) / length)
        e = f * f * (3 - 2 * f)
        nrnd = rnd if later else rnd + 1
        (x0, y0), (x1, y1) = pos[nxt["foot"]], _off(nxt["to"], dance, nrnd, nxt["at"])
        a0 = angles[nxt["foot"]]
        angles[nxt["foot"]] = a0 + (_angle(dance, nrnd, nxt["at"]) - a0) * e
        moving_to = (x1, y1)
        feet[nxt["foot"]] = (x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, math.sin(math.pi * f))
        if nxt["weight"]:
            target = 1.0 if nxt["foot"] == "R" else 0.0
            w = w + (target - w) * e
        moving, came_from = nxt, (x0, y0)
    elif landed and pos_in - landed["at"] < 0.35:
        moving = landed
        came_from = _before(dance, landed, rnd)
        moving_to = _off(landed["to"], dance, rnd, landed["at"])
    return {"feet": feet, "weight": w, "moving": moving, "from": came_from, "to": moving_to, "landed": landed,
            "round": rnd, "pos": pos_in, "angles": angles}


def _before(dance, step, rnd):
    """Where the foot of `step` was before it."""
    if rnd == 0:
        pos = dict(dance["start"])
    else:
        end, _w, last = _round_end(dance)
        pos = {f: _off(p, dance, rnd - 1, last[f]) for f, p in end.items()}
    for s in dance["steps"]:
        if s is step:
            return pos[s["foot"]]
        pos[s["foot"]] = _off(s["to"], dance, rnd, s["at"])
    return pos[step["foot"]]


def travels(dance):
    return any(abs(v) > 1e-9 for v in dance.get("travel") or (0.0, 0.0))


def _feet_middle(st):
    xs = [x for x, _y, _l in st["feet"].values()]
    ys = [y for _x, y, _l in st["feet"].values()]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def bounds(dance):
    pts = list(dance["start"].values()) + [s["to"] for s in dance["steps"]] + list(_round_end(dance)[0].values())
    if dance.get("wall_turn"):                # it turns: room for it facing every way
        r = max(math.hypot(x, y) for x, y in pts)
        return -r, r, -r, r
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


# ---------------------------------------------------------------------------
# Footprints
# ---------------------------------------------------------------------------

#: a left foot seen from above, toes up, a foot length long: (y, half-width
#: on the big toe's side, half-width on the other side)
_OUTLINE = [(-0.50, 0.00, 0.00), (-0.47, 0.10, 0.08), (-0.40, 0.17, 0.14), (-0.28, 0.20, 0.17),
            (-0.14, 0.18, 0.17), (0.00, 0.13, 0.16), (0.15, 0.11, 0.14), (0.30, 0.12, 0.13),
            (0.42, 0.10, 0.10), (0.48, 0.06, 0.06), (0.50, 0.00, 0.00)]


def foot_path(cx, cy, foot, size, flip=False, angle=0.0):
    """The outline of a foot (L or R) at (cx, cy), `size` pixels long,
    turned `angle` degrees to the right."""
    side = 1 if (foot == "L") != flip else -1         # the big toe's side: right for a left foot
    right = [(cx + side * inner * size + side * 0.03 * size * (0.5 - y), cy + y * size)
             for y, inner, _outer in _OUTLINE]
    left = [(cx - side * outer * size + side * 0.03 * size * (0.5 - y), cy + y * size)
            for y, _inner, outer in reversed(_OUTLINE)]
    pts = right + left
    if angle:
        a = math.radians(-angle if flip else angle)
        c, sn = math.cos(a), math.sin(a)
        pts = [(cx + (x - cx) * c - (y - cy) * sn, cy + (x - cx) * sn + (y - cy) * c) for x, y in pts]
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"


class _Floor:
    """Where a position (foot lengths) is drawn in the footprints' panel."""

    def __init__(self, dance, flip, panel=PANEL, st=None):
        x0, x1, y0, y1 = bounds(dance)
        left, top, right, bottom = panel
        self.size = min(84.0, (right - left) / (x1 - x0 + 1.2), (bottom - top) / (y1 - y0 + 1.6))
        self.cx, self.cy = (x0 + x1) / 2, (y0 + y1) / 2
        if st is not None and travels(dance):
            # a dance that travels: the floor follows the dancer, a little ahead
            mx, my = _feet_middle(st)
            tx, ty = dance["travel"]
            n = math.hypot(tx, ty) or 1.0
            self.cx, self.cy = mx + 0.6 * tx / n, my + 0.6 * ty / n
        self.mx, self.my = (left + right) / 2, (top + bottom) / 2
        self.flip = flip

    def at(self, x, y):
        dx = (x - self.cx) * self.size
        return (self.mx - dx if self.flip else self.mx + dx), self.my - (y - self.cy) * self.size


def _arrow(a, b, colour):
    (x0, y0), (x1, y1) = a, b
    d = math.hypot(x1 - x0, y1 - y0)
    if d < 8:
        return ""
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    # stop short of the foot, and a head
    ex, ey = x1 - ux * 14, y1 - uy * 14
    sx, sy = x0 + ux * 10, y0 + uy * 10
    hx, hy = ex - ux * 12, ey - uy * 12
    return (f'<path d="M{sx:.1f} {sy:.1f}L{ex:.1f} {ey:.1f}" stroke="{colour}" stroke-width="4" '
            f'stroke-dasharray="7 6"/>'
            f'<path d="M{hx - uy * 8:.1f} {hy + ux * 8:.1f}L{ex:.1f} {ey:.1f}L{hx + uy * 8:.1f} {hy - ux * 8:.1f}" '
            f'stroke="{colour}" stroke-width="4"/>')


def _phrase(dance, st):
    """The steps shown faint: a short dance's whole round, a long one's
    phrase (`phrase` beats, 4 by default for a dance longer than 8 beats)
    that is being danced."""
    steps = dance["steps"]
    if dance["beats"] <= 8:
        return steps
    length = float(dance.get("phrase", 4))
    pos = st["pos"] if st["round"] >= 0 else 0.0
    moving = st["moving"]
    if moving is not None and moving is not st["landed"]:
        pos = moving["at"]                  # the step on its way belongs to the phrase it lands in
    first = math.floor(pos / length + 1e-9) * length
    return [s for s in steps if first - 1e-9 <= s["at"] < first + length - 1e-9]


def footprints(dance, st, flip=False, ghosts=True, panel=PANEL, accent=LIT):
    """The floor from above: the steps' places (faint, with their counts),
    the feet now, the moving one lit (in `accent`) with its arrow."""
    fl = _Floor(dance, flip, panel, st)
    size = fl.size * 0.92
    out = []
    rnd = max(0, st["round"])
    if travels(dance):
        # the floor's boards go by, so you see it move
        left, top, right, bottom = panel
        for k in range(-12, 13):
            x, y = fl.at(fl.cx + 0.0, math.floor(fl.cy) + k * 0.5)
            if top <= y <= bottom:
                out.append(f'<path d="M{left} {y:.1f}H{right}" stroke="{FLOOR}" stroke-width="2"/>')
    if ghosts:
        places = {}
        for s in _phrase(dance, st):
            to = _off(s["to"], dance, rnd, s["at"])
            key = (s["foot"], round(to[0], 2), round(to[1], 2), round(_angle(dance, rnd, s["at"]), 1))
            places.setdefault(key, []).append(s["count"])
        for (foot, x, y, angle), counts in places.items():
            px, py = fl.at(x, y)
            out.append(f'<path d="{foot_path(px, py, foot, size, flip, angle)}" stroke="{DIM}" stroke-width="3"/>')
            label = " ".join(dict.fromkeys(counts))
            # the count beside the foot, on its outer side
            outer = -1 if (foot == "L") != flip else 1
            out.append(f'<text x="{px + outer * size * 0.42:.1f}" y="{py + 6:.1f}" fill="{GREY}" font-size="17" '
                       f'text-anchor="middle" {FONT}>{escape(label)}</text>')
    moving = st["moving"]
    if moving and st["from"]:
        out.append(_arrow(fl.at(*st["from"]), fl.at(*st["to"]), accent))
    w = st["weight"]
    for foot in ("L", "R"):
        x, y, lift = st["feet"][foot]
        px, py = fl.at(x, y)
        carries = w if foot == "R" else 1 - w
        lit = moving is not None and moving["foot"] == foot
        colour = accent if lit else WHITE
        grow = 1 + 0.12 * lift
        fill = colour if carries > 0.5 else "none"
        opacity = f' fill-opacity="{0.35 + 0.65 * carries:.2f}"' if fill != "none" else ""
        out.append(f'<path d="{foot_path(px, py, foot, size * grow, flip, st["angles"].get(foot, 0.0))}" fill="{fill}"{opacity} '
                   f'stroke="{colour}" stroke-width="4"/>')
    if travels(dance):
        left, top, right, bottom = panel
        cid = f"floor{int(left)}"
        return (f'<clipPath id="{cid}"><rect x="{left}" y="{top - 30}" width="{right - left}" height="{bottom - top + 60}"/>'
                f'</clipPath><g clip-path="url(#{cid})">{"".join(out)}</g>')
    return "".join(out)


# ---------------------------------------------------------------------------
# The figure
# ---------------------------------------------------------------------------

def front_face(cx, cy, r=34):
    """Emkay's face, as on the coach's figures."""
    s = r / 46
    ex, ey, er = 17 * s, -4 * s, 9 * s
    eyes = "".join(
        f'<g class="blink"><circle cx="{x:.1f}" cy="{cy + ey:.1f}" r="{er:.1f}" stroke="{GREY}" '
        f'stroke-width="{5 * s:.1f}"/><path d="M{x - er:.1f} {cy + ey:.1f}a{er:.1f} {er:.1f} 0 0 1 '
        f'{2 * er:.1f} 0" stroke="{WHITE}" stroke-width="{5 * s:.1f}"/></g>'
        for x in (cx - ex, cx + ex))
    return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="#000" stroke="{WHITE}" '
            f'stroke-width="{8 * s:.1f}"/>{eyes}'
            f'<path d="M{cx - 10 * s:.1f} {cy + 18 * s:.1f}q{10 * s:.1f} {7 * s:.1f} {20 * s:.1f} 0" '
            f'stroke="{WHITE}" stroke-width="{5 * s:.1f}"/>')


def _d(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def _rise(dance, st):
    """How high the dancer is (0 down in the knees, 1 up): the dance's rise
    and fall per beat (a waltz: down on 1, up on 2 and 3), else a little
    give in the knees with every step."""
    rise = dance.get("rise")
    if rise:
        beat = st["pos"] if st["round"] >= 0 else 0.0
        i = int(beat) % len(rise)
        j = (i + 1) % len(rise)
        f = beat - int(beat)
        return rise[i] + (rise[j] - rise[i]) * f
    lift = max(lift for _x, _y, lift in st["feet"].values())
    return 0.7 - 0.5 * lift


def figure(dance, st, flip=False, x=FIG_X, scale=FIG_SCALE, colour=WHITE, top=None):
    """The dancer, facing you: its feet where the footprints are (a step
    forward comes towards you), its hips over the foot with the weight."""
    x0, x1, _y0, _y1 = bounds(dance)
    mid, mid_y = (x0 + x1) / 2, 0.0
    if travels(dance):
        mid, mid_y = _feet_middle(st)
    floor_y = 372

    def foot_xy(foot):
        x, y, lift = st["feet"][foot]
        dx = (x - mid) * FIG_UNIT
        return (-dx if flip else dx), floor_y + (y - mid_y) * 9 - lift * 22

    lx, ly = foot_xy("L")
    rx, ry = foot_xy("R")
    w = st["weight"]
    hip_x = lx + (rx - lx) * (0.2 + 0.6 * w)
    rise = _rise(dance, st)
    hip_y = 232 - 10 * rise
    sh_y = hip_y - 112
    sh_x = hip_x
    parts = []
    # legs: hip, knee (giving outwards as it bends), foot
    for (fx, fy), side in (((lx, ly), -1), ((rx, ry), 1)):
        hx = hip_x + side * 16
        bend = 4 + 8 * (1 - rise) + 6 * (floor_y - fy) / 22
        kx = (hx + fx) / 2 + side * bend
        ky = (hip_y + fy) / 2
        parts.append(f'<path d="{_d([(hx, hip_y), (kx, ky), (fx, fy - 4)])}" stroke="{colour}" stroke-width="11"/>')
        parts.append(f'<path d="{_d([(fx - side * 2, fy - 4), (fx + side * 14, fy - 1)])}" stroke="{colour}" '
                     f'stroke-width="9"/>')
    # body
    parts.append(f'<path d="{_d([(sh_x, sh_y - 6), (hip_x, hip_y)])}" stroke="{colour}" stroke-width="13"/>')
    parts.append(f'<path d="{_d([(hip_x - 16, hip_y), (hip_x + 16, hip_y)])}" stroke="{colour}" stroke-width="11"/>')
    parts.append(f'<path d="{_d([(sh_x - 32, sh_y), (sh_x + 32, sh_y)])}" stroke="{colour}" stroke-width="11"/>')
    # arms, in the dance's hold
    arms = dance.get("arms", "frame")
    beat = st["pos"] if st["round"] >= 0 else 0.0
    for side in (-1, 1):
        s = (sh_x + side * 32, sh_y)
        if arms == "frame":            # out to the sides, elbows up, hands forward: the hold without a partner
            e = (s[0] + side * 42, s[1] + 26)
            h = (e[0] - side * 2, e[1] - 22)
        elif arms == "hips":           # hands on the hips
            e = (s[0] + side * 30, s[1] + 52)
            h = (hip_x + side * 22, hip_y - 8)
        else:                           # swinging with the beat
            swing = math.sin(math.pi * beat) * 14 * side
            e = (s[0] + side * 10, s[1] + 52)
            h = (e[0] + side * 6 + swing, e[1] + 46)
        parts.append(f'<path d="{_d([s, e, h])}" stroke="{colour}" stroke-width="11"/>')
        parts.append(f'<circle cx="{h[0]:.1f}" cy="{h[1]:.1f}" r="7" fill="{colour}"/>')
    parts.append(front_face(sh_x, sh_y - 42))
    body = "".join(parts)
    floor = f'<path d="M{-110} {floor_y + 4}H{110}" stroke="{FLOOR}" stroke-width="4"/>'
    if top is not None:               # small, from `top` down
        return f'<g transform="translate({x} {top}) scale({scale})">{floor}{body}</g>'
    return (f'<g transform="translate({x} 0) scale({scale}) translate(0 {(1 - scale) * 400 / scale:.1f})">'
            f'{floor}{body}</g>')


# ---------------------------------------------------------------------------
# The whole picture
# ---------------------------------------------------------------------------

def counts_row(dance, st, panel=PANEL, accent=LIT):
    """The round's counts along the bottom, the one just danced lit."""
    steps = dance["steps"]
    n = len(steps)
    left, _top, right, _bottom = panel
    gap = min(30.0, (right - left) / max(n, 1))
    small = 18 if gap >= 22 else 13
    x0 = (left + right) / 2 - gap * (n - 1) / 2
    out = []
    now = st["landed"]
    for i, s in enumerate(steps):
        on = s is now
        out.append(f'<text x="{x0 + i * gap:.1f}" y="390" fill="{accent if on else GREY}" font-size="{small + 4 if on else small}" '
                   f'font-weight="{"bold" if on else "normal"}" text-anchor="middle" {FONT}>{escape(s["count"])}</text>')
    return "".join(out)


def big_count(st, count_in=None, x=22, anchor="start", accent=LIT):
    """The count now, big in the corner (or the count-in's, before the dance)."""
    text = count_in if count_in is not None else (st["landed"]["count"] if st["landed"] else "")
    if not text:
        return ""
    return (f'<text x="{x}" y="76" fill="{accent}" font-size="64" font-weight="bold" text-anchor="{anchor}" '
            f'{FONT}>{escape(text)}</text>')


def plan_dots(plan):
    """Calm mode: the lesson's parts as a row of dots in the top corner - the
    ones done filled, the one now lit and bigger, the ones to come open. No
    words, so it is the same in every language."""
    if not plan:
        return ""
    n, at = int(plan[0]), int(plan[1])
    gap = 15
    x0 = W - 14 - (n - 1) * gap
    out = []
    for i in range(n):
        x = x0 + i * gap
        if i < at:
            out.append(f'<circle cx="{x}" cy="14" r="4" fill="{GREY}"/>')
        elif i == at:
            out.append(f'<circle cx="{x}" cy="14" r="6" fill="{LIT}"/>')
        else:
            out.append(f'<circle cx="{x}" cy="14" r="4" stroke="{GREY}" stroke-width="1.5"/>')
    return "".join(out)


def svg(body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round"><style>{STYLE}</style>{body}</svg>\n')


#: the couple side by side: the leader's footprints on the left, the follower's on the right
HALVES = ((8, 112, 236, 360), (244, 112, 472, 360))


def frame(dance, beat, mirror=True, feet_only=False, count_in=None, part="leader", plan=None):
    """The picture at `beat` (beats since the dance began; before 0 it stands
    ready). `dance` is a dance (DANCES[id]) or its id. mirror: like a teacher
    facing the class (your left on the left). feet_only: just the footprints.
    count_in: a count to show big before the dance begins ("5" ... "8").
    part: "leader", "follower" (in the follower's colour) or "both" - the
    two parts side by side, each in its colour, a small figure above each.
    plan: (parts, the part now) - calm mode's dots in the top corner."""
    picture = _frame(dance, beat, mirror, feet_only, count_in, part)
    if not plan:
        return picture
    return picture.replace("</svg>", plan_dots(plan) + "</svg>")


def _frame(dance, beat, mirror, feet_only, count_in, part):
    if isinstance(dance, str):
        dance = DANCES[dance]
    if dance.get("kind") == "set":
        return svg(set_body(dance, beat, mirror, part, count_in))
    flip = not mirror
    if part == "both" and dance.get("follower"):
        body = ""
        for (who, colour), panel in zip(((dance, LEADER), (dance["follower"], FOLLOWER)), HALVES):
            st = state_at(who, beat)
            body += footprints(who, st, flip, panel=panel, accent=colour)
            if not feet_only:
                body += figure(who, st, flip, x=64 if who is dance else W - 64, scale=0.27, colour=colour, top=-4)
        body += big_count(st, count_in, x=W / 2, anchor="middle")
        body += counts_row(dance, state_at(dance, beat), panel=(8, 0, 472, 0))
        return svg(body)
    accent = FOLLOWER if part == "follower" and dance.get("follower") else LIT
    dance = part_of(dance, part)
    turning = bool(dance.get("wall_turn"))
    if turning:
        # a dance that turns: the feet as the dancer feels them, and a compass
        # showing where the screen (the wall you started facing) is now
        turned = state_at(dance, beat)
        facing = sum(turned["angles"].values()) / len(turned["angles"])
        dance = dict(dance, wall_turn=0)
    st = state_at(dance, beat)
    body = footprints(dance, st, flip, accent=accent) + counts_row(dance, st, accent=accent) + big_count(st, count_in, accent=accent)
    if turning:
        body += compass(facing, flip)
    if not feet_only:
        body += figure(dance, st, flip)
    return svg(body)


def compass(facing, flip=False, cx=236, cy=40, r=26):
    """You (the arrow, always up) and the screen (the bar) where it is now,
    after turning `facing` degrees to the right."""
    a = math.radians(-facing if not flip else facing)
    sx, sy = cx + r * math.sin(a), cy - r * math.cos(a)
    deg = math.degrees(a)
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{DIM}" stroke-width="3"/>'
            f'<path d="M{cx} {cy - 11}L{cx + 8} {cy + 8}L{cx} {cy + 3}L{cx - 8} {cy + 8}Z" fill="{WHITE}"/>'
            f'<rect x="{sx - 11:.1f}" y="{sy - 4:.1f}" width="22" height="8" rx="3" fill="{LIT}" '
            f'transform="rotate({deg:.1f} {sx:.1f} {sy:.1f})"/>')


def next_change(dance, beat):
    """Beats from `beat` to the next landing, so a frame can be due there."""
    beats = dance["beats"]
    pos_in = beat % beats if beat >= 0 else beat
    for s in dance["steps"]:
        if s["at"] > pos_in + 1e-9:
            return s["at"] - pos_in
    return beats - pos_in + dance["steps"][0]["at"]


def sheet(names=None, size=240, per_row=3):
    """Every dance's steps on one page (docs/steps.svg): the feet ready, the
    steps' places with their counts, and the dance's name."""
    names = names or {k: d.get("title") or k.replace("_", " ").title() for k, d in DANCES.items()}
    cells = []
    ids = list(DANCES)
    rows = math.ceil(len(ids) / per_row)
    scale = size / H
    for i, did in enumerate(ids):
        dance = DANCES[did]
        st = state_at(dance, -1)
        if dance.get("kind") == "set":
            inner = set_body(dance, -1, True, "leader", None)
        else:
            inner = footprints(dance, st) + counts_row(dance, st) + figure(dance, st)
        x, y = (i % per_row) * size * W / H, (i // per_row) * (size + 40)
        cells.append(f'<g transform="translate({x:.1f} {y + 34:.1f}) scale({scale:.4f})">'
                     f'<rect width="{W}" height="{H}" fill="#000"/>{inner}</g>'
                     f'<text x="{x + size * W / H / 2:.1f}" y="{y + 24:.1f}" fill="{WHITE}" font-size="18" '
                     f'text-anchor="middle" {FONT}>{escape(names.get(did, did))}</text>')
    width, height = per_row * size * W / H, rows * (size + 40)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round"><style>{STYLE}</style>'
            f'<rect width="{width:.0f}" height="{height:.0f}" fill="#111"/>{"".join(cells)}</svg>\n')


# ---------------------------------------------------------------------------
# Dances in sets: square dance, the lanciers - the set from above
# ---------------------------------------------------------------------------
#
# Four couples in a square, couple 1 at the bottom with its back to you,
# numbered round to the right (counter-clockwise, as callers number them).
# A dance in a set is a list of moves, each a figure the caller calls:
#
#     {"move": "circle_left", "beats": 8, "call": "All join hands and circle left"}
#
# The moves are worked out here from where the dancers stand when it begins.
# The leader of each couple stands on the left, the follower on the right.

COUPLES = ("#ffcc33", "#ff5c9a", "#5ec8ff", "#8be07a")      # couple 1-4
SET_SIDE = 2.0                                                # from the middle to a couple
SET_MOVES = ("honour_partner", "honour_corner", "circle_left", "circle_right", "allemande_left", "dosido",
             "swing", "promenade", "heads_forward_back", "sides_forward_back", "heads_cross", "sides_cross",
             "ladies_center", "wait", "lines_forward_back", "down_hall", "circle4_left", "circle4_right",
             "heads_turn_opposite", "sides_turn_opposite", "all_forward_back", "ladies_star", "gents_star",
             "heads_visit_right", "heads_visit_left", "sides_visit_right", "sides_visit_left", "grand_chain",
             "progress")


def _home(formation="square"):
    """Where the eight dancers stand at home: [(x, y)] in the order couple 1
    leader, couple 1 follower, couple 2 leader, ... A square (couple 1 at the
    bottom), or longways (a contra dance: two lines facing each other,
    leaders on the left, couple 1 at the bottom)."""
    if formation == "longways":
        return [(side, -1.8 + 1.2 * k) for k in range(4) for side in (-0.9, 0.9)]
    out = []
    for k in range(4):
        a = math.radians(90 * k)
        for side in (-0.55, 0.55):
            x, y = side, -SET_SIDE
            out.append((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)))
    return out


def load_set(d):
    d.setdefault("_raw", [dict(m) for m in d["moves"]])
    if any(m["move"] == "progress" for m in d["moves"]) and int(d.get("rounds", 1)) > 1:
        # a contra dance moves on: the whole dance, round after round, each
        # round's progression pairing the couples the other way
        rounds = int(d["rounds"])
        unrolled = []
        for r in range(rounds):
            for m in d["_raw"]:
                m = dict(m)
                if m["move"] == "progress":
                    m["pairs"] = "ends" if r % 2 else "all"
                if r and m.get("first_round_only"):
                    continue
                unrolled.append(m)
        d["moves"], d["rounds"] = unrolled, 1
    moves = []
    at = 0.0
    tour = 0
    for m in d["moves"]:
        tour = int(m.get("tour") or tour)
        moves.append({"move": m["move"], "beats": float(m["beats"]), "call": m.get("call", ""), "at": at,
                      "again": bool(m.get("again")), "tour": tour, "starts_tour": bool(m.get("tour")),
                      "pairs": m.get("pairs", "all")})
        at += float(m["beats"])
    d["moves"], d["beats"] = moves, at
    d["steps"], d["start"], d["travel"] = [], {}, (0.0, 0.0)
    pos = _home(d.get("formation", "square"))
    starts = []
    for m in moves:
        starts.append(list(pos))
        pos = [_move_at(m["move"], pos, i, 1.0, m["pairs"]) for i in range(8)]
    d["_starts"] = starts
    return d


def _rot(p, c, deg):
    a = math.radians(deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a)


def _partner(i):
    return i ^ 1


def _corner(i):
    """A leader's corner is the follower on their left (the couple before); a follower's, the leader on their right."""
    return (2 * ((i // 2 - 1) % 4) + 1) if i % 2 == 0 else (2 * ((i // 2 + 1) % 4))


def _opposite(i):
    """The dancer across the square of the other kind: a leader's opposite is the follower facing them."""
    return 2 * ((i // 2 + 2) % 4) + (1 - i % 2)


def _move_at(move, pos, i, t, pairs="all"):
    """Where dancer i is a part t (0-1) into `move`, from `pos` (everyone at the start)."""
    p = pos[i]
    e = t * t * (3 - 2 * t)
    couple = i // 2
    if move == "progress":                         # contra: neighbouring couples pass and change places
        rows = sorted({round(q[1], 3) for q in pos})
        row = rows.index(round(p[1], 3))
        if pairs == "all":                         # 1-2 and 3-4 change places
            other = row + 1 if row % 2 == 0 else row - 1
        else:                                      # the middle couples; the ends wait out
            other = {1: 2, 2: 1}.get(row, row)
        if other == row or other >= len(rows):
            return p
        dy = rows[other] - p[1]
        bow = 0.3 * math.sin(math.pi * e) * (1 if dy > 0 else -1) * (1 if p[0] < 0 else -1)
        return p[0] + bow, p[1] + dy * e
    if move in ("heads_turn_opposite", "sides_turn_opposite"):   # forward, turn the one opposite, back
        if (couple in (0, 2)) != (move == "heads_turn_opposite"):
            return p
        o = pos[_opposite(i)]
        k = 0.6 * math.sin(math.pi * e)
        q, qo = (p[0] * (1 - k), p[1] * (1 - k)), (o[0] * (1 - k), o[1] * (1 - k))
        return _rot(q, ((q[0] + qo[0]) / 2, (q[1] + qo[1]) / 2), 360 * e)
    if move == "all_forward_back":                 # everyone in towards the middle and back
        k = 0.35 * math.sin(math.pi * e)
        return p[0] * (1 - k), p[1] * (1 - k)
    if move in ("ladies_star", "gents_star"):      # hands across in the middle, round, and home
        if (i % 2 == 1) != (move == "ladies_star"):
            return p
        k = 0.65 * math.sin(math.pi * e)
        return _rot((p[0] * (1 - k), p[1] * (1 - k)), (0, 0), 360 * e)
    if move in ("heads_visit_right", "heads_visit_left", "sides_visit_right", "sides_visit_left"):
        if (couple in (0, 2)) != move.startswith("heads"):
            return p
        home = _home()
        step = 1 if move.endswith("right") else 3              # the couple on the right is the next one round
        other = (couple + step) % 4
        mine = ((home[2 * couple][0] + home[2 * couple + 1][0]) / 2, (home[2 * couple][1] + home[2 * couple + 1][1]) / 2)
        theirs = ((home[2 * other][0] + home[2 * other + 1][0]) / 2, (home[2 * other][1] + home[2 * other + 1][1]) / 2)
        k = 0.55 * math.sin(math.pi * e)
        return p[0] + (theirs[0] - mine[0]) * k, p[1] + (theirs[1] - mine[1]) * k
    if move == "grand_chain":                      # leaders round one way, followers the other, weaving
        q = _rot(p, (0, 0), (360 if i % 2 == 0 else -360) * e)
        w = 1 + 0.12 * math.sin(8 * math.pi * e) * (1 if i % 2 == 0 else -1)
        return q[0] * w, q[1] * w
    if move in ("circle_left", "circle_right"):
        return _rot(p, (0, 0), (-180 if move == "circle_left" else 180) * e)
    if move == "promenade":                        # couples walk round to the right, back home
        q = _rot(p, (0, 0), 360 * e)
        shrink = 1 - 0.25 * math.sin(math.pi * e)
        return q[0] * shrink, q[1] * shrink
    if move in ("allemande_left", "dosido", "swing"):
        other = pos[_corner(i)] if move == "allemande_left" else pos[_partner(i)]
        mid = ((p[0] + other[0]) / 2, (p[1] + other[1]) / 2)
        turns = -360 if move == "allemande_left" else (360 if move == "swing" else 0)
        if move == "dosido":                       # out round each other, back to back, and home
            q = _rot(p, mid, 180 * math.sin(math.pi * e))
            return q
        return _rot(p, mid, turns * e)
    if move in ("heads_forward_back", "sides_forward_back", "heads_cross", "sides_cross"):
        mine = couple in (0, 2) if move.startswith("heads") else couple in (1, 3)
        if not mine:
            return p
        if move.endswith("forward_back"):
            k = 0.4 * math.sin(math.pi * e)
            return p[0] * (1 - k), p[1] * (1 - k)
        # cross over: to the other side of the square, passing right shoulders
        side = -1 if i % 2 == 0 else 1
        nx, ny = -p[0], -p[1]
        lx, ly = -p[1], p[0]
        n = math.hypot(lx, ly) or 1
        bow = 0.6 * math.sin(math.pi * e) * side
        return p[0] + (nx - p[0]) * e + bow * lx / n, p[1] + (ny - p[1]) * e + bow * ly / n
    if move == "lines_forward_back":               # the two lines up to each other and back
        k = 0.45 * math.sin(math.pi * e)
        return p[0] * (1 - k), p[1]
    if move == "down_hall":                        # all in a line of four down the hall and back
        return p[0], p[1] + 0.9 * math.sin(math.pi * e)
    if move in ("circle4_left", "circle4_right"):  # two couples in a ring of four, half round
        rows = sorted({round(q[1], 3) for q in pos})           # with the neighbours where you stand now
        mine = rows.index(round(p[1], 3)) // 2
        group = [j for j in range(8) if rows.index(round(pos[j][1], 3)) // 2 == mine]
        mid = (sum(pos[j][0] for j in group) / 4, sum(pos[j][1] for j in group) / 4)
        return _rot(p, mid, (-180 if move == "circle4_left" else 180) * e)
    if move == "ladies_center":                    # the followers in to the middle and back
        if i % 2 == 0:
            return p
        k = 0.55 * math.sin(math.pi * e)
        return p[0] * (1 - k), p[1] * (1 - k)
    return p                                       # honours, wait


def set_state(dance, beat):
    """The set at `beat`: positions, the move and how far into it."""
    home = _home(dance.get("formation", "square"))
    if beat < 0:
        return {"pos": home, "move": None, "t": 0.0, "index": -1, "beat_in": 0.0}
    rnd_beats = dance["beats"]
    b = beat % rnd_beats
    for k, m in enumerate(dance["moves"]):
        if m["at"] <= b < m["at"] + m["beats"]:
            t = (b - m["at"]) / m["beats"]
            start = dance["_starts"][k]
            pos = [_move_at(m["move"], start, i, t, m["pairs"]) for i in range(8)]
            return {"pos": pos, "move": m, "t": t, "index": k, "beat_in": b - m["at"], "start": start}
    return {"pos": home, "move": None, "t": 0.0, "index": -1, "beat_in": 0.0}


def set_body(dance, beat, mirror=True, part="leader", count_in=None):
    """The set from above: the square, the eight dancers (leaders filled,
    followers rings, each couple its colour, you bigger), arrows where
    they are going, the count big in the corner."""
    st = set_state(dance, beat)
    cx, cy, unit = W / 2, 214, 52.0
    flip = not mirror

    def at(p):
        x = -p[0] if flip else p[0]
        return cx + x * unit, cy - p[1] * unit

    longways = dance.get("formation") == "longways"
    home = _home(dance.get("formation", "square"))
    if longways:                                   # the hall: the two lines' places
        out = [f'<rect x="{cx - 1.9 * unit:.1f}" y="{cy - 3.0 * unit:.1f}" width="{3.8 * unit:.1f}" '
               f'height="{5.8 * unit:.1f}" rx="18" stroke="{FLOOR}" stroke-width="4"/>']
    else:
        out = [f'<rect x="{cx - 2.9 * unit:.1f}" y="{cy - 2.9 * unit:.1f}" width="{5.8 * unit:.1f}" '
               f'height="{5.8 * unit:.1f}" rx="18" stroke="{FLOOR}" stroke-width="4"/>']
    # where each couple belongs, faint
    for k in range(4):
        a, b = home[2 * k], home[2 * k + 1]
        if longways:
            hx, hy = at((-1.55, a[1]))
        else:
            hx, hy = at(((a[0] + b[0]) / 2 * 1.32, (a[1] + b[1]) / 2 * 1.32))
        out.append(f'<text x="{hx:.1f}" y="{hy + 7:.1f}" fill="{GREY}" font-size="20" text-anchor="middle" '
                   f'{FONT}>{k + 1}</text>')
    m = st["move"]
    if m is not None and m["move"] == "promenade":       # all the way round, to the right
        r = SET_SIDE * 0.92 * unit
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.1f}" stroke="{GREY}" stroke-width="4" stroke-dasharray="10 8"/>')
        out.append(_arrow(at((SET_SIDE * 0.92, -0.6)), at((SET_SIDE * 0.92, 0.4)), GREY))
    elif m is not None:
        end = [_move_at(m["move"], st["start"], i, 1.0, m["pairs"]) for i in range(8)]
        for i in range(8):
            a, b = st["start"][i], end[i]
            if math.hypot(a[0] - b[0], a[1] - b[1]) > 0.3:
                out.append(_arrow(at(st["pos"][i]), at(b), COUPLES[i // 2]))
            elif m["move"] not in ("honour_partner", "honour_corner", "wait"):
                mid = _move_at(m["move"], st["start"], i, 0.5)
                if m["move"] in ("heads_forward_back", "sides_forward_back", "lines_forward_back", "down_hall",
                                 "ladies_center", "all_forward_back") or "visit" in m["move"] or "opposite" in m["move"]:
                    if math.hypot(a[0] - mid[0], a[1] - mid[1]) > 0.2:    # there and back: an arrow there
                        out.append(_arrow(at(a), at(mid), COUPLES[i // 2]))
                elif math.hypot(a[0] - mid[0], a[1] - mid[1]) > 0.3:      # round and back: a ring
                    px, py = at(((a[0] + mid[0]) / 2, (a[1] + mid[1]) / 2))
                    r = math.hypot(a[0] - mid[0], a[1] - mid[1]) / 2 * unit
                    out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" stroke="{COUPLES[i // 2]}" '
                               f'stroke-width="3" stroke-dasharray="6 6" stroke-opacity=".6"/>')
    you = 1 if part == "follower" else 0
    bow = m is not None and m["move"] in ("honour_partner", "honour_corner")
    for i, p in enumerate(st["pos"]):
        x, y = at(p)
        colour = COUPLES[i // 2]
        r = 15 if i == you else 11
        if bow:
            r *= 1 - 0.25 * math.sin(math.pi * st["t"])
        if i % 2 == 0:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{colour}"/>')
        else:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r - 2:.1f}" stroke="{colour}" stroke-width="5"/>')
        if i == you:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 7:.1f}" stroke="{WHITE}" stroke-width="3"/>')
    text = count_in
    if text is None and m is not None:
        text = str(int(st["beat_in"]) % 8 + 1)
    if text:
        out.append(f'<text x="22" y="76" fill="{LIT}" font-size="64" font-weight="bold" {FONT}>{escape(text)}</text>')
    # the moves of the dance along the bottom, the one now lit
    n = len(dance["moves"])
    gap = min(26.0, (W - 40) / max(n, 1))
    x0 = W / 2 - gap * (n - 1) / 2
    for k in range(n):
        on = k == st["index"]
        out.append(f'<circle cx="{x0 + k * gap:.1f}" cy="388" r="{6 if on else 4}" '
                   f'fill="{LIT if on else GREY}"/>')
    return "".join(out)


def set_calls(dance, words):
    """The caller's calls: (beat, text), each said two beats before its move
    (on the beat it begins for the first). The words come from the language's
    `moves` (the lanciers) or the dance file (square dance: in English, as
    square dance is called everywhere)."""
    texts = words.get("moves") or {}
    out = []
    for m in dance["moves"]:
        if m["starts_tour"]:
            text = texts.get(f"tour{m['tour']}") or m["call"]
        else:
            text = (texts.get("again") if m["again"] else None) or texts.get(m["move"]) or m["call"]
        if text:
            out.append((max(0.0, m["at"] - 2), text))
    return out


DANCES = load_dances()


def tours_of(dance):
    """A dance in tours (the lanciers' five): {n: the dance with only tour n}."""
    if dance.get("kind") != "set":
        return {}
    numbers = sorted({int(m.get("tour") or 0) for m in dance["_raw"]} - {0})
    out = {}
    for n in numbers:
        raw, tour = [], 0
        for m in dance["_raw"]:
            tour = int(m.get("tour") or tour)
            if tour == n:
                raw.append(dict(m))
        sub = {k: v for k, v in dance.items() if not k.startswith("_") and k not in ("moves", "beats", "steps")}
        sub.update({"moves": raw, "tour_of": dance["id"], "id": f"{dance['id']}_{n}", "tour": n})
        out[n] = load_set(sub)
    return out


#: the tours of the dances in tours, by id ("lanciers_1" ... "lanciers_5")
TOURS = {t["id"]: t for d in DANCES.values() for t in tours_of(d).values()}


def dance_by_id(dance_id):
    return DANCES.get(dance_id) or TOURS[dance_id]
