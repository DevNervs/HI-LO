"""Top-level entry point for turning CAM operations into a G-code program.

All coordinates are millimeters (G21). To support a different controller
dialect, add a new module under `cam/postprocessors/` exposing a class with
the same `render(moves) -> str` interface as `GRBLPost`, and register it in
`_POSTPROCESSORS` below.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Protocol


class _Operation(Protocol):
    def generate(self) -> list: ...


@dataclass
class Machine:
    spindle_speed: int = 12000
    spindle_warmup_s: float = 1.0
    program_name: str = "CAM Program"
    postprocessor: str = "grbl"

    def _post(self):
        if self.postprocessor not in _POSTPROCESSORS:
            raise ValueError(
                f"Unknown postprocessor '{self.postprocessor}'. "
                f"Available: {sorted(_POSTPROCESSORS)}"
            )
        return _POSTPROCESSORS[self.postprocessor](self)

    def render(self, operations: List[_Operation]) -> str:
        moves = []
        for op in operations:
            moves.extend(op.generate())
        return self._post().render(moves)

    def save(self, operations: List[_Operation], filename: str) -> str:
        text = self.render(operations)
        with open(filename, "w") as f:
            f.write(text)
        return text


def _load_postprocessors():
    from .postprocessors.grbl import GRBLPost

    return {"grbl": GRBLPost}


_POSTPROCESSORS = _load_postprocessors()
