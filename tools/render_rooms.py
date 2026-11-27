"""Render a low-res 3D picture for every room in data.py into images/.

A tiny CPU ray tracer (no dependencies besides pygame for saving PNG):
axis-aligned boxes and spheres, point/directional lights with hard shadows,
one mirror bounce, fog, bloom, colour grading and ordered dithering.

Usage:
    .venv/bin/python tools/render_rooms.py            # all rooms
    .venv/bin/python tools/render_rooms.py hallway    # only some rooms
"""
import math
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from data import GAME_STATE  # noqa: E402

W, H = 320, 120
INF = 1e30
EPS = 1e-3
BOX, SPH = 0, 1


# ---------------------------------------------------------------- primitives

def box(x0, y0, z0, x1, y1, z1, color, mat="d", tex=None, refl_only=False):
    g = (min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1))
    return (BOX, g, color, mat, tex, refl_only)


def sph(x, y, z, r, color, mat="d", tex=None, refl_only=False):
    return (SPH, (x, y, z, r), color, mat, tex, refl_only)


def intersect(ox, oy, oz, dx, dy, dz, objs, depth, maxt=INF, shadow=False):
    ix = 1.0 / dx if dx else INF
    iy = 1.0 / dy if dy else INF
    iz = 1.0 / dz if dz else INF
    best, hit, nx, ny, nz = maxt, None, 0.0, 0.0, 0.0
    for ob in objs:
        if ob[5] and depth == 0:
            continue
        if shadow and ob[3] == "e":
            continue
        g = ob[1]
        if ob[0] == BOX:
            t1 = (g[0] - ox) * ix
            t2 = (g[3] - ox) * ix
            if t1 > t2:
                t1, t2 = t2, t1
            tn, tf, ax = t1, t2, 0
            t1 = (g[1] - oy) * iy
            t2 = (g[4] - oy) * iy
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tn:
                tn, ax = t1, 1
            if t2 < tf:
                tf = t2
            t1 = (g[2] - oz) * iz
            t2 = (g[5] - oz) * iz
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tn:
                tn, ax = t1, 2
            if t2 < tf:
                tf = t2
            if tn > tf or tn < EPS or tn >= best:
                continue
            if shadow:
                return tn, ob, 0, 0, 0
            best, hit = tn, ob
            if ax == 0:
                nx, ny, nz = (-1.0 if dx > 0 else 1.0), 0.0, 0.0
            elif ax == 1:
                nx, ny, nz = 0.0, (-1.0 if dy > 0 else 1.0), 0.0
            else:
                nx, ny, nz = 0.0, 0.0, (-1.0 if dz > 0 else 1.0)
        else:
            cx, cy, cz, r = g
            lx, ly, lz = ox - cx, oy - cy, oz - cz
            b = lx * dx + ly * dy + lz * dz
            disc = b * b - (lx * lx + ly * ly + lz * lz - r * r)
            if disc < 0:
                continue
            t = -b - math.sqrt(disc)
            if t < EPS or t >= best:
                continue
            if shadow:
                return t, ob, 0, 0, 0
            best, hit = t, ob
            nx = (ox + dx * t - cx) / r
            ny = (oy + dy * t - cy) / r
            nz = (oz + dz * t - cz) / r
    return best, hit, nx, ny, nz


# ---------------------------------------------------------------- textures

def hash1(n):
    s = math.sin(n * 12.9898) * 43758.5453
    return s - math.floor(s)


def snoise(x, y):
    return (math.sin(x * 1.0 + math.sin(y * 1.3) * 1.7) * math.sin(y * 1.1 + math.sin(x * 0.7) * 2.1)
            + 0.5 * math.sin(x * 2.3 + y * 1.9 + math.sin(x * 3.1))) / 1.5


def surface_uv(x, y, z, nx, ny, nz):
    if abs(ny) > 0.5:
        return x, z
    if abs(nx) > 0.5:
        return z, y
    return x, y


def texture(name, x, y, z, nx, ny, nz):
    if name is None:
        return 1.0
    u, v = surface_uv(x, y, z, nx, ny, nz)
    grime = 1.0 - 0.25 * max(0.0, snoise(u * 1.7 + 3.1, v * 2.3))
    if name == "wood":
        plank = math.floor(u * 5)
        f = u * 5 - plank
        if f < 0.06:
            return 0.3
        h = hash1(plank)
        return (0.7 + 0.3 * h + 0.1 * math.sin(v * 25 + h * 10 + math.sin(v * 3) * 2)) * grime
    if name == "wall":
        if v < 0.9 and abs(ny) < 0.5:
            return (0.55 if v < 0.86 else 0.3) * grime
        return (0.9 + 0.08 * math.sin(u * 45)) * (1.0 - 0.4 * max(0.0, snoise(u * 0.9, v * 1.4))) * grime
    if name == "brick":
        row = math.floor(v / 0.18)
        uu = u / 0.42 + (0.5 if row % 2 else 0.0)
        col = math.floor(uu)
        if v / 0.18 - row < 0.12 or uu - col < 0.06:
            return 0.35 * grime
        return (0.65 + 0.35 * hash1(row * 57 + col)) * grime
    if name == "tile":
        a, b = u / 0.25, v / 0.25
        if a - math.floor(a) < 0.06 or b - math.floor(b) < 0.06:
            return 0.45 * grime
        return (1.0 if (math.floor(a) + math.floor(b)) % 2 else 0.8) * grime
    if name == "concrete":
        return (0.75 + 0.25 * snoise(u * 3.1, v * 2.7) * snoise(u * 0.7, v * 0.9)) * grime
    if name == "cloth":
        return 0.7 + 0.3 * math.sin(u * 14 + math.sin(v * 2)) ** 2
    if name == "metal":
        return (0.8 + 0.2 * snoise(u * 6, v * 6)) * grime
    if name == "grass":
        return 0.55 + 0.45 * abs(snoise(u * 9.0, v * 11.0))
    if name == "roof":
        row = math.floor(v * 6 if abs(ny) < 0.5 else z * 4)
        return (0.6 + 0.4 * hash1(row * 7 + math.floor(u * 4))) * grime
    if name == "ripple":
        r = math.hypot(u, v - 1.3)
        return 0.8 + 0.2 * math.sin(r * 22 + math.sin(u * 9) * 1.5)
    return 1.0


# ---------------------------------------------------------------- shading

class Scene:
    def __init__(self, objs, lights, cam, target, fov=75, amb=(0.01, 0.01, 0.012),
                 fog=0.1, fogcol=(0.0, 0.0, 0.0), sky=None, tint=(1.0, 1.0, 1.0),
                 exposure=2.0, desat=0.35):
        self.objs, self.lights = objs, lights
        self.cam, self.target, self.fov = cam, target, fov
        self.amb, self.fog, self.fogcol = amb, fog, fogcol
        self.sky, self.tint, self.exposure, self.desat = sky, tint, exposure, desat


def sky_color(scene, dx, dy, dz):
    if scene.sky is None:
        return scene.fogcol
    zen, hor, stars = scene.sky
    k = min(1.0, max(0.0, dy * 2.5))
    c = [hor[i] + (zen[i] - hor[i]) * k for i in range(3)]
    if stars and dy > 0.05:
        h = hash1(math.floor(dx * 300) * 31.7 + math.floor(dy * 300) * 17.3 + math.floor(dz * 300) * 7.1)
        if h > 0.996:
            c = [ci + 1.2 for ci in c]
    return c


