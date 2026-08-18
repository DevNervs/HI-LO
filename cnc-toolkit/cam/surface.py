"""3D (объёмная) обработка поверхности по STL через opencamlib.

Даёт то, ради чего обычно берут ArtCAM/Aspire: фрезеровку рельефа по
3D-модели растровыми проходами (drop-cutter). Модель — любой STL
(из CadQuery, OpenSCAD, скульптинга и т.д.).

Соглашение по координатам: как и во всём пакете, Z=0 — верх заготовки,
вниз — отрицательные. STL может быть смоделирован в любых Z — перед
расчётом модель автоматически сдвигается так, чтобы её верхняя точка
оказалась на Z=0 (т.е. рельеф "утоплен" в заготовку сверху).

Требует `pip install opencamlib` (см. requirements-3d.txt).
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .toolpath import Move, Tool


def stl_bounds(path: str) -> Tuple[float, float, float, float, float, float]:
    """(min_x, min_y, min_z, max_x, max_y, max_z) для binary или ASCII STL."""
    with open(path, "rb") as f:
        header = f.read(84)
        if len(header) < 84:
            raise ValueError(f"{path}: слишком короткий для STL")
        count = struct.unpack("<I", header[80:84])[0]
        f.seek(0, 2)
        size = f.tell()
        is_binary = size == 84 + count * 50

    mins = [math.inf] * 3
    maxs = [-math.inf] * 3

    def feed(x, y, z):
        for i, v in enumerate((x, y, z)):
            mins[i] = min(mins[i], v)
            maxs[i] = max(maxs[i], v)

    if is_binary:
        with open(path, "rb") as f:
            f.seek(84)
            for _ in range(count):
                data = f.read(50)
                vals = struct.unpack("<12f", data[:48])
                for t in range(3):
                    feed(vals[3 + t * 3], vals[4 + t * 3], vals[5 + t * 3])
    else:
        with open(path, "r") as f:
            for line in f:
                parts = line.split()
                if parts and parts[0] == "vertex":
                    feed(float(parts[1]), float(parts[2]), float(parts[3]))
    if not math.isfinite(mins[0]):
        raise ValueError(f"{path}: не найдено ни одной вершины")
    return (mins[0], mins[1], mins[2], maxs[0], maxs[1], maxs[2])


def _rdp_row(points: List[Tuple[float, float, float]], tol: float) -> List[Tuple[float, float, float]]:
    """Прореживание точек ряда (y постоянен): убирает точки, лежащие на
    прямой в плоскости (x, z) с допуском tol."""
    if len(points) < 3:
        return points

    def deviation(a, b, p):
        ax, az = a[0], a[2]
        bx, bz = b[0], b[2]
        px, pz = p[0], p[2]
        dx, dz = bx - ax, bz - az
        length = math.hypot(dx, dz)
        if length < 1e-12:
            return math.hypot(px - ax, pz - az)
        return abs(dx * (az - pz) - (ax - px) * dz) / length

    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i0, i1 = stack.pop()
        if i1 <= i0 + 1:
            continue
        worst_i, worst_d = -1, tol
        for i in range(i0 + 1, i1):
            d = deviation(points[i0], points[i1], points[i])
            if d >= worst_d:
                worst_i, worst_d = i, d
        if worst_i >= 0:
            keep[worst_i] = True
            stack.append((i0, worst_i))
            stack.append((worst_i, i1))
    return [p for p, k in zip(points, keep) if k]


@dataclass
class SurfaceRasterOperation:
    """Растровая 3D-обработка STL-рельефа (зигзаг вдоль X).

    step_down=None — только чистовой проход по поверхности; иначе сначала
    черновые слои (поверхность, ограниченная снизу уровнем слоя), затем
    чистовой.
    """

    stl_path: str
    tool: Tool
    cutter: str = "ball"  # "ball" (шаровая) | "flat" (цилиндрическая) | "bull" (тороидальная)
    corner_radius: float = 1.0  # радиус скругления для "bull"
    stepover: float = 0.8  # мм между строками растра
    sampling: float = 0.3  # мм шаг расчёта вдоль строки
    step_down: Optional[float] = None  # мм на черновой слой (None = без черновых)
    stock_allowance: float = 0.0  # припуск, оставляемый черновыми слоями
    safe_z: float = 5.0
    point_tolerance: float = 0.01  # допуск прореживания точек, мм

    def _make_cutter(self):
        import opencamlib as ocl

        d = self.tool.diameter
        length = 50.0
        if self.cutter == "ball":
            return ocl.BallCutter(d, length)
        if self.cutter == "flat":
            return ocl.CylCutter(d, length)
        if self.cutter == "bull":
            return ocl.BullCutter(d, self.corner_radius, length)
        raise ValueError(f"Неизвестный тип фрезы: {self.cutter!r}")

    def generate(self) -> List[Move]:
        import opencamlib as ocl

        min_x, min_y, min_z, max_x, max_y, max_z = stl_bounds(self.stl_path)
        z_shift = -max_z  # верх модели -> Z0
        depth_total = max_z - min_z

        surf = ocl.STLSurf()
        ocl.STLReader(self.stl_path, surf)
        cutter = self._make_cutter()

        pdc = ocl.PathDropCutter()
        pdc.setSTL(surf)
        pdc.setCutter(cutter)
        pdc.setZ(min_z)  # нижний предел следования за поверхностью
        pdc.setSampling(self.sampling)

        r = self.tool.diameter / 2

        def surface_rows() -> List[List[Tuple[float, float, float]]]:
            rows = []
            y = min_y - r
            row_index = 0
            while y <= max_y + r + 1e-9:
                path = ocl.Path()
                path.append(ocl.Line(
                    ocl.Point(min_x - r, y, 0),
                    ocl.Point(max_x + r, y, 0),
                ))
                pdc.setPath(path)
                pdc.run()
                pts = [(p.x, p.y, p.z + z_shift) for p in pdc.getCLPoints()]
                if row_index % 2:
                    pts.reverse()
                if pts:
                    rows.append(pts)
                row_index += 1
                y += self.stepover
            return rows

        rows = surface_rows()

        levels: List[Optional[float]] = []
        if self.step_down:
            level = -self.step_down
            while level > -depth_total:
                levels.append(level)
                level -= self.step_down
        levels.append(None)  # None = чистовой проход без ограничения снизу

        moves: List[Move] = []
        for level in levels:
            for pts in rows:
                if level is not None:
                    row_pts = [(x, y, max(z, level) + self.stock_allowance) for x, y, z in pts]
                else:
                    row_pts = pts
                row_pts = _rdp_row(row_pts, self.point_tolerance)
                x0, y0, z0 = row_pts[0]
                moves.append(Move("rapid", x0, y0, self.safe_z))
                moves.append(Move("line", x0, y0, z0, feed=self.tool.plunge_rate))
                for x, y, z in row_pts[1:]:
                    moves.append(Move("line", x, y, z, feed=self.tool.feed_rate))
        moves.append(Move("rapid", moves[-1].x, moves[-1].y, self.safe_z))
        return moves
