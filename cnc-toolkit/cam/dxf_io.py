"""DXF import/export for cam.Path objects, via ezdxf.

Lines and arcs are preserved exactly (no flattening). A multi-segment Path
(e.g. a rectangle or a polygon-with-fillets) is written as a single
LWPOLYLINE entity, with arcs encoded as bulge values, so it round-trips
back into one `Path` on import instead of scattering into separate
LINE/ARC entities. LWPOLYLINE/POLYLINE entities are decomposed back into
LINE/ARC segments via ezdxf's `virtual_entities()`, which correctly expands
bulge (arc) segments.
"""
from __future__ import annotations

import math
from typing import List, Optional

from .geometry import ArcSeg, LineSeg, Path, circle


def _arc_bulge(seg: ArcSeg) -> float:
    sweep = seg.end_angle - seg.start_angle
    if seg.direction == "cw" and sweep > 0:
        sweep -= 360
    elif seg.direction == "ccw" and sweep < 0:
        sweep += 360
    return math.tan(math.radians(sweep) / 4)


def _path_to_lwpolyline_points(path: Path) -> Optional[List[tuple]]:
    """Convert a Path into (x, y, bulge) vertices for add_lwpolyline(format='xyb').

    Returns None if the path can't be represented this way (e.g. it
    contains a full-circle arc, which isn't expressible as a bulge).
    """
    pts = []
    for seg in path.segments:
        if isinstance(seg, LineSeg):
            pts.append((seg.start[0], seg.start[1], 0.0))
        else:
            if seg.is_full_circle():
                return None
            pts.append((seg.start[0], seg.start[1], _arc_bulge(seg)))
    return pts


def export_dxf(paths: List[Path], filename: str) -> None:
    import ezdxf

    doc = ezdxf.new(dxfversion="R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    for path in paths:
        if len(path.segments) == 1 and isinstance(path.segments[0], ArcSeg) and path.segments[0].is_full_circle():
            arc = path.segments[0]
            msp.add_circle(arc.center, arc.radius)
            continue

        lw_points = _path_to_lwpolyline_points(path) if len(path.segments) > 1 else None
        if lw_points is not None:
            msp.add_lwpolyline(lw_points, format="xyb", close=path.closed)
            continue

        for seg in path.segments:
            if isinstance(seg, LineSeg):
                msp.add_line(seg.start, seg.end)
            elif seg.is_full_circle():
                msp.add_circle(seg.center, seg.radius)
            elif seg.direction == "cw":
                # DXF ARC entities always sweep counter-clockwise; a cw arc
                # from start->end is the same points as a ccw arc end->start.
                msp.add_arc(center=seg.center, radius=seg.radius,
                            start_angle=seg.end_angle % 360, end_angle=seg.start_angle % 360)
            else:
                msp.add_arc(center=seg.center, radius=seg.radius,
                            start_angle=seg.start_angle % 360, end_angle=seg.end_angle % 360)
    doc.saveas(filename)


def import_dxf(filename: str) -> List[Path]:
    import ezdxf

    doc = ezdxf.readfile(filename)
    msp = doc.modelspace()
    paths: List[Path] = []

    for e in msp:
        dxftype = e.dxftype()
        if dxftype == "LINE":
            paths.append(Path(segments=[
                LineSeg((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
            ]))
        elif dxftype == "CIRCLE":
            c = e.dxf.center
            paths.append(circle(c.x, c.y, e.dxf.radius))
        elif dxftype == "ARC":
            c = e.dxf.center
            paths.append(Path(segments=[
                ArcSeg((c.x, c.y), e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle, direction="ccw")
            ]))
        elif dxftype in ("LWPOLYLINE", "POLYLINE"):
            segs = []
            for sub in e.virtual_entities():
                if sub.dxftype() == "LINE":
                    segs.append(LineSeg((sub.dxf.start.x, sub.dxf.start.y), (sub.dxf.end.x, sub.dxf.end.y)))
                elif sub.dxftype() == "ARC":
                    c = sub.dxf.center
                    segs.append(ArcSeg((c.x, c.y), sub.dxf.radius, sub.dxf.start_angle, sub.dxf.end_angle, direction="ccw"))
            closed = bool(getattr(e, "closed", None) if dxftype == "LWPOLYLINE" else getattr(e, "is_closed", False))
            if segs:
                paths.append(Path(segments=segs, closed=closed))
    return paths