def trace(scene, ox, oy, oz, dx, dy, dz, depth=0):
    t, ob, nx, ny, nz = intersect(ox, oy, oz, dx, dy, dz, scene.objs, depth)
    if ob is None:
        return sky_color(scene, dx, dy, dz)
    px, py, pz = ox + dx * t, oy + dy * t, oz + dz * t
    _, _, color, mat, tex, _ = ob
    k = texture(tex, px, py, pz, nx, ny, nz)
    cr, cg, cb = color[0] * k, color[1] * k, color[2] * k

    if mat == "e":
        r, g, b = cr, cg, cb
    elif mat == "r" and depth < 2:
        d = dx * nx + dy * ny + dz * nz
        rx, ry, rz = dx - 2 * d * nx, dy - 2 * d * ny, dz - 2 * d * nz
        rr = trace(scene, px + nx * EPS, py + ny * EPS, pz + nz * EPS, rx, ry, rz, depth + 1)
        r, g, b = rr[0] * cr, rr[1] * cg, rr[2] * cb
    else:
        ar, ag, ab = scene.amb
        r, g, b = cr * ar, cg * ag, cb * ab
        spec = 0.7 if mat == "m" else 0.45 if mat == "w" else 0.0
        sx, sy, sz = px + nx * EPS, py + ny * EPS, pz + nz * EPS
        for light in scene.lights:
            kind, lp, lc, li = light
            if kind == "p":
                lx, ly, lz = lp[0] - px, lp[1] - py, lp[2] - pz
                dist = math.sqrt(lx * lx + ly * ly + lz * lz)
                lx, ly, lz = lx / dist, ly / dist, lz / dist
                atten = li / (1.0 + dist * dist)
                maxt = dist - EPS
            else:
                ln = math.sqrt(lp[0] ** 2 + lp[1] ** 2 + lp[2] ** 2)
                lx, ly, lz = lp[0] / ln, lp[1] / ln, lp[2] / ln
                atten, maxt = li, INF
            ndl = nx * lx + ny * ly + nz * lz
            if ndl <= 0:
                continue
            if intersect(sx, sy, sz, lx, ly, lz, scene.objs, depth + 1, maxt, True)[1] is not None:
                continue
            diff = ndl * atten
            r += cr * lc[0] * diff
            g += cg * lc[1] * diff
            b += cb * lc[2] * diff
            if spec:
                hx, hy, hz = lx - dx, ly - dy, lz - dz
                hn = math.sqrt(hx * hx + hy * hy + hz * hz) or 1.0
                s = max(0.0, (nx * hx + ny * hy + nz * hz) / hn) ** 60 * spec * atten
                r += lc[0] * s
                g += lc[1] * s
                b += lc[2] * s

    f = math.exp(-t * scene.fog)
    fr, fg, fb = scene.fogcol
    return [r * f + fr * (1 - f), g * f + fg * (1 - f), b * f + fb * (1 - f)]


BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def blur(buf, radius):
    out = [[0.0, 0.0, 0.0] for _ in range(W * H)]
    span = 2 * radius + 1
    for j in range(H):
        for i in range(W):
            s = [0.0, 0.0, 0.0]
            for k in range(-radius, radius + 1):
                c = buf[j * W + min(W - 1, max(0, i + k))]
                s[0] += c[0]; s[1] += c[1]; s[2] += c[2]
            out[j * W + i] = [s[0] / span, s[1] / span, s[2] / span]
    res = [[0.0, 0.0, 0.0] for _ in range(W * H)]
    for j in range(H):
        for i in range(W):
            s = [0.0, 0.0, 0.0]
            for k in range(-radius, radius + 1):
                c = out[min(H - 1, max(0, j + k)) * W + i]
                s[0] += c[0]; s[1] += c[1]; s[2] += c[2]
            res[j * W + i] = [s[0] / span, s[1] / span, s[2] / span]
    return res


def render(scene):
    cx, cy, cz = scene.cam
    fx, fy, fz = (scene.target[i] - scene.cam[i] for i in range(3))
    fl = math.sqrt(fx * fx + fy * fy + fz * fz)
    fx, fy, fz = fx / fl, fy / fl, fz / fl
    rx, ry, rz = -fz, 0.0, fx  # forward x up(0,1,0)
    rl = math.sqrt(rx * rx + rz * rz) or 1.0
    rx, rz = rx / rl, rz / rl
    ux, uy, uz = ry * fz - rz * fy, rz * fx - rx * fz, rx * fy - ry * fx
    th = math.tan(math.radians(scene.fov) / 2)

    buf = []
    for j in range(H):
        py = (1 - 2 * (j + 0.5) / H) * th * H / W
        for i in range(W):
            px = (2 * (i + 0.5) / W - 1) * th
            dx, dy, dz = fx + rx * px + ux * py, fy + ry * px + uy * py, fz + rz * px + uz * py
            dl = math.sqrt(dx * dx + dy * dy + dz * dz)
            buf.append(trace(scene, cx, cy, cz, dx / dl, dy / dl, dz / dl))

    # bloom
    bright = [[max(0.0, c[0] - 0.8), max(0.0, c[1] - 0.8), max(0.0, c[2] - 0.8)] for c in buf]
    glow = blur(blur(bright, 3), 3)

    out = bytearray()
    levels = 7
    seed = 0
    for j in range(H):
        for i in range(W):
            c = buf[j * W + i]
            gl = glow[j * W + i]
            r, g, b = (c[k] + gl[k] * 1.4 for k in range(3))
            # tone map + grade
            r, g, b = (1 - math.exp(-r * scene.exposure), 1 - math.exp(-g * scene.exposure),
                       1 - math.exp(-b * scene.exposure))
            lum = 0.3 * r + 0.59 * g + 0.11 * b
            d = scene.desat
            r, g, b = r + (lum - r) * d, g + (lum - g) * d, b + (lum - b) * d
            r, g, b = r * scene.tint[0], g * scene.tint[1], b * scene.tint[2]
            # vignette
            vx, vy = (i / W - 0.5) * 2, (j / H - 0.5) * 2
            v = max(0.0, 1 - 0.35 * (vx * vx + vy * vy * 0.8))
            r, g, b = r * v, g * v, b * v
            # gamma, grain, ordered dither
            seed += 1
            grain = (hash1(seed * 1.37 + 11.3) - 0.5) * 0.05
            th_ = (BAYER[j % 4][i % 4] + 0.5) / 16 - 0.5
            for ch in (r, g, b):
                x = max(0.0, ch) ** (1 / 2.2) + grain
                q = math.floor(x * levels + th_ + 0.5) / levels
                out.append(max(0, min(255, int(q * 255))))
    return pygame.image.frombuffer(bytes(out), (W, H), "RGB")


# ---------------------------------------------------------------- scene kit

BLACK = (0.006, 0.006, 0.007)
DARKWOOD = (0.14, 0.08, 0.045)
WOOD = (0.24, 0.15, 0.08)
WALL = (0.16, 0.17, 0.14)
BRICK = (0.22, 0.12, 0.09)
CONCRETE = (0.18, 0.18, 0.17)
METAL = (0.2, 0.19, 0.18)
RUST = (0.32, 0.16, 0.07)
BRASS = (0.5, 0.35, 0.12)
PALE = (0.33, 0.33, 0.31)
SKIN = (0.42, 0.33, 0.28)
YELLOW_EYE = (6.0, 4.5, 0.6)
RED_EYE = (7.0, 0.35, 0.12)
WARM = (1.0, 0.72, 0.4)
MOON = (0.42, 0.52, 1.0)


def room(w, h, d, wall=WALL, floor=WOOD, wtex="wall", ftex="wood", back=True):
    hw = w / 2
    objs = [
        box(-hw - 1, -1, -1, hw + 1, 0, d + 1, floor, tex=ftex),
        box(-hw - 1, h, -1, hw + 1, h + 1, d + 1, wall, tex="concrete"),
        box(-hw - 1, 0, -1, -hw, h, d + 1, wall, tex=wtex),
        box(hw, 0, -1, hw + 1, h, d + 1, wall, tex=wtex),
        box(-hw, 0, d, hw, h, d + 1, wall, tex=wtex),
    ]
    if back:
        objs.append(box(-hw, 0, -1, hw, h, 0, wall, tex=wtex))
    return objs


def figure(x, z, h=2.1, col=BLACK, wide=0.5):
    return [
        box(x - wide / 2, 0, z - 0.15, x + wide / 2, h * 0.8, z + 0.15, col),
        sph(x, h * 0.88, z, h * 0.085, col),
        box(x - wide / 2 - 0.11, h * 0.25, z - 0.05, x - wide / 2 - 0.02, h * 0.78, z + 0.05, col),
        box(x + wide / 2 + 0.02, h * 0.25, z - 0.05, x + wide / 2 + 0.11, h * 0.78, z + 0.05, col),
    ]


def eyes(x, y, z, col=YELLOW_EYE, gap=0.13, r=0.022):
    return [sph(x - gap / 2, y, z, r, col, "e"), sph(x + gap / 2, y, z, r, col, "e")]


def bed(x0, z0):
    return [
        box(x0, 0, z0, x0 + 1.8, 0.4, z0 + 2.3, DARKWOOD, tex="wood"),
        box(x0 + 0.05, 0.4, z0 + 0.05, x0 + 1.75, 0.62, z0 + 2.25, (0.42, 0.4, 0.34), tex="cloth"),
        box(x0 + 0.2, 0.62, z0 + 0.1, x0 + 1.6, 0.74, z0 + 0.5, (0.5, 0.48, 0.42), tex="cloth"),
        box(x0, 0, z0 - 0.1, x0 + 1.8, 1.2, z0, DARKWOOD, tex="wood"),
    ]


