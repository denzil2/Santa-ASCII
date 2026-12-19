#!/usr/bin/env python3
"""
Santa Claus ASCII particle animation for the terminal (Python 3 + NumPy only).

Sequence
  1. Particle explosion   - hundreds of ASCII characters pop up all over the terminal
  2. Colour transition    - they drift around, continuously cycling through colours
  3. Particle attraction  - each particle is pulled toward its own spot in the Santa
  4. Santa formation      - particles turn into Santa's real colours as they arrive
  5. Final display        - Santa stays formed; shimmer, sparkles and snow keep going

Run:    python santa.py            (Ctrl+C or q to quit)
Options: --fps 30 --speed 1.0 --seed 7 --duration 0
Needs a true-colour terminal (Windows Terminal, VS Code terminal, iTerm2, ...).
A terminal of about 120x36 or larger shows the most detail.
"""
from __future__ import annotations

import argparse
import atexit
import math
import os
import shutil
import signal
import sys
import time

import numpy as np

TAU = 2.0 * math.pi

# =============================================================================
# 1. GLYPHS, COLOURS AND THE SANTA TEMPLATE
# =============================================================================
MESSAGE = "~ MERRY CHRISTMAS ~"
BASE_GLYPHS = " *.+@#%x"                     # index 0 = blank cell
GLYPHS = BASE_GLYPHS + "".join(sorted(set(MESSAGE) - set(BASE_GLYPHS)))
G = {ch: GLYPHS.index(ch) for ch in GLYPHS}

SCATTER_IDS = np.array([G[c] for c in "*.+@#%x"], np.int64)      # glyphs while flying
FINAL_IDS = np.array([G[c] for c in "@#%x*+"], np.int64)         # dense glyphs when settled
FINAL_P = np.array([0.30, 0.25, 0.20, 0.10, 0.10, 0.05])
MSG_IDS = np.array([G[c] for c in MESSAGE], np.int64)

# colours of the scattered, colour-cycling particles: cyan, purple, green, pink, gold, sky
SCATTER_PAL = np.array([(0, 235, 255), (176, 90, 255), (70, 255, 130),
                        (255, 95, 200), (255, 215, 70), (120, 170, 255)], np.float64)
NP = len(SCATTER_PAL)
FESTIVE = np.array([(255, 80, 80), (255, 255, 255), (80, 255, 130), (255, 210, 60)], np.float64)

# template letter -> final colour
KIND_COLORS = {
    "R": (212, 22, 38),      # red hat / suit
    "W": (248, 248, 255),    # white fur, beard, pom-pom
    "P": (255, 204, 168),    # peach skin (face, hands)
    "C": (255, 140, 135),    # rosy cheeks
    "N": (240, 96, 104),     # nose
    "M": (150, 14, 36),      # mouth
    "E": (10, 10, 14),       # pupils (black)
    "S": (205, 214, 236),    # white of the eye
    "H": (255, 255, 255),    # glint in the eye
    "K": (46, 44, 56),       # belt and boots (black, slightly lifted so it shows)
    "Y": (255, 200, 40),     # gold buckle / ribbons
    "B": (130, 84, 40),      # tree trunk
    "T": (22, 128, 58),      # tree needles
    "L": (84, 196, 98),      # lit edge of the tree
    "G": (28, 168, 82),      # green gift
    "U": (48, 112, 236),     # blue gift
    "V": (150, 70, 220),     # purple gift
    "F": (255, 105, 180),    # pink gift
    "O": (255, 140, 30),     # orange gift
}
COL_LUT = np.zeros((128, 3), np.float64)
for _k, _v in KIND_COLORS.items():
    COL_LUT[ord(_k)] = _v

BG = (4, 6, 18)              # deep night-blue background

# 5x5 block font for the big greeting banner
BIG_TEXT = "MERRY CHRISTMAS"
FONT = {
    "M": ("X...X", "XX.XX", "X.X.X", "X...X", "X...X"),
    "E": ("XXXXX", "X....", "XXXX.", "X....", "XXXXX"),
    "R": ("XXXX.", "X...X", "XXXX.", "X..X.", "X...X"),
    "Y": ("X...X", ".X.X.", "..X..", "..X..", "..X.."),
    "C": (".XXXX", "X....", "X....", "X....", ".XXXX"),
    "H": ("X...X", "X...X", "XXXXX", "X...X", "X...X"),
    "I": ("XXXXX", "..X..", "..X..", "..X..", "XXXXX"),
    "S": (".XXXX", "X....", ".XXX.", "....X", "XXXX."),
    "T": ("XXXXX", "..X..", "..X..", "..X..", "..X.."),
    "A": (".XXX.", "X...X", "XXXXX", "X...X", "X...X"),
}


