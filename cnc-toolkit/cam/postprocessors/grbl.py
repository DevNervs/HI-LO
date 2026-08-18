"""GRBL G-code postprocessor.

GRBL (the common Arduino-based controller for hobby routers/lasers/plasma)
only understands motion codes G0/G1/G2/G3, G4 dwell, and a handful of M
codes — no canned cycles (G81 etc.), so `toolpath.DrillOperation` already
expands peck drilling into explicit moves.
"""
from __future__ import annotations

from typing import List

from ..toolpath import Move


class GRBLPost:
    def __init__(self, machine):
        self.machine = machine

    def render(self, moves: List[Move]) -> str:
        lines = [
            f"( {self.machine.program_name} )",
            "( Postprocessor: GRBL )",
            "G21 ( units: mm )",
            "G90 ( absolute positioning )",
            "G17 ( XY plane )",
            f"M3 S{self.machine.spindle_speed} ( spindle on )",
        ]
        if self.machine.spindle_warmup_s:
            lines.append(f"G4 P{self.machine.spindle_warmup_s:.2f} ( spindle warm-up )")

        last_feed = None
        for m in moves:
            if m.kind == "rapid":
                lines.append(f"G0 X{m.x:.4f} Y{m.y:.4f} Z{m.z:.4f}")
            elif m.kind == "line":
                lines.append(f"G1 X{m.x:.4f} Y{m.y:.4f} Z{m.z:.4f}{self._feed(m, last_feed)}")
                last_feed = m.feed if m.feed is not None else last_feed
            elif m.kind in ("arc_cw", "arc_ccw"):
                code = "G2" if m.kind == "arc_cw" else "G3"
                lines.append(
                    f"{code} X{m.x:.4f} Y{m.y:.4f} Z{m.z:.4f} "
                    f"I{m.i:.4f} J{m.j:.4f}{self._feed(m, last_feed)}"
                )
                last_feed = m.feed if m.feed is not None else last_feed
            elif m.kind == "dwell":
                lines.append(f"G4 P{m.dwell:.3f}")
            else:
                raise ValueError(f"Unknown move kind: {m.kind!r}")

        lines.append("M5 ( spindle off )")
        lines.append("M2 ( program end )")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _feed(move: Move, last_feed) -> str:
        if move.feed is not None and move.feed != last_feed:
            return f" F{move.feed:.1f}"
        return ""