def table_with_lamp(note=True):
    objs = [
        box(0.4, 0.75, 0.6, 1.9, 0.82, 1.6, WOOD, tex="wood"),
        box(1.5, 0.86, 0.98, 1.54, 1.2, 1.02, METAL, "m"),
        box(1.42, 0.82, 0.9, 1.62, 0.86, 1.1, METAL, "m"),
        box(1.32, 1.2, 0.82, 1.72, 1.42, 1.18, (1.4, 0.9, 0.35), "e", tex="cloth"),
    ]
    for lx in (0.45, 1.8):
        for lz in (0.65, 1.5):
            objs.append(box(lx, 0, lz, lx + 0.06, 0.75, lz + 0.06, DARKWOOD))
    if note:
        objs.append(box(0.65, 0.82, 1.05, 1.05, 0.825, 1.38, (0.7, 0.66, 0.55)))
    return objs


LAMP = ("p", (1.52, 1.12, 1.0), WARM, 7.0)


def basement_base(door="closed"):
    objs = room(8, 3, 9, wall=BRICK, floor=CONCRETE, wtex="brick", ftex="concrete")
    objs += [
        box(-3.7, 0, 1.0, -2.3, 0.4, 2.2, METAL, tex="metal"),
        box(-3.7, 0.9, 1.0, -2.3, 1.5, 2.2, METAL, tex="metal"),
        box(-3.7, 0.4, 1.0, -3.3, 0.9, 2.2, METAL, tex="metal"),
        box(-2.7, 0.4, 1.0, -2.3, 0.9, 2.2, METAL, tex="metal"),
        box(-3.3, 0.4, 1.0, -2.7, 0.9, 1.2, BLACK),
        box(-2.7, 0.4, 2.2, -2.66, 0.9, 2.7, METAL, "m"),
        box(-3.15, 1.5, 1.4, -2.85, 3.0, 1.7, METAL, tex="metal"),
        # well
        box(-0.8, 0, 4.2, 0.8, 0.8, 4.4, (0.3, 0.28, 0.25), tex="brick"),
        box(-0.8, 0, 2.6, 0.8, 0.8, 2.8, (0.3, 0.28, 0.25), tex="brick"),
        box(-0.8, 0, 2.8, -0.6, 0.8, 4.2, (0.3, 0.28, 0.25), tex="brick"),
        box(0.6, 0, 2.8, 0.8, 0.8, 4.2, (0.3, 0.28, 0.25), tex="brick"),
        box(-0.6, 0, 2.8, 0.6, 0.78, 4.2, (0, 0, 0)),
        box(-0.75, 0.8, 3.45, -0.65, 1.9, 3.55, DARKWOOD),
        box(0.65, 0.8, 3.45, 0.75, 1.9, 3.55, DARKWOOD),
        box(-0.75, 1.9, 3.45, 0.75, 2.0, 3.55, DARKWOOD),
        box(-0.02, 1.0, 3.48, 0.02, 1.9, 3.52, (0.3, 0.25, 0.15)),
        box(-0.12, 0.85, 3.38, 0.12, 1.0, 3.62, WOOD, tex="wood"),
        # pipes and bulb
        box(-4, 2.7, 0.3, 4, 2.8, 0.4, RUST, tex="metal"),
        box(-0.01, 2.4, 5, 0.01, 3, 5.02, BLACK),
        sph(0, 2.35, 5, 0.05, (3, 2.2, 1.0), "e"),
    ]
    if door == "closed":
        objs.append(box(1.9, 0, 0, 3.3, 2.2, 0.15, (0.12, 0.1, 0.09), "m", tex="metal"))
        objs.append(box(1.9, 0, 0.15, 3.3, 0.03, 0.18, (6, 4, 2), "e"))
        for rx in (2.0, 3.2):
            for ry in (0.3, 1.1, 1.9):
                objs.append(sph(rx, ry, 0.15, 0.03, METAL, "m"))
    else:
        objs.append(box(1.9, 1.5, 0, 3.3, 3.0, 0.15, (0.12, 0.1, 0.09), "m", tex="metal"))
        objs.append(box(1.9, 0, 0.01, 3.3, 1.5, 0.02, (7, 6.5, 5.5), "e"))
    return objs


BASEMENT_BULB = ("p", (0, 2.2, 5), WARM, 3.5)


# ---------------------------------------------------------------- the rooms

def s_dark_room():
    objs = room(5, 2.6, 6) + bed(-2.5, 1.0)
    objs += [
        box(0.6, 1.0, -0.05, 2.0, 2.1, 0.01, (0.2, 0.28, 0.55), "e"),
        box(1.27, 1.0, 0, 1.33, 2.1, 0.06, DARKWOOD),
        box(0.6, 1.52, 0, 2.0, 1.58, 0.06, DARKWOOD),
        box(0.52, 0.92, 0, 2.08, 1.0, 0.12, DARKWOOD),
        box(0.52, 2.1, 0, 2.08, 2.18, 0.08, DARKWOOD),
        box(0.3, 0.8, 0.05, 0.62, 2.4, 0.18, (0.25, 0.04, 0.04), tex="cloth"),
        box(1.6, 0, 3.0, 2.1, 0.45, 3.5, WOOD, tex="wood"),
        box(1.6, 0.45, 3.45, 2.1, 1.1, 3.5, WOOD, tex="wood"),
    ]
    objs += figure(-2.15, 0.35, h=2.0) + eyes(-2.15, 1.78, 0.18)
    return Scene(objs, [("p", (1.3, 1.6, 0.7), MOON, 2.4)], (0.6, 1.55, 5.7), (-0.4, 1.1, 0), fov=75)


def s_under_bed():
    objs = room(5, 2.6, 6)
    objs += [
        box(-1.6, 0.42, 0.3, 1.6, 0.47, 3.2, DARKWOOD, tex="wood"),
        box(-1.6, 0, 0.3, -1.5, 0.47, 3.2, DARKWOOD),
        box(1.5, 0, 0.3, 1.6, 0.47, 3.2, DARKWOOD),
        box(0.25, 0, 1.6, 0.45, 0.015, 1.625, BRASS, "m"),
        box(0.4, 0, 1.625, 0.42, 0.012, 1.66, BRASS, "m"),
        sph(0.21, 0.0, 1.612, 0.035, BRASS, "m"),
        sph(-0.03, 0.18, 0.45, 0.22, BLACK),
        sph(-0.7, 0.0, 2.2, 0.06, (0.2, 0.2, 0.2)),
        sph(0.8, 0.0, 1.0, 0.08, (0.2, 0.2, 0.2)),
    ]
    objs += eyes(-0.03, 0.22, 0.24, col=(4, 5, 0.6), gap=0.12, r=0.02)
    return Scene(objs, [("p", (0.2, 0.3, 4.0), WARM, 1.0)], (0.1, 0.17, 3.6), (0, 0.13, 0), fov=70, fog=0.18)


def s_key_taken():
    objs = room(5, 2.6, 11) + bed(-2.5, 0.8)
    z = 8.4
    objs += [
        box(-0.4, 0, z, 0.4, 1.7, z + 0.3, BLACK),
        sph(0, 1.85, z + 0.15, 0.25, BLACK),
        sph(-0.2, 2.1, z + 0.15, 0.07, BLACK),
        sph(0.2, 2.1, z + 0.15, 0.07, BLACK),
        box(-0.75, 0.4, z + 0.1, -0.45, 1.6, z + 0.2, BLACK),
        box(0.45, 0.4, z + 0.1, 0.75, 1.6, z + 0.2, BLACK),
        box(-0.78, 0.15, z + 0.1, -0.74, 0.4, z + 0.2, BLACK),
        box(-0.62, 0.2, z + 0.1, -0.58, 0.4, z + 0.2, BLACK),
        box(0.58, 0.2, z + 0.1, 0.62, 0.4, z + 0.2, BLACK),
        box(0.74, 0.15, z + 0.1, 0.78, 0.4, z + 0.2, BLACK),
    ]
    return Scene(objs, [("p", (0.2, 1.4, 10.6), WARM, 40), ("p", (0, 2.3, 2.0), (0.5, 0.55, 0.7), 0.5)], (0.3, 1.3, 3.4), (-0.1, 1.3, 11), fov=72)


