"""Minimal SVG import/export for cam.Path objects.

SVG uses a Y-down coordinate system; the rest of this toolkit uses Y-up
(math/CAD convention). Export/import both flip Y so round-tripping a design
is consistent.

Export flattens arcs to short line segments (tolerance-controlled) for
simplicity/robustness, except a `Path` that is a single full circle (as
produced by `cam.geometry.circle`), which is exported as a native `<circle>`
element. G-code and DXF export keep exact arc geometry regardless.

Import supports `<rect>`, `<circle>`, `<polygon>`, `<polyline>`, `<line>`,
and `<path>` elements whose `d` attribute only uses M/L/H/V/Z commands
(absolute or relative). Curves (C/S/Q/T) and SVG arcs (A) are not supported
on import — flatten them in your source tool before exporting, or use DXF.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import List

from .geometry import ArcSeg, Path, polygon, polyline

_SVG_NS = "http://www.w3.org/2000/svg"


def export_svg(paths: List[Path], filename: str, margin: float = 5.0,
                stroke: str = "black", stroke_width: float = 0.2, fill: str = "none") -> None:
    all_pts = []
    for p in paths:
        all_pts.extend(p.to_polyline())
    if not all_pts:
        raise ValueError("No geometry to export")
    xs = [pt[0] for pt in all_pts]
    ys = [pt[1] for pt in all_pts]
    min_x, max_x = min(xs) - margin, max(xs) + margin
    min_y, max_y = min(ys) - margin, max(ys) + margin
    width, height = max_x - min_x, max_y - min_y

    def fy(y: float) -> float:
        return -y

    elements = []
    for path in paths:
        if len(path.segments) == 1 and isinstance(path.segments[0], ArcSeg) and path.segments[0].is_full_circle():
            arc = path.segments[0]
            cx, cy = arc.center
            elements.append(
                f'<circle cx="{cx:.4f}" cy="{fy(cy):.4f}" r="{arc.radius:.4f}" '
                f'stroke="{stroke}" stroke-width="{stroke_width}" fill="{fill}" />'
            )
            continue
        pts = path.to_polyline()
        if not pts:
            continue
        d = f"M {pts[0][0]:.4f} {fy(pts[0][1]):.4f} " + " ".join(
            f"L {x:.4f} {fy(y):.4f}" for x, y in pts[1:]
        )
        if path.closed:
            d += " Z"
        elements.append(f'<path d="{d}" stroke="{stroke}" stroke-width="{stroke_width}" fill="{fill}" />')

    svg = (
        f'<svg xmlns="{_SVG_NS}" viewBox="{min_x:.4f} {fy(max_y):.4f} {width:.4f} {height:.4f}" '
        f'width="{width:.4f}mm" height="{height:.4f}mm">\n  ' + "\n  ".join(elements) + "\n</svg>\n"
    )
    with open(filename, "w") as f:
        f.write(svg)


_PATH_TOKEN_RE = re.compile(r"([MLHVZmlhvz])|(-?\d*\.?\d+(?:[eE][-+]?\d+)?)")


def _parse_path_d(d: str) -> List[List[tuple]]:
    """Parse M/L/H/V/Z-only path data into a list of closed/open point lists."""
    tokens = _PATH_TOKEN_RE.findall(d)
    cmds = []
    i = 0
    cmd = None
    nums: List[float] = []

    def flush_numbers():
        return nums

    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    subpaths: List[List[tuple]] = []
    current: List[tuple] = []

    idx = 0
    n = len(tokens)
    while idx < n:
        letter, num = tokens[idx]
        if letter:
            cmd = letter
            idx += 1
            continue
        if cmd is None:
            raise ValueError(f"Unsupported/invalid SVG path data: {d!r}")
        if cmd.upper() == "H":
            x = float(num)
            cur = (x if cmd.isupper() else cur[0] + x, cur[1])
            current.append(cur)
            idx += 1
        elif cmd.upper() == "V":
            y = float(num)
            cur = (cur[0], y if cmd.isupper() else cur[1] + y)
            current.append(cur)
            idx += 1
        elif cmd.upper() in ("M", "L"):
            x = float(num)
            y = float(tokens[idx + 1][1])
            if cmd.isupper():
                cur = (x, y)
            else:
                cur = (cur[0] + x, cur[1] + y)
            if cmd.upper() == "M" and not current:
                start = cur
            current.append(cur)
            idx += 2
            if cmd == "M":
                cmd = "L"
            elif cmd == "m":
                cmd = "l"
        elif cmd.upper() == "Z":
            if current:
                current.append(start)
                subpaths.append(current)
            current = []
            idx += 1
        else:
            raise ValueError(f"Unsupported SVG path command '{cmd}' (only M/L/H/V/Z are supported)")
    if current:
        subpaths.append(current)
    return subpaths


def import_svg(filename: str) -> List[Path]:
    tree = ET.parse(filename)
    root = tree.getroot()
    paths: List[Path] = []

    def fy(y: float) -> float:
        return -y

    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            w, h = float(el.get("width")), float(el.get("height"))
            pts = [(x, fy(y)), (x + w, fy(y)), (x + w, fy(y + h)), (x, fy(y + h))]
            paths.append(polygon(pts))
        elif tag == "circle":
            from .geometry import circle as make_circle
            cx, cy, r = float(el.get("cx")), float(el.get("cy")), float(el.get("r"))
            paths.append(make_circle(cx, fy(cy), r))
        elif tag in ("polygon", "polyline"):
            raw = el.get("points", "").replace(",", " ").split()
            nums = [float(v) for v in raw]
            pts = [(nums[i], fy(nums[i + 1])) for i in range(0, len(nums), 2)]
            paths.append(polygon(pts) if tag == "polygon" else polyline(pts))
        elif tag == "line":
            x1, y1 = float(el.get("x1")), float(el.get("y1"))
            x2, y2 = float(el.get("x2")), float(el.get("y2"))
            paths.append(polyline([(x1, fy(y1)), (x2, fy(y2))]))
        elif tag == "path":
            d = el.get("d", "")
            for subpts in _parse_path_d(d):
                pts = [(x, fy(y)) for x, y in subpts]
                closed = len(pts) > 2 and pts[0] == pts[-1]
                if closed:
                    pts = pts[:-1]
                paths.append(polygon(pts) if closed else polyline(pts))
    return paths
