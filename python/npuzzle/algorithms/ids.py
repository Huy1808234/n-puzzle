from __future__ import annotations

from typing import Optional

from .base import IsGoalStateFn, OnDiscoverFn, OnResetExpansionOrderFn
from ..puzzle_state import PuzzleState


class IterativeDeepeningSearch:
    def __init__(
        self,
        *,
        initial_state: PuzzleState,
        is_goal_state: IsGoalStateFn,
        on_discover: OnDiscoverFn,
        on_reset_expansion_order: OnResetExpansionOrderFn,
    ) -> None:
        self.is_goal_state = is_goal_state
        self.on_discover = on_discover
        self.on_reset_expansion_order = on_reset_expansion_order

        self.closed_set: dict[str, bool] = {}
        self.closed_set_size = 0

        self.max_depth = 0
        self.goal_found = False

        self.augmented_initial_state: dict = {
            "originalState": initial_state,
            "depth": 0,
            "kind": "culled",
        }

        self.open_list: list[dict] = []

        self.on_discover([self.augmented_initial_state], None, None)

    def add_to_closed_set(self, state: PuzzleState) -> None:
        self.closed_set[state.to_string()] = True
        self.closed_set_size += 1

    def add_to_open_list(self, augmented_state: dict) -> None:
        self.open_list.append(augmented_state)

    def get_max_depth(self) -> int:
        return self.max_depth

    def get_next_state_from_open_list(self) -> dict:
        return self.open_list.pop()

    def get_statistics(self) -> list[dict]:
        return [
            {"name": "Maximum depth", "value": self.get_max_depth()},
            {"name": "Open list", "value": len(self.open_list)},
            {"name": "Closed list", "value": self.closed_set_size},
        ]

    def in_closed_set(self, state: PuzzleState) -> bool:
        return state.to_string() in self.closed_set

    def in_open_list(self, state: PuzzleState) -> bool:
        state_str = state.to_string()
        return any(s["originalState"].to_string() == state_str for s in self.open_list)

    def iterate(self) -> bool:
        if self.goal_found:
            return True

        max_depth = self.get_max_depth()
        num_states = 0

        if len(self.open_list) == 0:
            max_depth += 1
            self.max_depth = max_depth

            self.augmented_initial_state["kind"] = "normal"
            self.augmented_initial_state["expansionOrder"] = 0
            self.open_list = [self.augmented_initial_state]
            self.closed_set = {}
            self.closed_set_size = 0
            self.on_reset_expansion_order()
            self.on_discover(self.open_list, None, None)
            return False

        while len(self.open_list) > 0 and num_states == 0:
            augmented_state = self.get_next_state_from_open_list()
            state: PuzzleState = augmented_state["originalState"]

            if self.is_goal_state(state):
                self.goal_found = True
                self.on_discover(
                    [
                        {
                            "originalState": state,
                            "kind": "goal",
                            "depth": augmented_state.get("depth", state.get_depth()),
                        }
                    ],
                    state.get_parent(),
                    None,
                )
                return True

            if augmented_state["depth"] < max_depth:
                parent_state = state
                successors = parent_state.generate_successors()
                child_depth = augmented_state["depth"] + 1

                self.add_to_closed_set(parent_state)

                augmented_successors: list[dict] = []
                for successor in successors:
                    child_aug = {
                        "originalState": successor,
                        "depth": child_depth,
                        "kind": "normal",
                    }

                    if self.in_closed_set(successor):
                        child_aug["kind"] = "repeat"
                    elif self.in_open_list(successor):
                        child_aug["kind"] = "repeat"
                    elif child_aug["depth"] >= self.get_max_depth():
                        child_aug["kind"] = "culled"
                    else:
                        self.add_to_open_list(child_aug)

                    augmented_successors.append(child_aug)
                    num_states += 1

                self.on_discover(augmented_successors, parent_state, None)

        return self.goal_found

    def peek(self) -> Optional[PuzzleState]:
        for i in range(len(self.open_list) - 1, -1, -1):
            state: PuzzleState = self.open_list[i]["originalState"]
            if state.get_depth() < self.get_max_depth():
                return state
        return None

    def was_goal_found(self) -> bool:
        return self.goal_found