def s_monster_room():
    objs = room(5, 2.6, 6, wall=(0.1, 0.1, 0.09))
    objs += [
        box(-0.9, 0, 1.3, 0.9, 2.0, 1.9, BLACK),
        sph(-0.8, 1.95, 1.6, 0.42, BLACK),
        sph(0.8, 1.95, 1.6, 0.42, BLACK),
        sph(0, 2.25, 1.5, 0.5, BLACK),
        box(-1.45, 0.3, 1.4, -1.05, 1.9, 1.7, BLACK),
        box(1.05, 0.3, 1.4, 1.45, 1.9, 1.7, BLACK),
        box(-0.28, 1.98, 0.98, 0.28, 2.02, 1.05, (3, 0.15, 0.05), "e"),
    ]
    objs += eyes(0, 2.36, 1.02, col=RED_EYE, gap=0.36, r=0.055)
    for k in range(4):
        objs.append(box(-1.45 + k * 0.11, 0.05, 1.5, -1.41 + k * 0.11, 0.3, 1.6, BLACK))
        objs.append(box(1.05 + k * 0.11, 0.05, 1.5, 1.09 + k * 0.11, 0.3, 1.6, BLACK))
    lights = [("p", (0, 1.2, 0.5), (1.0, 0.08, 0.04), 7), ("p", (0, 0.4, 4.5), (0.4, 0.1, 0.1), 1.0)]
    return Scene(objs, lights, (0, 1.35, 4.8), (0, 1.85, 1.5), fov=75, fog=0.15, tint=(1.1, 0.9, 0.9))


def s_window():
    objs = room(5, 2.6, 4)
    objs += [
        box(-1.0, 0.8, -0.05, 1.0, 2.2, 0.0, (0.1, 0.15, 0.32), "e"),
        box(-1.1, 0.7, 0, -1.0, 2.3, 0.1, DARKWOOD), box(1.0, 0.7, 0, 1.1, 2.3, 0.1, DARKWOOD),
        box(-1.1, 2.2, 0, 1.1, 2.3, 0.1, DARKWOOD), box(-1.2, 0.7, 0, 1.2, 0.8, 0.2, DARKWOOD),
        box(-0.03, 0.8, 0, 0.03, 2.2, 0.06, DARKWOOD), box(-1, 1.47, 0, 1, 1.53, 0.06, DARKWOOD),
        # hand pressed against the glass
        box(0.25, 1.6, 0, 0.5, 1.85, 0.01, BLACK),
        box(0.26, 1.85, 0, 0.3, 2.1, 0.01, BLACK), box(0.32, 1.85, 0, 0.36, 2.15, 0.01, BLACK),
        box(0.38, 1.85, 0, 0.42, 2.12, 0.01, BLACK), box(0.44, 1.85, 0, 0.48, 2.04, 0.01, BLACK),
        box(0.5, 1.64, 0, 0.6, 1.72, 0.01, BLACK), box(0.33, 1.35, 0, 0.45, 1.6, 0.01, BLACK),
        # scratches
        box(-0.62, 1.0, 0, -0.6, 1.42, 0.005, (0.5, 0.6, 0.9), "e"),
        box(-0.55, 0.95, 0, -0.53, 1.4, 0.005, (0.5, 0.6, 0.9), "e"),
        box(-0.48, 1.02, 0, -0.46, 1.38, 0.005, (0.5, 0.6, 0.9), "e"),
        # curtains
        box(-1.75, 0.4, 0.1, -1.1, 2.5, 0.25, (0.22, 0.03, 0.03), tex="cloth"),
        box(1.1, 0.4, 0.1, 1.75, 2.5, 0.25, (0.22, 0.03, 0.03), tex="cloth"),
        box(-1.9, 2.5, 0.12, 1.9, 2.54, 0.2, METAL),
    ]
    return Scene(objs, [("p", (0, 1.6, 0.7), MOON, 1.8)], (0.2, 1.5, 3.6), (0, 1.45, 0), fov=70)


def s_outside_fall():
    objs = [
        box(-100, -1, -200, 100, 0, 100, (0.08, 0.08, 0.09), tex="concrete"),
        box(-100, 0, -10.5, 100, 0.02, -9.5, (0.4, 0.38, 0.3)),
        box(-30, 0, 2, 30, 42, 30, (0.12, 0.11, 0.1), tex="brick"),
        box(-30, 0, -45, 30, 35, -25, (0.07, 0.07, 0.08), tex="concrete"),
        box(-1, 40.1, 1.5, 1, 40.35, 2.2, CONCRETE, tex="concrete"),
    ]
    for wx, wy in ((-14, 30), (-6, 22), (4, 27), (12, 18), (-10, 12), (8, 8), (0, 15)):
        objs.append(box(wx, wy, -25.05, wx + 1.4, wy + 2, -25.0, (1.6, 1.2, 0.6), "e"))
    for wy in (6, 13, 20, 27, 34):
        objs.append(box(-0.7, wy, 1.98, 0.7, wy + 1.8, 2.0, (0.05, 0.06, 0.08), "r"))
    lights = []
    for lx in (-16, -8, 0, 8, 16):
        objs.append(box(lx - 0.05, 0, -15.05, lx + 0.05, 4, -14.95, METAL))
        objs.append(sph(lx, 4.1, -15, 0.2, (5, 3, 1.2), "e"))
    for lx in (-8, 0, 8):
        lights.append(("p", (lx, 3.8, -14.6), (1.0, 0.6, 0.25), 25))
    return Scene(objs, lights, (0, 41.3, 1.2), (0.5, 0, -13), fov=75, fog=0.015,
                 fogcol=(0.01, 0.012, 0.02), amb=(0.02, 0.02, 0.03))


def s_light():
    objs = room(5, 2.6, 6) + table_with_lamp()
    objs += figure(-1.9, 0.5, h=2.5)
    objs += eyes(-1.9, 2.18, 0.37, col=(0.9, 0.9, 0.8), gap=0.1, r=0.012)
    return Scene(objs, [LAMP, ("p", (-1.0, 1.2, 2.0), (0.6, 0.5, 0.35), 0.8)], (0.5, 1.5, 4.6), (-0.3, 1.1, 0.6),
                 fov=75, amb=(0.04, 0.04, 0.045))


def s_note():
    objs = room(5, 2.6, 6) + table_with_lamp()
    lens = [0.28, 0.22, 0.3, 0.18, 0.26, 0.12]
    for k, ln in enumerate(lens):
        z = 1.1 + k * 0.04
        objs.append(box(0.7, 0.825, z, 0.7 + ln, 0.8262, z + 0.012, (0.04, 0.02, 0.02)))
    objs.append(sph(0.98, 0.79, 1.32, 0.045, (0.25, 0.01, 0.01)))
    return Scene(objs, [LAMP], (0.85, 1.42, 1.78), (0.86, 0.82, 1.22), fov=60, exposure=1.8)


def s_shadow_fight():
    objs = room(5, 2.6, 5, wall=(0.12, 0.1, 0.1))
    objs += [box(-0.6, 0, 1.6, 0.6, 2.0, 2.0, BLACK), sph(0, 2.15, 1.8, 0.38, BLACK)]
    for k in range(16):
        a = k / 16 * math.tau
        rr = 0.95 + 0.35 * hash1(k)
        objs.append(sph(math.cos(a) * rr * 1.6, 1.4 + math.sin(a) * rr * 0.75, 3.0 - hash1(k + 9) * 0.6,
                        0.18 + 0.12 * hash1(k + 3), BLACK))
    objs += eyes(0, 2.2, 1.43, col=(4, 4, 4), gap=0.18, r=0.03)
    return Scene(objs, [("p", (0, 0.3, 0.9), (1, 0.05, 0.02), 6)], (0, 1.4, 3.9), (0, 1.65, 1.8),
                 fov=78, tint=(1.15, 0.8, 0.8))


