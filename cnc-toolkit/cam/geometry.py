"""Vector geometry primitives shared by the SVG/DXF I/O and CAM toolpath code.

Coordinates are plain (x, y) tuples in millimeters, X pointing right and Y
pointing up (standard math / CAD convention, viewed from above the machine
table). Angles are degrees, increasing counter-clockwise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Sequence, Tuple, Union

Point = Tuple[float, float]


def point_on_circle(center: Point, r: float, angle_deg: float) -> Point:
    a = math.radians(angle_deg)
    return (center[0] + r * math.cos(a), center[1] + r * math.sin(a))


@dataclass
class LineSeg:
    start: Point
    end: Point


@dataclass
class ArcSeg:
    center: Point
    radius: float
    start_angle: float  # degrees
    end_angle: float  # degrees
    direction: str = "ccw"  # "ccw" or "cw"

    @property
    def start(self) -> Point:
        return point_on_circle(self.center, self.radius, self.start_angle)

    @property
    def end(self) -> Point:
        return point_on_circle(self.center, self.radius, self.end_angle)

    def is_full_circle(self) -> bool:
        return abs(abs(self.end_angle - self.start_angle) - 360.0) < 1e-6


Segment = Union[LineSeg, ArcSeg]


@dataclass
class Path:
    """An ordered chain of line/arc segments, optionally closed."""

    segments: List[Segment] = field(default_factory=list)
    closed: bool = False

    def add_line(self, end: Point) -> "Path":
        start = self.segments[-1].end if self.segments else end
        self.segments.append(LineSeg(start, end))
        return self

    def bounds(self) -> Tuple[float, float, float, float]:
        pts = self.to_polyline()
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))

    def to_polyline(self, arc_tolerance: float = 0.05) -> List[Point]:
        """Flatten the path (including arcs) into a list of (x, y) points.

        Used for offsetting, pocket clipping, and other operations that only
        need an approximate polygon rather than exact arc geometry.
        """
        pts: List[Point] = []
        for seg in self.segments:
            if isinstance(seg, LineSeg):
                if not pts:
                    pts.append(seg.start)
                pts.append(seg.end)
            else:
                arc_pts = _arc_to_points(seg, arc_tolerance)
                if pts:
                    arc_pts = arc_pts[1:]
                pts.extend(arc_pts)
        return pts


def _arc_to_points(arc: ArcSeg, tolerance: float) -> List[Point]:
    sweep = arc.end_angle - arc.start_angle
    if arc.direction == "cw" and sweep > 0:
        sweep -= 360
    elif arc.direction == "ccw" and sweep < 0:
        sweep += 360
    # Chord-error -> angular step: tolerance = r * (1 - cos(step/2))
    r = max(arc.radius, 1e-6)
    step = 2 * math.degrees(math.acos(max(0.0, 1 - tolerance / r)))
    step = max(1.0, min(step, 15.0))
    steps = max(2, int(math.ceil(abs(sweep) / step)))
    return [
        point_on_circle(arc.center, arc.radius, arc.start_angle + sweep * i / steps)
        for i in range(steps + 1)
    ]


def polyline(points: Sequence[Point], closed: bool = False) -> Path:
    path = Path(closed=closed)
    for a, b in zip(points, points[1:]):
        path.segments.append(LineSeg(a, b))
    if closed and points[0] != points[-1]:
        path.segments.append(LineSeg(points[-1], points[0]))
    return path


def polygon(points: Sequence[Point]) -> Path:
    return polyline(points, closed=True)


def rectangle(x: float, y: float, width: float, height: float) -> Path:
    return polygon([(x, y), (x + width, y), (x + width, y + height), (x, y + height)])


def circle(cx: float, cy: float, r: float, direction: str = "ccw") -> Path:
    return Path(
        segments=[ArcSeg((cx, cy), r, 0.0, 360.0, direction=direction)],
        closed=True,
    )


def offset_polygon(points: Sequence[Point], distance: float, join_style: str = "miter") -> List[Point]:
    """Offset a closed polygon outward (positive distance) or inward (negative).

    Returns the exterior ring of the largest resulting polygon, or an empty
    list if the offset erases the shape entirely (e.g. inward offset larger
    than the shape itself).
    """
    from shapely.geometry import Polygon

    join_map = {"miter": 2, "round": 1, "bevel": 3}
    poly = Polygon(points)
    if not poly.is_valid:
        poly = poly.buffer(0)
    offset = poly.buffer(distance, join_style=join_map.get(join_style, 2))
    if offset.is_empty:
        return []
    if offset.geom_type == "MultiPolygon":
        offset = max(offset.geoms, key=lambda g: g.area)
    return list(offset.exterior.coords)[:-1]