def big_message_cells(text: str, W: int, top: int):
    """Cells (row, col, letter index) of the greeting drawn in the 5x5 block font."""
    cells, x = [], 0
    for i, ch in enumerate(text):
        if ch == " ":
            x += 4
            continue
        for r, line in enumerate(FONT[ch]):
            for c, v in enumerate(line):
                if v == "X":
                    cells.append((r + top, x + c, i))
        x += 6
    x0 = (W - (x - 1)) // 2
    a = np.array(cells, np.int64)
    return a[:, 0], a[:, 1] + x0, a[:, 2], x - 1


def _row(*segs: tuple[str, int]) -> str:
    """Left half of a symmetrical row from (char, count) segments; must be 20 wide."""
    s = "".join(ch * n for ch, n in segs)
    assert len(s) == 20, (len(s), s)
    return s


# Left half of Santa (centre line is on the right edge); the right half is mirrored.
SANTA_HALF = [
    _row((" ", 17), ("W", 3)),                                  # pom-pom
    _row((" ", 16), ("W", 4)),
    _row((" ", 15), ("R", 5)),                                  # hat
    _row((" ", 13), ("R", 7)),
    _row((" ", 12), ("R", 8)),
    _row((" ", 11), ("R", 9)),
    _row((" ", 10), ("R", 10)),
    _row((" ", 7), ("W", 13)),                                  # white hat border
    _row((" ", 6), ("W", 14)),
    _row((" ", 6), ("W", 2), ("P", 12)),                        # forehead
    _row((" ", 5), ("W", 3), ("P", 4), ("W", 3), ("P", 5)),     # eyebrows
    _row((" ", 5), ("W", 3), ("P", 3), ("S", 1), ("E", 1), ("H", 1), ("S", 1), ("P", 5)),  # eyes
    _row((" ", 5), ("W", 3), ("P", 3), ("S", 1), ("E", 2), ("S", 1), ("P", 5)),
    _row((" ", 4), ("W", 4), ("C", 3), ("P", 6), ("N", 3)),     # cheeks + nose
    _row((" ", 3), ("W", 17)),                                  # moustache
    _row((" ", 3), ("W", 14), ("M", 3)),                        # moustache + mouth
    _row((" ", 1), ("R", 3), ("W", 16)),                        # shoulders + beard
    _row(("R", 5), ("W", 15)),
    _row(("R", 7), ("W", 13)),
    _row(("R", 9), ("W", 11)),
    _row(("R", 12), ("W", 8)),
    _row(("R", 15), ("W", 5)),
    _row(("R", 4), ("K", 12), ("Y", 4)),                        # black belt, gold buckle
    _row(("R", 4), ("K", 12), ("Y", 1), ("K", 3)),
    _row(("R", 4), ("K", 12), ("Y", 4)),
    _row(("W", 4), ("R", 16)),                                  # white cuffs
    _row(("P", 4), ("R", 16)),                                  # hands
    _row(("P", 4), ("R", 16)),
    _row((" ", 4), ("W", 16)),                                  # coat hem
    _row((" ", 8), ("R", 10), (" ", 2)),                        # legs
    _row((" ", 8), ("R", 10), (" ", 2)),
    _row((" ", 6), ("K", 12), (" ", 2)),                        # boots
    _row((" ", 5), ("K", 13), (" ", 2)),
]


_STILL: set = set()          # cells that belong to gifts: they never flicker or sparkle


def _paint(g, r, c, ch):
    if 0 <= r < len(g) and 0 <= c < len(g[0]):
        g[r][c] = ch