def s_hallway():
    objs = room(2.4, 2.6, 14, back=False)
    objs[0] = box(-2.2, -1, 2.2, 2.2, 0, 15, WOOD, tex="wood")
    objs += [box(-1.2, -3, -1, 1.2, 2.6, 0, WALL, tex="wall"),
             box(-2.2, -3, -1, -1.2, 0, 2.2, WALL, tex="wall"),
             box(1.2, -3, -1, 2.2, 0, 2.2, WALL, tex="wall")]
    for k in range(7):
        top = -0.2 * (k + 1)
        objs.append(box(-1.2, -3, 2.2 - 0.32 * (k + 1), 1.2, top, 2.2 - 0.32 * k, WOOD, tex="wood"))
    for z in (3.4, 7.0, 10.5):
        for side in (-1, 1):
            x = 1.2 * side
            objs.append(box(x - 0.05 * side, 0, z, x, 2.05, z + 0.9, DARKWOOD, tex="wood"))
            objs.append(box(x - 0.07 * side, 2.05, z - 0.08, x, 2.13, z + 0.98, BLACK))
            objs.append(sph(x - 0.08 * side, 1.0, z + 0.75, 0.035, BRASS, "m"))
    objs += [box(-0.25, 1.2, 5.0, -0.21, 2.6, 5.04, WOOD), box(0.21, 1.2, 5.0, 0.25, 2.6, 5.04, WOOD),
             box(-0.4, 2.58, 4.6, 0.4, 2.6, 5.4, (0, 0, 0))]
    for k in range(6):
        y = 1.3 + k * 0.22
        objs.append(box(-0.25, y, 5.0, 0.25, y + 0.03, 5.04, WOOD))
    objs += [sph(0, 2.45, 8, 0.06, (4, 3, 1.5), "e"), sph(0, 2.45, 2.4, 0.05, (1.5, 2, 2.4), "e")]
    lights = [("p", (0, 2.3, 8), WARM, 3.0), ("p", (0, 2.3, 2.4), (0.6, 0.75, 1.0), 1.6)]
    return Scene(objs, lights, (0.2, 1.6, 13.5), (0, 1.25, 0), fov=70, fog=0.09)


def kitchen_base(open_fridge=False):
    objs = room(5, 2.6, 6, wall=(0.32, 0.33, 0.27), floor=(0.28, 0.28, 0.26), wtex="tile", ftex="tile")
    objs += [
        box(-2.5, 0, 0, 0.9, 0.9, 0.65, WOOD, tex="wood"),
        box(-2.5, 0.9, 0, 0.95, 0.95, 0.7, (0.3, 0.3, 0.28), tex="concrete"),
        box(-2.5, 1.6, 0, 0.9, 2.3, 0.4, WOOD, tex="wood"),
        box(-1.4, 0.95, 0.15, -0.8, 0.952, 0.55, (0.01, 0.01, 0.01)),
        box(-1.95, 0.95, 0.2, -1.6, 1.08, 0.48, (0.55, 0.55, 0.5)),
        sph(-0.3, 1.0, 0.35, 0.06, (0.5, 0.5, 0.45)),
        sph(0.1, 1.0, 0.4, 0.05, (0.3, 0.05, 0.03)),
        box(0.4, 0.95, 0.2, 0.48, 1.25, 0.28, (0.05, 0.12, 0.05), "m"),
        box(-0.8, 0.72, 2.6, 0.6, 0.78, 3.6, WOOD, tex="wood"),
        box(-0.75, 0, 2.65, -0.7, 0.72, 2.7, DARKWOOD), box(0.5, 0, 3.5, 0.55, 0.72, 3.55, DARKWOOD),
    ]
    white = (0.32, 0.33, 0.3)
    if not open_fridge:
        objs += [box(1.2, 0, 0.05, 2.2, 2.0, 0.85, white, tex="metal"),
                 box(1.25, 0.9, 0.85, 1.29, 1.5, 0.9, METAL, "m"),
                 box(1.2, 1.35, 0.85, 2.2, 1.37, 0.86, BLACK)]
    else:
        objs += [box(1.2, 0, 0.05, 2.2, 2.0, 0.15, white), box(1.2, 0, 0.05, 1.27, 2.0, 0.85, white),
                 box(2.13, 0, 0.05, 2.2, 2.0, 0.85, white), box(1.2, 1.93, 0.05, 2.2, 2.0, 0.85, white),
                 box(1.2, 0, 0.05, 2.2, 0.12, 0.85, white), box(2.2, 0, 0.85, 2.27, 2.0, 1.85, white),
                 box(1.27, 0.6, 0.15, 2.13, 0.62, 0.85, (0.6, 0.65, 0.65)),
                 box(1.27, 1.4, 0.15, 2.13, 1.42, 0.85, (0.6, 0.65, 0.65)),
                 box(1.4, 1.88, 0.3, 2.0, 1.92, 0.5, (6, 6.5, 7), "e"),
                 sph(1.95, 0.7, 0.4, 0.08, (0.3, 0.02, 0.02)), sph(1.4, 1.5, 0.35, 0.07, (0.15, 0.2, 0.05)),
                 box(1.55, 1.0, 0.3, 1.8, 1.16, 1.9, (0.3, 0.32, 0.33)),
                 box(1.5, 0.96, 1.9, 1.85, 1.18, 2.1, (0.3, 0.32, 0.33))]
        for k in range(4):
            fx = 1.52 + k * 0.085
            objs.append(box(fx, 0.97, 2.1, fx + 0.05, 1.04, 2.4 - k * 0.03, (0.3, 0.32, 0.33)))
    return objs


def s_kitchen():
    objs = kitchen_base() + [box(-0.6, 2.55, 1.5, 0.6, 2.58, 1.65, (2, 2.4, 1.8), "e")]
    return Scene(objs, [("p", (0, 2.4, 1.6), (0.75, 0.95, 0.7), 3.2)], (-0.2, 1.6, 5.6), (0.3, 1.0, 0.3),
                 fov=75, tint=(0.95, 1.05, 0.9))


def s_fridge():
    objs = kitchen_base(open_fridge=True)
    return Scene(objs, [("p", (1.7, 1.75, 0.65), (0.7, 0.85, 1.0), 2.4)], (1.15, 1.5, 3.6),
                 (1.7, 1.15, 0.6), fov=65, tint=(0.9, 1.0, 1.1))


def s_knife():
    objs = room(5, 2.6, 3)
    objs += [
        box(-1, 0.75, 0, 1, 0.8, 1.2, WOOD, tex="wood"),
        box(-0.25, 0.8, 0.5, 0.15, 0.806, 0.56, (0.75, 0.77, 0.8), "m"),
        box(0.15, 0.8, 0.51, 0.23, 0.806, 0.545, (0.75, 0.77, 0.8), "m"),
        box(-0.48, 0.8, 0.495, -0.25, 0.825, 0.565, (0.06, 0.03, 0.02), tex="wood"),
        sph(-0.42, 0.825, 0.53, 0.008, BRASS, "m"), sph(-0.31, 0.825, 0.53, 0.008, BRASS, "m"),
        sph(0.3, 0.79, 0.62, 0.02, (0.25, 0.01, 0.01), "w"),
        sph(0.36, 0.79, 0.6, 0.012, (0.25, 0.01, 0.01), "w"),
        sph(0.27, 0.79, 0.7, 0.01, (0.25, 0.01, 0.01), "w"),
    ]
    return Scene(objs, [("p", (0.6, 1.4, 0.4), WARM, 2.5)], (0.0, 1.22, 1.45), (0.0, 0.8, 0.52), fov=55,
                 exposure=1.8)


def mirror_room_base(glass="mirror"):
    objs = room(5, 2.8, 7, wall=(0.12, 0.1, 0.1))
    objs.append(box(-1.3, 0.15, 0, 1.3, 2.6, 0.1, (0.2, 0.14, 0.06), tex="wood"))
    if glass == "mirror":
        objs.append(box(-1.15, 0.3, 0.1, 1.15, 2.45, 0.12, (0.75, 0.8, 0.8), "r"))
    elif glass == "water":
        objs.append(box(-1.15, 0.3, 0.1, 1.15, 2.45, 0.12, (0.03, 0.16, 0.17), "e", tex="ripple"))
    return objs


def candle(x, z):
    return [box(x - 0.03, 0, z - 0.03, x + 0.03, 0.12, z + 0.03, (0.7, 0.65, 0.55)),
            sph(x, 0.15, z, 0.025, (6, 3.5, 1.2), "e")]


def s_mirror_room():
    objs = mirror_room_base() + candle(-1.6, 1.2) + candle(1.7, 1.0)
    objs += [box(0.1, 0, 3.05, 0.6, 1.45, 3.35, (0.05, 0.05, 0.07), tex="cloth"),
             sph(0.35, 1.62, 3.2, 0.13, SKIN),
             box(0.28, 1.55, 3.06, 0.42, 1.563, 3.08, (2.5, 2.5, 2.3), "e", refl_only=True),
             box(0.28, 1.563, 3.06, 0.3, 1.58, 3.08, (2.5, 2.5, 2.3), "e", refl_only=True),
             box(0.40, 1.563, 3.06, 0.42, 1.58, 3.08, (2.5, 2.5, 2.3), "e", refl_only=True),
             sph(0.3, 1.66, 3.075, 0.014, (4, 4, 3.5), "e", refl_only=True),
             sph(0.4, 1.66, 3.075, 0.014, (4, 4, 3.5), "e", refl_only=True)]
    lights = [("p", (-1.6, 0.3, 1.2), (1, 0.6, 0.3), 3.5), ("p", (1.7, 0.3, 1.0), (1, 0.6, 0.3), 3.5),
              ("p", (0.9, 1.9, 2.4), (1, 0.6, 0.3), 1.2)]
    return Scene(objs, lights, (1.0, 1.75, 5.2), (-0.1, 1.45, 0), fov=68)


