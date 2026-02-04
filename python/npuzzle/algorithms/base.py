from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Protocol

from ..puzzle_state import PuzzleState


IsGoalStateFn = Callable[[PuzzleState], bool]
OnDiscoverFn = Callable[[list[dict], Optional[PuzzleState], Optional[list[PuzzleState]]], None]
HeuristicFn = Callable[[PuzzleState], int]
OnResetExpansionOrderFn = Callable[[], None]


class SearchAlgorithm(Protocol):
    def iterate(self) -> bool:
        ...

    def peek(self) -> Optional[PuzzleState]:
        ...

    def was_goal_found(self) -> bool:
        ...

    def get_statistics(self) -> list[dict]:
        ...