def _box(g, r0, c0, h, w, body, rib, bow=True):
    """A wrapped gift: body colour, 2-wide vertical ribbon, horizontal band, optional bow."""
    for r in range(r0, r0 + h):
        for c in range(c0, c0 + w):
            _paint(g, r, c, body)
            _STILL.add((r, c))
    mid = c0 + w // 2
    for r in range(r0, r0 + h):
        _paint(g, r, mid - 1, rib)
        _paint(g, r, mid, rib)
    for c in range(c0, c0 + w):
        _paint(g, r0 + h // 2, c, rib)
    if bow:
        for c in range(mid - 2, mid + 2):
            _paint(g, r0 - 1, c, rib)
            _STILL.add((r0 - 1, c))


def _tree(g, cx):
    """Christmas tree: gold star, three tiers of needles, baubles and a trunk."""
    for r, hw in ((6, 1), (7, 3), (8, 1)):                       # star
        for c in range(cx - hw, cx + hw):
            _paint(g, r, c, "Y")
    tiers = [2, 3, 4, 5, 6,  4, 5, 6, 7, 8,  5, 6, 6, 7, 7, 8, 8]   # half-width of each row
    for i, hw in enumerate(tiers):
        r = 9 + i
        for c in range(cx - hw, cx + hw):
            _paint(g, r, c, "T")
        _paint(g, r, cx - hw, "L")                               # lit left edge
        _paint(g, r, cx - hw + 1, "L")
    for r in (26, 27):                                           # trunk
        for c in range(cx - 2, cx + 2):
            _paint(g, r, c, "B")
    # baubles: (row, column offset from the centre line, colour)
    for r, o, ch in ((10, 0, "Y"), (11, -1, "R"), (12, 2, "Y"), (15, -2, "U"), (16, 1, "F"),
                     (17, 4, "R"), (18, -5, "Y"), (20, -2, "F"), (21, 3, "U"), (22, -4, "R"),
                     (23, 5, "Y"), (24, -1, "U")):
        _paint(g, r, cx + o, ch)


# Scene = Santa in the middle, a stack of gifts on his left, a decorated Christmas tree with presents on his right.
SCENE_W, SANTA_X = 80, 20          # wider scene: clear gaps between Santa and both gift groups
_grid = [[" "] * SCENE_W for _ in SANTA_HALF]
for _r, _h in enumerate(SANTA_HALF):
    for _c, _ch in enumerate(_h + _h[::-1]):
        if _ch != " ":
            _grid[_r][SANTA_X + _c] = _ch
# gift stack (left)
_box(_grid, 26, 1, 7, 10, "G", "Y", bow=False)
_box(_grid, 21, 2, 5, 8, "U", "W", bow=False)
_box(_grid, 17, 4, 4, 4, "F", "Y")
_box(_grid, 29, 12, 4, 4, "O", "W")
_box(_grid, 30, 17, 3, 6, "U", "W")        # blue gift beside the yellow-orange one
# Christmas tree (right) with its own separate presents under it
_tree(_grid, 72)
_box(_grid, 28, 62, 5, 6, "V", "Y", bow=False)
_box(_grid, 29, 69, 4, 6, "U", "W")
_box(_grid, 30, 76, 3, 4, "O", "Y")
TEMPLATE = np.array([[0 if ch == " " else ord(ch) for ch in row] for row in _grid], np.uint8)
STILL_MASK = np.zeros(TEMPLATE.shape, bool)
for _r, _c in _STILL:
    if 0 <= _r < STILL_MASK.shape[0] and 0 <= _c < STILL_MASK.shape[1]:
        STILL_MASK[_r, _c] = True


def build_santa(W: int, H: int, reserve: int = 2):
    """Scale the template to the terminal. Returns target rows, cols and colour kinds."""
    th, tw = TEMPLATE.shape
    avail_h = max(H - reserve, 8)
    sy = min(avail_h / th, 1.7)
    sx = min(sy * 1.35, (W - 2) / tw)                 # cells are ~2x taller than wide
    out_h, out_w = max(int(th * sy), 1), max(int(tw * sx), 1)
    src_r = np.minimum(((np.arange(out_h) + 0.5) / sy).astype(int), th - 1)
    src_c = np.minimum(((np.arange(out_w) + 0.5) / sx).astype(int), tw - 1)
    patch = TEMPLATE[np.ix_(src_r, src_c)]

    # Re-draw the eyes at the output scale so they never lose a row or their glint:
    # white of the eye on both sides, black pupil, small light glint (right of the pupil).
    eye_codes = np.array([ord("S"), ord("E"), ord("H")])
    er, ec = np.nonzero(np.isin(TEMPLATE, eye_codes))
    patch[np.isin(patch, eye_codes)] = ord("P")
    w = max(4, int(round(4 * sx)))
    nrow = 2 if sy >= 0.55 else 1
    pattern = ["S" + "E" * (w - 3) + "H" + "S", "S" + "E" * (w - 2) + "S"][2 - nrow:]
    for side in (ec < (tw - 1) / 2.0, ec >= (tw - 1) / 2.0):          # left eye, right eye
        cr = (er[side].mean() + 0.5) * sy - 0.5                         # eye centre, output cells
        cc_ = (ec[side].mean() + 0.5) * sx - 0.5
        r0 = int(round(cr - (nrow - 1) / 2.0))
        c0 = int(round(cc_ - (w - 1) / 2.0))
        for i, line in enumerate(pattern):
            for j, chh in enumerate(line):
                if 0 <= r0 + i < out_h and 0 <= c0 + j < out_w:
                    patch[r0 + i, c0 + j] = ord(chh)
    still_patch = STILL_MASK[np.ix_(src_r, src_c)]                       # gift cells
    top, left = (avail_h - out_h) // 2, (W - out_w) // 2
    rr, cc = np.nonzero(patch)
    return rr + top, cc + left, patch[rr, cc], still_patch[rr, cc]


# =============================================================================
# 2. SMALL HELPERS
# =============================================================================
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def palette_color(hue):
    """Smoothly interpolate around the scatter palette. hue is in palette-index units."""
    i0 = np.floor(hue).astype(np.int64)
    f = smoothstep(0.0, 1.0, hue - i0)[:, None]
    return SCATTER_PAL[i0 % NP] * (1.0 - f) + SCATTER_PAL[(i0 + 1) % NP] * f


def pack(rgb):
    """float RGB (N,3) -> int32 key, quantised to steps of 8 so colour diffs stay cheap."""
    q = (np.clip(rgb, 0, 255).astype(np.int32) >> 3) << 3
    return (q[:, 0] << 16) | (q[:, 1] << 8) | q[:, 2]


# =============================================================================
# 3. PARTICLE SYSTEM
# =============================================================================
class SantaParticles:
    """
    Every Santa cell owns one particle.  Positions, velocities, targets and colours
    are NumPy arrays; each frame updates all of them at once.

    Forces:  wander field (flying)  ->  critically damped spring to target (attracted)
    Colour:  cycling scatter palette -> Santa colour, blended by distance to target
    """

    T_ATT = 6.5        # seconds when the first particles start to be attracted
    SPREAD = 4.0       # attraction start times are spread over this many seconds
    RAMP = 2.6         # time for one particle to reach full attraction
    T_FORM = 13.5      # roughly when Santa is complete (final display begins)
    K, CD = 16.0, 7.5  # spring stiffness / damping

    def __init__(self, W: int, H: int, rng: np.random.Generator):
        self.W, self.H, self.rng = W, H, rng
        # big banner needs room: ~90 columns and 30 rows; otherwise use the small one-line text
        self.big_cells = None
        if W >= 90 and H >= 30:
            br, bc, bi, _ = big_message_cells(BIG_TEXT, W, H - 6)
            self.big_cells = (br, bc, bi)
        tr, tc, kinds, gifts = build_santa(W, H, reserve=7 if self.big_cells else 2)
        n = tr.size
        self.n = n
        self.tgt = np.stack([tr, tc], 1).astype(np.float64)
        self.tr, self.tc = self.tgt[:, 0], self.tgt[:, 1]

        # final colours with a little lighting (lit from the upper left)
        nx = (self.tc - self.tc.mean()) / max(np.ptp(self.tc) / 2.0, 1.0)
        ny = (self.tr - self.tr.mean()) / max(np.ptp(self.tr) / 2.0, 1.0)
        # eyes and gifts never flicker, sparkle or shimmer
        self.still = np.isin(kinds, [ord("E"), ord("S"), ord("H")]) | gifts
        light = np.where(self.still, 1.0, 1.07 - 0.14 * nx - 0.05 * ny)
        self.base = np.clip(COL_LUT[kinds] * light[:, None], 0, 255)
        self.is_gold = (kinds == ord("Y")) & ~self.still

        # start: random positions everywhere, flung outward from the screen centre
        self.pos = np.stack([rng.uniform(0, H - 1, n), rng.uniform(0, W - 1, n)], 1)
        ctr = np.array([(H - 1) / 2.0, (W - 1) / 2.0])
        self.vel = (self.pos - ctr) * np.array([0.45, 0.45]) + rng.normal(0, 1, (n, 2)) * [2.0, 6.0]

        span = max(np.ptp(self.tr), 1.0)
        self.delay = np.clip(0.65 * rng.random(n) + 0.35 * (self.tr - self.tr.min()) / span, 0, 1)
        self.appear = rng.random(n) * 1.8
        self.ph = rng.uniform(0, TAU, n)
        self.ph2 = rng.uniform(0, TAU, n)
        self.rate = rng.uniform(2.0, 7.0, n)           # glyph swap speed while flying
        self.tw_rate = rng.uniform(0.8, 2.2, n)        # sparkle speed
        self.hue0 = rng.random(n) * NP
        self.hue_rate = rng.uniform(0.5, 1.4, n)
        gl = rng.choice(FINAL_IDS, n, p=FINAL_P)
        self.final_gl = np.where((kinds == ord("K")) | self.still, G["@"], gl)

        # decorative snow (falls) and sparkles (blink in place), shown once Santa forms
        cells = W * H
        ns = int(cells * 0.022) + 30
        self.sn_x = rng.uniform(0, W, ns)
        self.sn_y0 = rng.uniform(0, H + 2, ns)
        self.sn_v = rng.uniform(1.5, 4.5, ns)
        self.sn_sw = rng.uniform(1.0, 4.0, ns)
        self.sn_f = rng.uniform(0.4, 1.2, ns)
        self.sn_ph = rng.uniform(0, TAU, ns)
        self.sn_hue = rng.random(ns) * NP
        self.sn_g = rng.choice([G["."], G["*"], G["+"]], ns, p=[0.5, 0.3, 0.2])
        self.sn_show = rng.random(ns)
        nsp = int(cells * 0.012) + 24
        self.sp_r = rng.integers(0, H, nsp)
        self.sp_c = rng.integers(0, W, nsp)
        self.sp_rate = rng.uniform(1.0, 3.5, nsp)
        self.sp_ph = rng.uniform(0, TAU, nsp)
        self.sp_hue = rng.random(nsp) * NP
        self.sp_show = rng.random(nsp)

    # ---- physics -----------------------------------------------------------
    def attraction(self, t):
        """Per-particle attraction 0..1 (staggered so particles stream in one by one)."""
        return smoothstep(0.0, 1.0, (t - (self.T_ATT + self.delay * self.SPREAD)) / self.RAMP)

    def _step(self, t, dt, a):
        pos, vel = self.pos, self.vel
        r, c = pos[:, 0], pos[:, 1]
        # wander: a smooth flow field of travelling sine waves
        aw = np.empty_like(pos)
        aw[:, 0] = 3.0 * np.cos(c * 0.13 + t * 0.9 + self.ph) + 2.0 * np.sin(r * 0.30 - t * 0.6 + self.ph2)
        aw[:, 1] = 9.0 * np.sin(r * 0.25 + t * 0.8 + self.ph2) + 6.0 * np.cos(c * 0.07 - t * 0.5 + self.ph)
        # attraction: damped spring toward the target, plus a swirl so they spiral in
        d = self.tgt - pos
        swirl = (3.6 * a * (1.0 - a) * 0.35)[:, None] * np.stack([d[:, 1] * 0.5, -2.0 * d[:, 0]], 1)
        aa = self.K * d - self.CD * vel + swirl
        acc = aw * (1.0 - a)[:, None] + aa * a[:, None]
        vel += acc * dt
        vel *= (1.0 - 0.9 * dt * (1.0 - a))[:, None]
        pos += vel * dt
        # bounce off the terminal edges
        for ax, hi in ((0, self.H - 1), (1, self.W - 1)):
            p, v = pos[:, ax], vel[:, ax]
            lo = p < 0
            p[lo], v[lo] = -p[lo], np.abs(v[lo])
            up = p > hi
            p[up], v[up] = 2 * hi - p[up], -np.abs(v[up])
            np.clip(p, 0, hi, out=p)
        return d

    # ---- drawing -----------------------------------------------------------
    def render(self, t, dt):
        """Advance the simulation and return (glyph index, colour key) grids."""
        W, H = self.W, self.H
        gl = np.zeros((H, W), np.uint8)
        key = np.zeros((H, W), np.int32)

        a = self.attraction(t)
        d = self._step(t, dt, a)
        form = float(smoothstep(self.T_FORM - 3.0, self.T_FORM + 1.0, t))

        # ---------- decorative layer (under Santa) ----------
        g_dec = float(smoothstep(self.T_ATT + 3.0, self.T_ATT + 8.0, t))
        if g_dec > 0:
            ys = (self.sn_y0 + self.sn_v * t) % (H + 2) - 1
            xs = self.sn_x + self.sn_sw * np.sin(self.sn_f * t + self.sn_ph)
            col = palette_color(self.sn_hue + t * 0.25)
            col = col * 0.55 + 255.0 * 0.45                          # pastel
            r, c = np.rint(ys).astype(np.int64), np.rint(xs).astype(np.int64)
            ok = (self.sn_show < g_dec) & (r >= 0) & (r < H) & (c >= 0) & (c < W)
            gl[r[ok], c[ok]] = self.sn_g[ok]
            key[r[ok], c[ok]] = pack(col[ok])

            tw = np.maximum(0.0, np.sin(t * self.sp_rate + self.sp_ph)) ** 5
            ok = (tw > 0.25) & (self.sp_show < g_dec)
            col = palette_color(self.sp_hue + t * 0.4)
            col = col + (255.0 - col) * tw[:, None] * 0.7
            gsp = np.where(tw > 0.6, G["*"], G["+"])
            gl[self.sp_r[ok], self.sp_c[ok]] = gsp[ok]
            key[self.sp_r[ok], self.sp_c[ok]] = pack(col[ok])

        # ---------- Santa particles ----------
        since = t - self.appear
        vis = since > 0.0
        flash = np.exp(-np.maximum(since, 0.0) / 0.25)               # white pop when they appear

        # colour: cycling palette -> Santa colour as the particle approaches its target
        col = palette_color(t * self.hue_rate + self.hue0)
        dist = np.hypot(d[:, 0] * 2.0, d[:, 1])
        m = smoothstep(7.0, 1.0, dist) * smoothstep(0.2, 0.7, a)
        base = self.base.copy()
        base[self.is_gold] *= (0.88 + 0.12 * np.sin(t * 3.0 + self.ph[self.is_gold]))[:, None]
        col = col * (1.0 - m[:, None]) + base * m[:, None]
        col = col + (255.0 - col) * (flash * 0.9)[:, None]

        # final-display effects: a light sweep across Santa and random white sparkles
        sweep_pos = (t * 16.0) % (W + H + 60) - 30.0
        band = np.exp(-(((self.tc + 0.6 * self.tr) - sweep_pos) / 7.0) ** 2) * (~self.still)
        col = col + (255.0 - col) * (band * 0.40 * form * m)[:, None]
        tw = np.clip((np.sin(t * self.tw_rate + self.ph) - 0.93) / 0.07, 0.0, 1.0) * form * (~self.still)
        col = col + (255.0 - col) * (tw * 0.8)[:, None]
        col = col * np.where(self.still, 1.0, 0.97 + 0.03 * math.sin(t * 1.7))[:, None]

        # glyph: random ASCII while flying, a dense fixed one once settled (sparkles = '*')
        scat = SCATTER_IDS[((t * self.rate + self.ph).astype(np.int64)) % len(SCATTER_IDS)]
        glyph = np.where(a > 0.6, self.final_gl, scat)
        glyph = np.where((tw > 0.3) & (a > 0.6), G["*"], glyph)

        r = np.rint(self.pos[:, 0]).astype(np.int64)
        c = np.rint(self.pos[:, 1]).astype(np.int64)
        ok = vis & (r >= 0) & (r < H) & (c >= 0) & (c < W)
        gl[r[ok], c[ok]] = glyph[ok]
        key[r[ok], c[ok]] = pack(col[ok])

        # ---------- greeting under Santa ----------
        if self.big_cells is not None:
            if t > self.T_FORM - 1.0:
                br, bc, bi = self.big_cells
                shown = (t - self.T_FORM + 1.0) * 14.0            # letters appear one by one
                ok = bi < shown
                hue = bi * 0.3 + bc * 0.04 + t * 1.0              # colour ripples along the text
                i0 = np.floor(hue).astype(np.int64)
                f = smoothstep(0.0, 1.0, hue - i0)[:, None]
                col = FESTIVE[i0 % 4] * (1.0 - f) + FESTIVE[(i0 + 1) % 4] * f
                col = col * (1.0 - 0.10 * (br - (H - 6)))[:, None]          # soft top-to-bottom shading
                fresh = np.clip(shown - bi, 0.0, 1.0)
                col = col + (255.0 - col) * ((1.0 - fresh) * 0.8)[:, None]  # white flash on arrival
                glyph = np.where(((br + bc) & 1) == 0, G["@"], G["#"])
                gl[br[ok], bc[ok]] = glyph[ok]
                key[br[ok], bc[ok]] = pack(col[ok])
        elif H >= 12 and W > len(MESSAGE) + 2 and t > self.T_FORM - 1.0:
            shown = int(np.clip((t - self.T_FORM + 1.0) * 10.0, 0, len(MESSAGE)))
            x0 = (W - len(MESSAGE)) // 2
            for i in range(shown):
                if MESSAGE[i] != " ":
                    idx = (i * 0.5 + t * 1.2)
                    f = smoothstep(0.0, 1.0, idx - math.floor(idx))
                    cc = FESTIVE[int(idx) % 4] * (1 - f) + FESTIVE[(int(idx) + 1) % 4] * f
                    gl[H - 1, x0 + i] = MSG_IDS[i]
                    key[H - 1, x0 + i] = int(pack(cc[None, :])[0])
        return gl, key


# =============================================================================
# 4. TERMINAL RENDERER (ANSI true colour, diff-based updates)
# =============================================================================
def _enable_windows_vt() -> None:
    """Turn on ANSI escape processing on Windows consoles."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            k32.SetConsoleMode(handle, mode.value | 0x0001 | 0x0004)
            return
    except Exception:
        pass
    os.system("")  # classic trick that flips VT processing on in Windows 10+


class TerminalRenderer:
    MIN_COLS, MIN_ROWS = 50, 18

    def __init__(self):
        self.W = self.H = 0
        self.size = (0, 0)
        self._p_gl = self._p_key = None
        self._opened = False
        self._old_tty = self._tty_fd = self._msvcrt = None
        self._sgr_cache: dict[int, str] = {}

    # ---- lifecycle ---------------------------------------------------------
    def open(self):
        if self._opened:
            return
        self._opened = True
        _enable_windows_vt()
        self._open_input()
        bg = "\x1b[48;2;%d;%d;%dm" % BG
        # alternate screen, hide cursor, no auto-wrap, night background, clear
        self._write("\x1b[?1049h\x1b[?25l\x1b[?7l" + bg + "\x1b[2J\x1b[H")

    def close(self):
        """Always restore the terminal: colours, wrap, cursor, normal screen, keyboard."""
        if not self._opened:
            return
        self._opened = False
        try:
            sys.stdout.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
            sys.stdout.flush()
        except Exception:
            pass
        self._close_input()

    def _write(self, s: str):
        try:
            sys.stdout.write(s)
            sys.stdout.flush()
        except (BrokenPipeError, OSError):
            raise SystemExit(0)

    # ---- keyboard ('q' to quit) -------------------------------------------
    def _open_input(self):
        try:
            if os.name == "nt":
                import msvcrt
                self._msvcrt = msvcrt
                return
            import termios
            fd = sys.stdin.fileno()
            if not os.isatty(fd):
                return
            self._old_tty = termios.tcgetattr(fd)
            new = termios.tcgetattr(fd)
            new[3] &= ~(termios.ECHO | termios.ICANON)      # keep ISIG so Ctrl+C works
            new[6][termios.VMIN] = 0
            new[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSADRAIN, new)
            self._tty_fd = fd
        except Exception:
            self._old_tty = self._tty_fd = None

    def _close_input(self):
        if self._old_tty is not None and self._tty_fd is not None:
            try:
                import termios
                termios.tcsetattr(self._tty_fd, termios.TCSAFLUSH, self._old_tty)
            except Exception:
                pass
        self._old_tty = self._tty_fd = None

    def poll_quit(self) -> bool:
        try:
            if self._msvcrt is not None:
                quit_ = False
                while self._msvcrt.kbhit():
                    if self._msvcrt.getwch() in ("q", "Q"):
                        quit_ = True
                return quit_
            if self._tty_fd is not None:
                import select
                if select.select([self._tty_fd], [], [], 0)[0]:
                    return b"q" in os.read(self._tty_fd, 256).lower()
        except Exception:
            pass
        return False

    # ---- geometry ----------------------------------------------------------
    @staticmethod
    def terminal_size():
        try:
            s = os.get_terminal_size(sys.stdout.fileno())
        except (OSError, ValueError):
            s = shutil.get_terminal_size((100, 30))
        return s.columns, s.lines

    def too_small(self, cols, rows):
        return cols < self.MIN_COLS or rows < self.MIN_ROWS

    def set_size(self, cols, rows):
        self.size = (cols, rows)
        self.W, self.H = cols, rows
        self._p_gl = np.zeros((rows, cols), np.uint8)
        self._p_key = np.zeros((rows, cols), np.int32)
        self._write("\x1b[2J")

    def show_message(self, text):
        self._write("\x1b[2J\x1b[H\x1b[0m" + text[: max(1, self.size[0] - 1)])

    # ---- drawing -----------------------------------------------------------
    def present(self, gl, key):
        """Send only the cells that changed since the previous frame."""
        changed = (gl != self._p_gl) | ((gl != 0) & (key != self._p_key))
        changed[-1, -1] = False                  # never touch the bottom-right cell
        ri, ci = np.nonzero(changed)
        if ri.size:
            gs = gl[ri, ci].tolist()
            ks = key[ri, ci].tolist()
            cache, glyphs = self._sgr_cache, GLYPHS
            out = []
            add = out.append
            lr = lc = -5
            cur = -1
            for r, c, g, k in zip(ri.tolist(), ci.tolist(), gs, ks):
                if r != lr or c != lc + 1:
                    add("\x1b[%d;%dH" % (r + 1, c + 1))
                if g and k != cur:
                    s = cache.get(k)
                    if s is None:
                        s = cache[k] = "\x1b[38;2;%d;%d;%dm" % (k >> 16, (k >> 8) & 255, k & 255)
                    add(s)
                    cur = k
                add(glyphs[g])
                lr, lc = r, c
            self._write("".join(out))
        np.copyto(self._p_gl, gl)
        np.copyto(self._p_key, key)


# =============================================================================
# 5. MAIN LOOP
# =============================================================================
def _signal_exit(signum, frame):  # pragma: no cover
    raise SystemExit(128 + signum)


def run(fps: float, speed: float, seed, duration: float) -> None:
    renderer = TerminalRenderer()
    atexit.register(renderer.close)
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is not None:
            try:
                signal.signal(sig, _signal_exit)
            except (ValueError, OSError):
                pass

    rng = np.random.default_rng(seed)
    system = None
    frame_dt = 1.0 / max(1.0, fps)
    try:
        renderer.open()
        t0 = last = next_frame = time.perf_counter()
        while True:
            now = time.perf_counter()
            if duration > 0 and now - t0 >= duration:
                break
            if renderer.poll_quit():
                break

            cols, rows = renderer.terminal_size()
            if (cols, rows) != renderer.size:                 # first frame or resized
                if renderer.too_small(cols, rows):
                    renderer.size = (cols, rows)
                    renderer.show_message("Please enlarge the terminal (min %dx%d)"
                                          % (renderer.MIN_COLS, renderer.MIN_ROWS))
                    system = None
                else:
                    renderer.set_size(cols, rows)
                    system = SantaParticles(cols, rows, rng)
                    t0 = now                                  # restart the show after a resize
            if system is not None:
                dt = min(now - last, 0.05) * speed
                gl, key = system.render((now - t0) * speed, dt)
                renderer.present(gl, key)
            last = now

            # frame pacing: sleep only for what is left of this frame's budget
            next_frame += frame_dt
            delay = next_frame - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                next_frame = time.perf_counter()
    except KeyboardInterrupt:
        pass
    finally:
        renderer.close()
    if sys.stdout.isatty():
        print("Merry Christmas!")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ASCII particle Santa Claus. Ctrl+C or q to quit.")
    p.add_argument("--fps", type=float, default=30.0, help="target frame rate (default 30)")
    p.add_argument("--speed", type=float, default=1.0, help="animation speed multiplier")
    p.add_argument("--seed", type=int, default=None, help="random seed for a repeatable show")
    p.add_argument("--duration", type=float, default=0.0, help="exit automatically after N seconds")
    a = p.parse_args(argv)
    if not sys.stdout.isatty():
        sys.stderr.write("santa.py must be run in an interactive terminal.\n")
        return 1
    run(a.fps, a.speed, a.seed, a.duration)
    return 0


if __name__ == "__main__":
    sys.exit(main())