def s_mirror_trap():
    objs = mirror_room_base(glass="water") + candle(-1.6, 1.2)
    objs += [box(-0.25, 0, 0.45, 0.25, 1.45, 0.75, (0.05, 0.05, 0.07), tex="cloth"),
             sph(0, 1.62, 0.6, 0.13, SKIN),
             box(-0.07, 1.55, 0.72, 0.07, 1.563, 0.74, (2.5, 2.5, 2.3), "e")]
    objs += eyes(0, 1.66, 0.725, col=(4, 4, 3.5), gap=0.1, r=0.014)
    lights = [("p", (0.9, 1.6, 0.4), (0.3, 0.9, 0.9), 2.5), ("p", (-0.9, 1.6, 0.4), (0.3, 0.9, 0.9), 2.5)]
    return Scene(objs, lights, (0.6, 1.65, 6.0), (0, 1.35, 0), fov=68, tint=(0.85, 1.05, 1.05))


def s_secret_passage():
    objs = room(5, 2.8, 6, wall=(0.12, 0.1, 0.1), back=False)
    objs += [box(-2.5, 0, -1, -0.7, 2.8, 0, (0.12, 0.1, 0.1), tex="wall"),
             box(0.7, 0, -1, 2.5, 2.8, 0, (0.12, 0.1, 0.1), tex="wall"),
             box(-0.7, 0, -1, 0.7, 0.3, 0, (0.12, 0.1, 0.1), tex="wall"),
             box(-0.7, 1.9, -1, 0.7, 2.8, 0, (0.12, 0.1, 0.1), tex="wall"),
             box(-0.85, 0.15, 0, -0.7, 2.05, 0.1, (0.2, 0.14, 0.06), tex="wood"),
             box(0.7, 0.15, 0, 0.85, 2.05, 0.1, (0.2, 0.14, 0.06), tex="wood"),
             box(-0.85, 1.9, 0, 0.85, 2.05, 0.1, (0.2, 0.14, 0.06), tex="wood"),
             box(-0.85, 0.15, 0, 0.85, 0.3, 0.1, (0.2, 0.14, 0.06), tex="wood"),
             box(-0.7, 1.6, 0.06, -0.5, 1.9, 0.08, (0.7, 0.75, 0.75), "r"),
             box(0.45, 0.3, 0.06, 0.7, 0.5, 0.08, (0.7, 0.75, 0.75), "r"),
             box(-1.7, -6, -14, -0.7, 1.9, -1, BRICK, tex="brick"),
             box(0.7, -6, -14, 1.7, 1.9, -1, BRICK, tex="brick"),
             box(-0.7, 1.9, -14, 0.7, 2.9, -1, BRICK, tex="brick"),
             sph(0, -2.2, -10, 0.06, (2, 2.5, 3), "e")]
    for k in range(14):
        objs.append(box(-0.7, -7, -1 - 0.6 * (k + 1), 0.7, 0.3 - 0.28 * (k + 1), -1 - 0.6 * k, CONCRETE,
                        tex="concrete"))
    for sx, sz, s in ((-0.6, 0.6, 0.12), (0.3, 0.9, 0.08), (0.9, 0.4, 0.1), (-0.2, 1.4, 0.06)):
        objs.append(box(sx, 0, sz, sx + s, 0.008, sz + s * 0.7, (0.7, 0.75, 0.75), "r"))
    lights = [("p", (-1.5, 0.4, 2.0), (1, 0.6, 0.3), 2.0), ("p", (0, -2.0, -9.5), (0.4, 0.5, 0.7), 2.5)]
    objs += candle(-1.5, 2.0)
    return Scene(objs, lights, (0.3, 1.4, 5.0), (0, 0.8, -2), fov=70)


def s_tunnel():
    objs = [box(-1.7, 0, -1, -0.7, 1.9, 22, BRICK, tex="brick"),
            box(0.7, 0, -1, 1.7, 1.9, 22, BRICK, tex="brick"),
            box(-1.7, -1, -1, 1.7, 0, 22, (0.1, 0.1, 0.09), "w", tex="concrete"),
            box(-1.7, 1.9, -1, 1.7, 2.9, 22, BRICK, tex="brick"),
            box(-0.7, 1.65, -1, -0.5, 1.9, 22, BRICK, tex="brick"),
            box(0.5, 1.65, -1, 0.7, 1.9, 22, BRICK, tex="brick"),
            box(0.55, 1.3, -1, 0.65, 1.38, 22, RUST, tex="metal"),
            box(-1.7, 0, -2, 1.7, 2.9, -1, BRICK, tex="brick"),
            box(-0.3, 0, -0.99, 0.3, 1.4, -0.95, (2.0, 2.1, 1.8), "e")]
    for pz, pw in ((16, 0.5), (11, 0.4), (6, 0.6)):
        objs.append(box(-pw / 2, 0, pz, pw / 2, 0.005, pz + 0.8, (0.05, 0.06, 0.06), "r"))
    lights = [("p", (0, 0.8, 0.0), (0.8, 0.85, 0.8), 6), ("p", (0.2, 1.0, 20.0), (0.9, 0.85, 0.7), 1.2)]
    return Scene(objs, lights, (0, 1.1, 20.5), (0, 0.9, 0), fov=65, fog=0.06, fogcol=(0.004, 0.006, 0.005),
                 tint=(0.95, 1.05, 0.95))


def stairwell(door=True):
    objs = [box(-2, -4, -1, -0.8, 3, 12, WALL, tex="wall"),
            box(0.8, -4, -1, 2, 3, 12, WALL, tex="wall"),
            box(-0.8, -1, 8, 0.8, 0, 12, WOOD, tex="wood"),
            box(-0.8, -4, -1, 0.8, -2.4, 2, CONCRETE, tex="concrete"),
            box(-2, 3, -1, 2, 4, 12, WALL, tex="concrete"),
            box(-0.8, 1.2, -1, 0.8, 3, 0, BRICK, tex="brick"),
            box(-0.8, -4, -1, -0.45, 1.2, 0, BRICK, tex="brick"),
            box(0.45, -4, -1, 0.8, 1.2, 0, BRICK, tex="brick"),
            box(-0.45, -0.4, -1, 0.45, 1.2, 0, BRICK, tex="brick")]
    for k in range(10):
        objs.append(box(-0.8, -4, 8 - 0.6 * (k + 1), 0.8, -0.24 * (k + 1), 8 - 0.6 * k, WOOD, tex="wood"))
    if door:
        objs += [box(-0.45, -2.4, -0.2, 0.45, -0.4, 0.06, (0.15, 0.09, 0.05), tex="wood"),
                 box(-0.45, -1.0, 0.06, 0.45, -0.92, 0.08, METAL, "m"),
                 box(-0.45, -2.0, 0.06, 0.45, -1.92, 0.08, METAL, "m"),
                 box(0.22, -1.55, 0.06, 0.34, -1.3, 0.08, BRASS, "m"),
                 box(0.27, -1.47, 0.08, 0.29, -1.38, 0.085, (0, 0, 0))]
    return objs


def s_stairs():
    objs = stairwell() + [sph(0, -0.15, 1.0, 0.05, (4, 3, 1.4), "e")]
    return Scene(objs, [("p", (0, -0.3, 1.0), WARM, 2.6)], (0, 1.55, 10.5), (0, -1.6, 1), fov=70)


def s_noise_death():
    objs = stairwell(door=False)
    objs += [sph(0, -1.1, 4.2, 0.85, BLACK), sph(0, -0.3, 3.8, 0.5, BLACK),
             box(-1.0, -1.6, 3.6, -0.6, -0.5, 4.4, BLACK), box(0.6, -1.6, 3.6, 1.0, -0.5, 4.4, BLACK),
             box(-0.8, -1.2, 3.0, -0.7, -0.9, 3.9, BLACK), box(0.7, -1.2, 3.0, 0.8, -0.9, 3.9, BLACK)]
    for k, (ex, ey) in enumerate(((-0.15, -0.2), (0.15, -0.2), (-0.3, -0.38), (0.3, -0.38), (0, -0.05),
                                  (-0.05, -0.5), (0.2, -0.55))):
        objs.append(sph(ex, ey, 3.33 + abs(ex) * 0.2, 0.035, RED_EYE, "e"))
    for k in range(6):
        sx = -0.6 + hash1(k) * 1.2
        sz = 1.2 + hash1(k + 4) * 3
        objs.append(box(sx, -2.4 if sz < 2 else -0.24 * int((8 - sz) / 0.6 + 1), sz, sx + 0.25,
                        -2.36 if sz < 2 else -0.24 * int((8 - sz) / 0.6 + 1) + 0.04, sz + 0.05,
                        (0.15, 0.09, 0.05)))
    lights = [("p", (0, -1.8, 1.0), (1, 0.1, 0.05), 6), ("p", (0, 2.5, 9), (0.3, 0.1, 0.1), 1.5)]
    return Scene(objs, lights, (0, 1.55, 10.5), (0, -1.2, 2.5), fov=72, tint=(1.15, 0.85, 0.85))


