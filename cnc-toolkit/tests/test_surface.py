import os
import struct
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

pytest.importorskip("opencamlib")

from cam import Tool
from cam.surface import SurfaceRasterOperation, stl_bounds


def _write_box_stl(path, w=20.0, h=20.0, depth=5.0):
    """Плоская плита w x h высотой depth (верхняя грань + бока + дно)."""
    v = [
        (0, 0, 0), (w, 0, 0), (w, h, 0), (0, h, 0),
        (0, 0, depth), (w, 0, depth), (w, h, depth), (0, h, depth),
    ]
    faces = [
        (4, 5, 6), (4, 6, 7),  # верх
        (0, 2, 1), (0, 3, 2),  # низ
        (0, 1, 5), (0, 5, 4),
        (1, 2, 6), (1, 6, 5),
        (2, 3, 7), (2, 7, 6),
        (3, 0, 4), (3, 4, 7),
    ]
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(faces)))
        for a, b, c in faces:
            f.write(struct.pack("<3f", 0, 0, 0))
            for i in (a, b, c):
                f.write(struct.pack("<3f", *v[i]))
            f.write(struct.pack("<H", 0))


def test_stl_bounds(tmp_path):
    p = tmp_path / "box.stl"
    _write_box_stl(str(p))
    assert stl_bounds(str(p)) == (0, 0, 0, 20, 20, 5)


def test_flat_surface_stays_at_top(tmp_path):
    p = tmp_path / "box.stl"
    _write_box_stl(str(p))
    tool = Tool(diameter=6.0, feed_rate=1000, plunge_rate=300)
    op = SurfaceRasterOperation(str(p), tool, cutter="flat", stepover=2.0, sampling=0.5)
    moves = op.generate()
    assert moves, "должны быть сгенерированы перемещения"
    # Над плоской плитой фреза, стоящая на детали, идёт по Z=0 (верх модели)
    cut_zs = [m.z for m in moves if m.kind == "line"]
    assert max(cut_zs) <= 1e-6
    on_top = [z for z in cut_zs if abs(z) < 1e-6]
    assert on_top, "часть траектории должна идти по верхней грани (Z=0)"


def test_step_down_clamps_roughing(tmp_path):
    p = tmp_path / "box.stl"
    _write_box_stl(str(p), depth=6.0)
    tool = Tool(diameter=6.0, feed_rate=1000, plunge_rate=300)
    op = SurfaceRasterOperation(str(p), tool, cutter="flat", stepover=4.0,
                                sampling=0.5, step_down=2.0)
    moves = op.generate()
    cut_zs = sorted({round(m.z, 3) for m in moves if m.kind == "line"})
    # Черновые уровни -2 и -4 должны присутствовать, глубже дна (-6) — нет
    assert -2.0 in cut_zs and -4.0 in cut_zs
    assert min(cut_zs) >= -6.0 - 1e-6
