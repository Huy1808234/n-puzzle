from __future__ import annotations

from .base import HeuristicFn, IsGoalStateFn, OnDiscoverFn
from .informed import InformedSearch
from ..puzzle_state import PuzzleState


class AStarSearch(InformedSearch):
    def __init__(
        self,
        *,
        initial_state: PuzzleState,
        is_goal_state: IsGoalStateFn,
        on_discover: OnDiscoverFn,
        heuristic_function: HeuristicFn,
    ) -> None:
        super().__init__(
            initial_state=initial_state,
            is_goal_state=is_goal_state,
            on_discover=on_discover,
            heuristic_function=heuristic_function,
            f_score_function=lambda s: s.get_depth() + (s.get_heuristic_value() or 0),
        )