def s_basement_door():
    objs = room(4, 2.6, 5, back=False)
    objs += [box(-2, 0, -1, -0.5, 2.6, 0, WALL, tex="wall"), box(0.5, 0, -1, 2, 2.6, 0, WALL, tex="wall"),
             box(-0.5, 2.0, -1, 0.5, 2.6, 0, WALL, tex="wall"),
             box(-0.58, 0, 0, -0.5, 2.08, 0.06, DARKWOOD), box(0.5, 0, 0, 0.58, 2.08, 0.06, DARKWOOD),
             box(-0.58, 2.0, 0, 0.58, 2.08, 0.06, DARKWOOD),
             box(0.42, 0, -0.95, 0.5, 1.98, -0.02, (0.15, 0.09, 0.05), tex="wood"),
             box(0.38, 1.0, -0.88, 0.42, 1.03, -0.8, BRASS, "m"),
             box(-1.5, -4, -6, -0.5, 2.6, -1, BRICK, tex="brick"),
             box(0.5, -4, -6, 1.5, 2.6, -1, BRICK, tex="brick"),
             box(-0.5, 2.0, -6, 0.5, 2.6, -1, BRICK, tex="brick"),
             box(-1.5, -4, -7, 1.5, 2.6, -6, BRICK, tex="brick")]
    objs[0] = box(-3, -1, -1, 3, 0, 6, WOOD, tex="wood")
    for k in range(10):
        objs.append(box(-0.5, -5, -1 - 0.3 * (k + 1), 0.5, -0.22 * (k + 1), -1 - 0.3 * k, CONCRETE,
                        tex="concrete"))
    return Scene(objs, [("p", (0.6, 2.3, 3.6), WARM, 4.5)], (-0.3, 1.55, 4.6), (0, 0.9, -1), fov=70)


def s_basement():
    return Scene(basement_base(), [BASEMENT_BULB, ("p", (2.6, 0.08, 0.4), WARM, 1.5)],
                 (0.5, 1.7, 8.6), (-0.2, 0.8, 1.5), fov=80, fog=0.08)


def s_well():
    stone = (0.25, 0.23, 0.2)
    objs = [box(-1.6, -25, -1.6, -0.6, 0.8, 1.6, stone, tex="brick"),
            box(0.6, -25, -1.6, 1.6, 0.8, 1.6, stone, tex="brick"),
            box(-0.6, -25, -1.6, 0.6, 0.8, -0.6, stone, tex="brick"),
            box(-0.6, -25, 0.6, 0.6, 0.8, 1.6, stone, tex="brick"),
            box(-0.6, -26, -0.6, 0.6, -22, 0.6, (0.03, 0.04, 0.04), "r"),
            sph(0, -18.3, 0, 0.25, (0.28, 0.28, 0.25)),
            sph(-0.1, -18.07, 0.0, 0.04, (3, 4, 3), "e"), sph(0.1, -18.07, 0.0, 0.04, (3, 4, 3), "e"),
            box(-0.6, -9, -0.1, -0.52, -4.5, 0.05, PALE), box(0.52, -8, 0.0, 0.6, -4, 0.15, PALE)]
    for k in range(4):
        objs.append(box(-0.6, -4.5 + 0, -0.1 + k * 0.04, -0.55, -4.2, -0.08 + k * 0.04, PALE))
        objs.append(box(0.55, -4.0, 0.0 + k * 0.04, 0.6, -3.7, 0.02 + k * 0.04, PALE))
    lights = [("p", (0.2, 3, 0.5), MOON, 8), ("p", (0, -17.2, 0), (0.4, 0.6, 0.5), 1.0)]
    return Scene(objs, lights, (0, 1.4, 0.45), (0, -10, -0.2), fov=75, fog=0.07)


def s_furnace():
    objs = basement_base()
    objs += [box(-3.1, 0.4, 1.4, -2.9, 0.45, 1.6, RUST, "m"),
             box(-3.02, 0.45, 1.48, -2.98, 0.75, 1.52, RUST, "m"),
             sph(-3.0, 0.78, 1.5, 0.035, (0.35, 0.06, 0.03)),
             sph(-3.2, 0.4, 1.8, 0.07, (0.2, 0.2, 0.2)), sph(-2.85, 0.4, 1.9, 0.05, (0.2, 0.2, 0.2))]
    lights = [("p", (-2.4, 1.1, 3.5), (1, 0.9, 0.7), 1.1), BASEMENT_BULB]
    return Scene(objs, lights, (-2.45, 1.0, 3.6), (-3.0, 0.62, 1.6), fov=60)


def s_lever():
    lights = [("p", (2.6, 0.7, 0.6), (1, 0.9, 0.75), 9), BASEMENT_BULB]
    return Scene(basement_base(door="open"), lights, (0.5, 1.7, 8.6), (0.5, 0.8, 1.5), fov=80, fog=0.08)


def s_exit_door():
    objs = basement_base()
    for rx in (2.15, 2.6, 3.05):
        for ry in (0.3, 0.75, 1.2, 1.65, 2.05):
            objs.append(sph(rx, ry, 0.15, 0.025, METAL, "m"))
    objs += [box(1.9, 1.0, 0.15, 3.3, 1.1, 0.2, RUST, "m"),
             box(2.95, 0.88, 0.2, 3.15, 1.06, 0.27, BRASS, "m"),
             box(2.97, 1.06, 0.22, 3.0, 1.2, 0.25, METAL, "m"), box(3.1, 1.06, 0.22, 3.13, 1.2, 0.25, METAL, "m")]
    lights = [("p", (2.6, 0.06, 0.45), WARM, 1.8), ("p", (2.2, 1.5, 2.6), (0.9, 0.85, 0.7), 1.6)]
    return Scene(objs, lights, (2.4, 1.35, 2.7), (2.6, 1.05, 0), fov=70)


def s_escape():
    objs = [box(-200, -1, -300, 200, 0, 50, (0.16, 0.19, 0.08), tex="grass"),
            box(-1.2, 0, -300, 1.2, 0.01, 50, (0.3, 0.24, 0.16), tex="concrete"),
            sph(0, 6, -220, 16, (7, 4.5, 2.2), "e")]
    for z in range(-70, 10, 6):
        objs.append(box(-3.05, 0, z, -2.95, 1.1, z + 0.1, DARKWOOD))
        objs.append(box(2.95, 0, z, 3.05, 1.1, z + 0.1, DARKWOOD))
    objs += [box(-3.03, 0.8, -70, -2.97, 0.86, 10, DARKWOOD), box(2.97, 0.8, -70, 3.03, 0.86, 10, DARKWOOD)]
    for k in range(9):
        tx = (-1 if k % 2 else 1) * (8 + hash1(k) * 30)
        tz = -40 - hash1(k + 5) * 60
        objs.append(box(tx - 0.3, 0, tz - 0.3, tx + 0.3, 3, tz + 0.3, (0.05, 0.04, 0.03)))
        objs.append(sph(tx, 4.5, tz, 2.2 + hash1(k + 2), (0.05, 0.08, 0.04)))
    lights = [("d", (0, 0.08, -1), (1.3, 0.9, 0.55), 1.3)]
    return Scene(objs, lights, (0, 1.6, 10), (0, 2.2, -50), fov=75, amb=(0.12, 0.12, 0.16), fog=0.012,
                 fogcol=(0.55, 0.38, 0.25), sky=((0.2, 0.3, 0.5), (1.1, 0.65, 0.35), False), desat=0.15)


