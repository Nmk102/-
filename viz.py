import math
import os
import webbrowser
from collections import deque
from html import escape

from data import GAME_STATE, START

COLORS = {"active": "#ffffff", "victory": "#6fcf6f", "game_over": "#ff6b6b"}
R = 30
X_GAP, Y_GAP = 190, 90


def compute_layers():
    """BFS layers from START; unreachable nodes go into an extra last layer."""
    depth = {START: 0}
    queue = deque([START])
    while queue:
        cur = queue.popleft()
        for ch in GAME_STATE[cur]["choices"]:
            if ch["next"] not in depth:
                depth[ch["next"]] = depth[cur] + 1
                queue.append(ch["next"])
    extra = max(depth.values()) + 1
    for name in GAME_STATE:
        depth.setdefault(name, extra)
    layers = {}
    for name, d in depth.items():
        layers.setdefault(d, []).append(name)
    return layers


def build_svg():
    layers = compute_layers()
    rows = max(len(v) for v in layers.values())
    width = 120 + max(layers) * X_GAP
    height = 100 + rows * Y_GAP
    pos = {}
    for d, names in layers.items():
        offset = (rows - len(names)) * Y_GAP / 2
        for i, name in enumerate(names):
            pos[name] = (60 + d * X_GAP, 60 + offset + i * Y_GAP)

    edges = {(n, c["next"]) for n, s in GAME_STATE.items() for c in s["choices"]}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
           '<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" '
           'orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#999"/></marker></defs>']

    for a, b in sorted(edges):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        if a == b:
            out.append(f'<path d="M{x1-12},{y1-R} C{x1-30},{y1-R-40} {x1+30},{y1-R-40} '
                       f'{x1+12},{y1-R}" fill="none" stroke="#999" stroke-width="1.5" '
                       f'marker-end="url(#a)"/>')
            continue
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        bend = 22 if (b, a) in edges else 0
        sx, sy = x1 + ux * R, y1 + uy * R
        ex, ey = x2 - ux * (R + 2), y2 - uy * (R + 2)
        cx, cy = (sx + ex) / 2 - uy * bend, (sy + ey) / 2 + ux * bend
        out.append(f'<path d="M{sx:.1f},{sy:.1f} Q{cx:.1f},{cy:.1f} {ex:.1f},{ey:.1f}" '
                   f'fill="none" stroke="#999" stroke-width="1.5" marker-end="url(#a)"/>')

    for name, state in GAME_STATE.items():
        x, y = pos[name]
        start = name == START
        out.append(f'<circle cx="{x}" cy="{y}" r="{R}" fill="{COLORS.get(state["status"], "#ccc")}" '
                   f'stroke="{"#ffd24d" if start else "#222"}" stroke-width="{4 if start else 1.5}"/>')
        words = name.split("_")
        for i, w in enumerate(words):
            ty = y + 4 + (i - (len(words) - 1) / 2) * 11
            out.append(f'<text x="{x}" y="{ty}" font-size="10" text-anchor="middle" '
                       f'font-family="Arial" fill="#000">{escape(w)}</text>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    html = ('<!doctype html><meta charset="utf-8"><title>Game state graph</title>'
            '<body style="margin:0;background:#2b2b2b">' + build_svg() + "</body>")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "graph.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    webbrowser.open("file://" + path)
    print("Graph saved to", path)


if __name__ == "__main__":
    main()
