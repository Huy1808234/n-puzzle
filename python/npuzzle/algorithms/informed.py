from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Callable, Optional

from .base import HeuristicFn, IsGoalStateFn, OnDiscoverFn
from ..puzzle_state import PuzzleState


@dataclass
class _PQNode:
    f: int
    order: int
    explored: bool
    state: PuzzleState


class InformedSearch:
    def __init__(
        self,
        *,
        initial_state: PuzzleState,
        is_goal_state: IsGoalStateFn,
        on_discover: OnDiscoverFn,
        heuristic_function: HeuristicFn,
        f_score_function: Callable[[PuzzleState], int],
    ) -> None:
        self.is_goal_state = is_goal_state
        self.on_discover = on_discover
        self.heuristic_function = heuristic_function
        self.f_score_function = f_score_function

        self.closed_set: dict[str, bool] = {}
        self.closed_set_size = 0
        self.goal_found = False

        # JS only assigns an insertion order to successors; start at 1 so the
        # initial node always wins tie-breaks.
        self._nonce = 1
        self._heap: list[tuple[int, int, _PQNode]] = []

        initial_state.set_heuristic_value(self.heuristic_function(initial_state))
        node = _PQNode(
            f=int(self.f_score_function(initial_state)),
            explored=False,
            order=0,
            state=initial_state,
        )
        heapq.heappush(self._heap, (node.f, node.order, node))

        self.on_discover(
            [{"originalState": initial_state, "depth": 0, "kind": "normal"}],
            None,
            None,
        )

    def get_statistics(self) -> list[dict]:
        return [
            {"name": "Open list", "value": len(self._heap)},
            {"name": "Closed list", "value": self.closed_set_size},
        ]

    def in_open_list(self, state: PuzzleState) -> bool:
        state_str = state.to_string()
        for _, _, node in self._heap:
            if node.state.to_string() == state_str:
                return True
        return False

    def _pop_next_unexplored(self) -> Optional[_PQNode]:
        while self._heap:
            _, _, node = heapq.heappop(self._heap)
            if not node.explored:
                return node
        return None

    def iterate(self) -> bool:
        if self.goal_found:
            return True

        expected = self.peek()

        node = self._pop_next_unexplored()
        if node is None:
            return True

        if expected is not None and node.state.to_string() != expected.to_string():
            # JS alerts here; we keep running.
            pass

        state = node.state
        state_str = state.to_string()

        explored_states: list[PuzzleState] = []

        self.closed_set_size += 1
        if state_str not in self.closed_set:
            self.closed_set[state_str] = True

            for _, _, other in self._heap:
                if other.state.to_string() == state_str:
                    explored_states.append(other.state)
                    other.explored = True
                    self.closed_set_size += 1

        if self.is_goal_state(state):
            self.goal_found = True
            self.on_discover(
                [{"originalState": state, "kind": "goal"}],
                state.get_parent(),
                None,
            )
            return True

        successors = state.generate_successors()
        augmented_successors: list[dict] = []

        for successor in successors:
            successor.set_heuristic_value(self.heuristic_function(successor))
            successor_str = successor.to_string()
            augmented_state = {"originalState": successor}

            if self.in_open_list(successor):
                self.closed_set_size += 1
                self.closed_set[successor_str] = True
                augmented_state["kind"] = "repeat"
            elif successor_str in self.closed_set:
                augmented_state["kind"] = "repeat"
            else:
                augmented_state["kind"] = "normal"
                f_val = int(math.floor(self.f_score_function(successor)))
                pq_node = _PQNode(
                    f=f_val,
                    explored=False,
                    order=self._nonce,
                    state=successor,
                )
                self._nonce += 1
                heapq.heappush(self._heap, (pq_node.f, pq_node.order, pq_node))

            augmented_successors.append(augmented_state)

        self.on_discover(augmented_successors, state, explored_states)
        return False

    def peek(self) -> Optional[PuzzleState]:
        # Drop explored nodes at the top, matching JS behavior.
        while self._heap and self._heap[0][2].explored:
            heapq.heappop(self._heap)

        if not self._heap:
            return None
        return self._heap[0][2].state

    def was_goal_found(self) -> bool:
        return self.goal_found