def s_attic():
    objs = room(5, 4, 6, wall=(0.2, 0.13, 0.08), wtex="wood")
    for k in range(6):
        y = 1.1 + 0.27 * k
        objs.append(box(-2.5 + 0.35 * k, y, -1, -2.15 + 0.35 * k, 4, 7, DARKWOOD, tex="wood"))
        objs.append(box(2.15 - 0.35 * k, y, -1, 2.5 - 0.35 * k, 4, 7, DARKWOOD, tex="wood"))
    objs.append(box(-0.4, 2.7, -1, 0.4, 4, 7, DARKWOOD, tex="wood"))
    objs += [box(-0.35, 1.6, -0.05, 0.35, 2.1, 0.0, (0.15, 0.2, 0.4), "e"),
             box(-0.02, 1.6, 0, 0.02, 2.1, 0.04, DARKWOOD), box(-0.35, 1.83, 0, 0.35, 1.87, 0.04, DARKWOOD),
             box(-1.9, 0, 0.6, -1.2, 0.6, 1.3, (0.3, 0.22, 0.12), tex="concrete"),
             box(-1.8, 0.6, 0.7, -1.3, 1.0, 1.2, (0.28, 0.2, 0.11), tex="concrete"),
             box(1.3, 0, 1.0, 2.0, 0.5, 1.6, (0.3, 0.22, 0.12), tex="concrete"),
             box(0.6, 0, 1.6, 1.2, 0.5, 2.2, (0.3, 0.22, 0.12), tex="concrete"),
             box(0.65, 0.5, 1.75, 1.15, 0.8, 2.0, (0.25, 0.12, 0.05), tex="wood"),
             box(0.98, 0.68, 2.0, 1.1, 0.74, 2.005, (2.5, 1.5, 0.5), "e"),
             box(-0.9, 0, 3.0, -0.3, 1.2, 3.5, (0.45, 0.44, 0.4), tex="cloth"),
             sph(-0.6, 1.4, 3.25, 0.28, (0.45, 0.44, 0.4), tex="cloth")]
    lights = [("p", (0, 1.85, 0.5), MOON, 2.2), ("p", (1.05, 0.75, 2.3), (1, 0.6, 0.25), 0.4)]
    return Scene(objs, lights, (0.3, 1.5, 5.5), (0, 1.1, 0), fov=75, fog=0.12)


def s_radio():
    objs = room(5, 2.6, 3)
    objs += [box(-0.35, 0.5, 0, 0.35, 0.95, 0.3, (0.25, 0.12, 0.05), tex="wood"),
             box(-0.3, 0.55, 0.3, 0.05, 0.9, 0.305, (0.05, 0.04, 0.03), tex="cloth"),
             box(0.1, 0.78, 0.3, 0.3, 0.86, 0.305, (3, 1.9, 0.6), "e"),
             box(0.185, 0.78, 0.305, 0.195, 0.86, 0.307, (0.3, 0.02, 0.0)),
             sph(0.14, 0.65, 0.31, 0.04, (0.1, 0.08, 0.05), "m"),
             sph(0.26, 0.65, 0.31, 0.04, (0.1, 0.08, 0.05), "m"),
             box(0.3, 0.95, 0.1, 0.31, 1.5, 0.11, METAL, "m"),
             box(-0.6, 0, -0.4, 0.6, 0.5, 0.5, (0.3, 0.22, 0.12), tex="concrete")]
    lights = [("p", (0.2, 0.82, 0.5), (1, 0.65, 0.3), 0.9), ("p", (-1.5, 2, 1.0), MOON, 2.0)]
    return Scene(objs, lights, (0.05, 0.98, 1.2), (0.0, 0.75, 0.2), fov=60)


def s_rescue():
    objs = [box(-200, -1, -200, 200, 0, 50, (0.07, 0.08, 0.05), tex="grass"),
            box(-200, 0, 1.5, 200, 0.01, 8, (0.04, 0.04, 0.045), "w", tex="concrete"),
            box(-6, 0, -12, 6, 6, -4, (0.14, 0.12, 0.11), tex="wood"),
            box(-6.5, 6, -12.5, 6.5, 6.6, -3.5, (0.06, 0.05, 0.05), tex="roof"),
            box(-5, 6.6, -11.5, 5, 7.4, -4.5, (0.06, 0.05, 0.05), tex="roof"),
            box(-3, 7.4, -10.5, 3, 8.2, -5.5, (0.06, 0.05, 0.05), tex="roof"),
            box(-1, 8.2, -9.5, 1, 8.8, -6.5, (0.06, 0.05, 0.05), tex="roof"),
            box(-0.6, 0, -4, 0.6, 2.2, -3.95, BLACK),
            box(-0.3, 7.5, -5.52, 0.3, 8.0, -5.5, (1.2, 0.8, 0.3), "e")]
    for wx in (-4, -2.2, 2.2, 4):
        for wy in (1.2, 3.8):
            objs.append(box(wx - 0.5, wy, -3.97, wx + 0.5, wy + 1.1, -3.95, (0.01, 0.01, 0.015), "r"))
    for cx, cz in ((-2.5, 2.2), (3.5, 4.2)):
        objs += [box(cx - 2, 0.3, cz - 0.9, cx + 2, 1.0, cz + 0.9, (0.8, 0.8, 0.8), "m"),
                 box(cx - 1.1, 1.0, cz - 0.8, cx + 1.1, 1.5, cz + 0.8, (0.03, 0.03, 0.04), "r"),
                 sph(cx - 1.3, 0.3, cz + 0.9, 0.3, BLACK), sph(cx + 1.3, 0.3, cz + 0.9, 0.3, BLACK),
                 sph(cx - 0.3, 1.6, cz, 0.13, (7, 0.3, 0.2), "e"), sph(cx + 0.3, 1.6, cz, 0.13, (0.3, 0.7, 7), "e")]
    lights = [("p", (-2.8, 2.0, 3.0), (1, 0.1, 0.05), 14), ("p", (3.8, 2.0, 5.0), (0.2, 0.4, 1), 14),
              ("d", (0.3, 0.7, 0.6), MOON, 0.15)]
    return Scene(objs, lights, (1.5, 1.7, 14), (-0.5, 2.6, -6), fov=75, amb=(0.01, 0.012, 0.02), fog=0.02,
                 sky=((0.0, 0.0, 0.02), (0.03, 0.04, 0.08), True), desat=0.2)


def s_roof_fall():
    objs = [box(-200, -13, -400, 200, -12, -8, (0.05, 0.05, 0.06), tex="concrete"),
            box(-6, -2.25, -7.15, 6, -2.0, -6.95, RUST, "m"),
            sph(-35, 18, -150, 5, (3, 3, 3.3), "e")]
    for k in range(10):
        objs.append(box(-6, -12, -0.7 * (k + 1), 6, -0.22 * k, -0.7 * k, (0.16, 0.08, 0.06), "w", tex="roof"))
    objs.append(box(-6, -12, 0, 6, 0.2, 3, (0.16, 0.08, 0.06), "w", tex="roof"))
    for k in range(18):
        bx = -90 + k * 10 + hash1(k) * 4
        bz = -70 - hash1(k + 1) * 50
        bh = -12 + 6 + hash1(k + 2) * 14
        objs.append(box(bx, -12, bz, bx + 7, bh, bz + 7, (0.02, 0.02, 0.025)))
        for w in range(3):
            if hash1(k * 3 + w + 7) > 0.45:
                wy = -11 + hash1(k * 3 + w + 8) * (bh + 10)
                wx = bx + 0.6 + w * 2.2
                objs.append(box(wx, wy, bz + 7, wx + 1.2, wy + 1.4, bz + 7.05, (3, 2.0, 0.8), "e"))
    for lx in (-12, 0, 12):
        objs.append(sph(lx, -11.4, -22, 0.25, (5, 3, 1.2), "e"))
    lights = [("d", (-0.4, 0.5, -1), MOON, 0.6), ("p", (0, -10.8, -22), WARM, 40)]
    return Scene(objs, lights, (0.3, 1.5, 1.2), (0, -1.6, -12), fov=75, fog=0.012, fogcol=(0.01, 0.012, 0.025),
                 sky=((0.0, 0.0, 0.015), (0.03, 0.035, 0.07), True), amb=(0.01, 0.012, 0.02))


SCENES = {name[2:]: fn for name, fn in globals().items() if name.startswith("s_") and callable(fn)}


def render_room(name):
    path = os.path.join(ROOT, GAME_STATE[name]["image"])
    fn = SCENES.get(name)
    if fn is None:
        return f"skip {name}: no scene defined"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pygame.image.save(render(fn()), path)
    return f"saved {path}"


if __name__ == "__main__":
    rooms = sys.argv[1:] or list(GAME_STATE)
    with Pool() as pool:
        for line in pool.imap_unordered(render_room, rooms):
            print(line, flush=True)
