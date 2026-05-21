from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class TurnAction:
    token_index: int
    destination: Tuple[int, int]
    wall_orientation: str
    wall_position: Tuple[int, int]
    score: float = 0.0
    plan: Optional[str] = None
