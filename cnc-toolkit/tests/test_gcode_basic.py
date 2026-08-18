import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cam import (
    ContourOperation,
    DrillOperation,
    Machine,
    PocketOperation,
    Tool,
    circle,
    export_dxf,
    export_svg,
    import_dxf,
    import_svg,
    rectangle,
)


def test_contour_outside_offset():
    tool = Tool(diameter=6.0, feed_rate=800, plunge_rate=200)
    outline = rectangle(0, 0, 20, 10)
    op = ContourOperation(outline, tool, depth=3.0, step_down=1.5, side="outside")
    moves = op.generate()
    assert moves[0].kind == "rapid"
    xs = [m.x for m in moves]
    ys = [m.y for m in moves]
    assert min(xs) < 0 and max(xs) > 20
    assert min(ys) < 0 and max(ys) > 10


def test_full_circle_splits_into_two_arcs():
    tool = Tool(diameter=3.0, feed_rate=500, plunge_rate=150)
    shape = circle(0, 0, 10)
    op = ContourOperation(shape, tool, depth=2.0, step_down=2.0, side="on")
    moves = op.generate()
    arc_moves = [m for m in moves if m.kind in ("arc_cw", "arc_ccw")]
    assert len(arc_moves) == 2


def test_pocket_generates_moves_within_bounds():
    tool = Tool(diameter=3.0, feed_rate=600, plunge_rate=150)
    shape = rectangle(0, 0, 20, 20)
    op = PocketOperation(shape, tool, depth=2.0, step_down=2.0, stepover=0.5)
    moves = op.generate()
    assert len(moves) > 0
    for m in moves:
        assert -1 <= m.x <= 21 and -1 <= m.y <= 21


def test_drill_peck_count():
    tool = Tool(diameter=3.0, feed_rate=500, plunge_rate=100)
    op = DrillOperation([(0, 0)], tool, depth=9.0, peck_depth=3.0)
    moves = op.generate()
    line_moves = [m for m in moves if m.kind == "line"]
    assert len(line_moves) == 3  # 3mm, 6mm, 9mm pecks


def test_gcode_render_grbl():
    tool = Tool(diameter=6.0, feed_rate=800, plunge_rate=200)
    outline = rectangle(0, 0, 20, 10)
    op = ContourOperation(outline, tool, depth=3.0, step_down=1.5, side="outside")
    machine = Machine(program_name="test")
    text = machine.render([op])
    assert "G21" in text
    assert "M3 S12000" in text
    assert text.strip().endswith("M2 ( program end )")


def test_svg_round_trip(tmp_path):
    outline = rectangle(0, 0, 20, 10)
    out = tmp_path / "r.svg"
    export_svg([outline], str(out))
    loaded = import_svg(str(out))
    assert len(loaded) == 1
    assert len(loaded[0].to_polyline()) >= 4


def test_dxf_round_trip(tmp_path):
    outline = rectangle(0, 0, 20, 10)
    hole = circle(10, 5, 3)
    out = tmp_path / "r.dxf"
    export_dxf([outline, hole], str(out))
    loaded = import_dxf(str(out))
    assert len(loaded) == 2
