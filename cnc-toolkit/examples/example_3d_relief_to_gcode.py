"""Полный 3D-цикл "как в ArtCAM": рельеф (синусоидальные волны 80x50мм,
глубина 6мм) -> черновая + чистовая обработка шаровой фрезой ->
G-code для GRBL.

STL рельефа генерируется прямо здесь (сетка высот -> треугольники), без
внешних зависимостей; вместо него можно подставить любой свой STL —
из CadQuery, OpenSCAD, Blender, 3D-сканера и т.д.

Требует: pip install -r requirements-3d.txt (opencamlib)
Run: python3 examples/example_3d_relief_to_gcode.py
"""
import math
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import Machine, Tool
from cam.surface import SurfaceRasterOperation

OUT = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Генерация рельефа: волнистая поверхность 80x50, амплитуда 3мм,
#    верх на Z=0, дно на Z=-6 (в соглашении STL: 0..6, верх=6)
# ---------------------------------------------------------------------------
W, H, DEPTH = 80.0, 50.0, 6.0
STEP = 1.0


def height(x, y):
    z = 3.0 + 1.5 * math.sin(x / 8.0) * math.cos(y / 6.0) + 1.5 * math.sin((x + y) / 11.0)
    return max(0.05, min(DEPTH, z))


nx, ny = int(W / STEP) + 1, int(H / STEP) + 1
grid = [[height(i * STEP, j * STEP) for j in range(ny)] for i in range(nx)]

triangles = []
for i in range(nx - 1):
    for j in range(ny - 1):
        x0, y0, x1, y1 = i * STEP, j * STEP, (i + 1) * STEP, (j + 1) * STEP
        a = (x0, y0, grid[i][j])
        b = (x1, y0, grid[i + 1][j])
        c = (x1, y1, grid[i + 1][j + 1])
        d = (x0, y1, grid[i][j + 1])
        triangles.append((a, b, c))
        triangles.append((a, c, d))

stl_path = os.path.join(OUT, "relief.stl")
with open(stl_path, "wb") as f:
    f.write(b"\0" * 80)
    f.write(struct.pack("<I", len(triangles)))
    for tri in triangles:
        f.write(struct.pack("<3f", 0, 0, 1))
        for v in tri:
            f.write(struct.pack("<3f", *v))
        f.write(struct.pack("<H", 0))
print(f"Рельеф: {len(triangles)} треугольников -> relief.stl")

# ---------------------------------------------------------------------------
# 2. Обработка: черновая слоями по 2мм + чистовая шаровой фрезой d6
# ---------------------------------------------------------------------------
ball = Tool(diameter=6.0, feed_rate=1200, plunge_rate=300, spindle_speed=18000)

op = SurfaceRasterOperation(
    stl_path,
    ball,
    cutter="ball",
    stepover=1.2,     # для дерева норм; для металла/финиша уменьшить
    sampling=0.4,
    step_down=2.0,    # черновые слои
    safe_z=5.0,
)

machine = Machine(program_name="3D relief 80x50 (rough+finish, ball d6)", spindle_speed=18000)
machine.save([op], os.path.join(OUT, "relief.nc"))

n_lines = sum(1 for _ in open(os.path.join(OUT, "relief.nc")))
print(f"Готово: relief.nc ({n_lines} строк G-code) ->", OUT)
