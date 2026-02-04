from __future__ import annotations

from typing import Optional

from .base import IsGoalStateFn, OnDiscoverFn
from ..puzzle_state import PuzzleState


class DepthFirstSearch:
    def __init__(
        self,
        *,
        initial_state: PuzzleState,
        is_goal_state: IsGoalStateFn,
        on_discover: OnDiscoverFn,
    ) -> None:
        self.is_goal_state = is_goal_state
        self.on_discover = on_discover

        self.closed_set: dict[str, bool] = {}
        self.closed_set_size = 0

        self.open_list: list[PuzzleState] = [initial_state]
        self.goal_found = False

        self.on_discover(
            [{"originalState": initial_state, "depth": 0, "kind": "normal"}],
            None,
            None,
        )

    def add_to_closed_set(self, state: PuzzleState) -> None:
        self.closed_set[state.to_string()] = True
        self.closed_set_size += 1

    def add_to_open_list(self, state: PuzzleState) -> None:
        self.open_list.append(state)

    def get_statistics(self) -> list[dict]:
        return [
            {"name": "Open list", "value": len(self.open_list)},
            {"name": "Closed list", "value": self.closed_set_size},
        ]

    def in_closed_set(self, state: PuzzleState) -> bool:
        return state.to_string() in self.closed_set

    def iterate(self) -> bool:
        if self.goal_found:
            return True

        state = self.open_list.pop()

        if self.is_goal_state(state):
            self.goal_found = True
            self.on_discover(
                [{"originalState": state, "kind": "goal"}],
                state.get_parent(),
                None,
            )
            return True

        self.add_to_closed_set(state)

        successors = state.generate_successors()
        augmented_successors: list[dict] = []
        for successor in successors:
            augmented_state = {"originalState": successor, "kind": "normal"}
            if self.in_closed_set(successor):
                augmented_state["kind"] = "repeat"
            else:
                self.add_to_open_list(successor)
            augmented_successors.append(augmented_state)

        self.on_discover(augmented_successors, state, None)
        return self.goal_found

    def peek(self) -> Optional[PuzzleState]:
        return self.open_list[-1] if self.open_list else None

    def was_goal_found(self) -> bool:
        return self.goal_found
