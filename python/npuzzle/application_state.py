from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from .configuration import Configuration
from .puzzle_state import PuzzleState
from .search_tree import SearchTree, SearchTreeNode
from .algorithms import (
    AStarSearch,
    BreadthFirstSearch,
    DepthFirstSearch,
    GreedySearch,
    IterativeDeepeningSearch,
)


AlgorithmType = object


@dataclass
class ApplicationState:
    configuration: Configuration
    search_tree: SearchTree = field(default_factory=SearchTree)

    algorithm: Optional[AlgorithmType] = None
    state: str = "stopped"  # stopped|running|paused|complete
    statistics: list[dict] = field(default_factory=list)
    goal_state: Optional[PuzzleState] = None

    _expansion_order: int = 1
    _states_to_nodes: dict[str, SearchTreeNode] = field(default_factory=dict)
    _last_next_state_id: Optional[str] = None

    def is_running(self) -> bool:
        return self.state == "running"

    def is_complete(self) -> bool:
        return self.state == "complete"

    def is_stopped(self) -> bool:
        return self.state == "stopped"

    def get_statistics(self) -> list[dict]:
        return self.statistics

    def get_tree(self) -> SearchTree:
        return self.search_tree

    def get_goal_state(self) -> Optional[PuzzleState]:
        return self.goal_state

    def reset(self) -> "ApplicationState":
        self.algorithm = None
        self.state = "stopped"
        self.statistics = []
        self.goal_state = None
        self._expansion_order = 1
        self._states_to_nodes = {}
        self._last_next_state_id = None
        self.search_tree.set_root_node(None)
        self.configuration.get_initial_state().set_heuristic_value(None)
        return self

    def start(self) -> "ApplicationState":
        cfg = self.configuration
        alg_key = cfg.get_algorithm()
        initial_state = cfg.get_initial_state()
        goal_state = cfg.get_goal_state()

        heur_name: Optional[str] = None
        if cfg.get_available_algorithms()[alg_key]["usesHeuristic"]:
            heur = cfg.get_heuristic()
            if heur is None:
                heur = cfg.get_default_heuristic()
                cfg.set_heuristic(heur)
            heur_name = cfg.get_available_heuristics()[heur]["fnName"]

        def is_goal_state(state: PuzzleState) -> bool:
            return state.is_equal_to(goal_state)

        def heuristic_function(state: PuzzleState) -> int:
            if heur_name is None:
                return 0
            fn = getattr(PuzzleState, heur_name)
            return int(fn(state, goal_state))

        def on_reset_expansion_order() -> None:
            self._expansion_order = 1

        def _clear_tree() -> None:
            self._states_to_nodes = {}
            self.search_tree.set_root_node(None)
            self._last_next_state_id = None

        def _ensure_node(state: PuzzleState, parent_state: Optional[PuzzleState], kind: str) -> None:
            state_id = state.get_long_identifier()
            if state_id in self._states_to_nodes:
                self._states_to_nodes[state_id].get_attributes()["kind"] = kind
                return

            parent_node: Optional[SearchTreeNode] = None
            if parent_state is not None:
                parent_id = parent_state.get_long_identifier()
                parent_node = self._states_to_nodes.get(parent_id)

            node = SearchTreeNode(parent_node, state, {"kind": kind})
            self._states_to_nodes[state_id] = node

            if self.search_tree.get_root_node() is None and parent_node is None:
                self.search_tree.set_root_node(node)

        def _get_kind(state: PuzzleState) -> Optional[str]:
            node = self._states_to_nodes.get(state.get_long_identifier())
            if node is None:
                return None
            return node.get_attributes().get("kind")

        def _set_kind(state: PuzzleState, kind: str) -> None:
            node = self._states_to_nodes.get(state.get_long_identifier())
            if node is None:
                _ensure_node(state, state.get_parent(), kind)
                return
            node.get_attributes()["kind"] = kind

        def on_discover(
            augmented_states: list[dict],
            parent_state: Optional[PuzzleState],
            explored_nodes: Optional[list[PuzzleState]] = None,
        ) -> None:
            # IDS restarts search at root by calling on_discover([root], None, None)
            # after increasing max depth.
            if parent_state is None and self.search_tree.get_root_node() is not None:
                if len(augmented_states) == 1 and augmented_states[0].get("depth", 0) == 0:
                    _clear_tree()

            # Mark parent as explored and assign expansion order the first time it is expanded.
            if parent_state is not None:
                if parent_state.get_expansion_order() == 0:
                    parent_state.set_expansion_order(self._expansion_order)
                    self._expansion_order += 1
                _ensure_node(parent_state, parent_state.get_parent(), "explored")

            # Add/update discovered successors.
            goal_state: Optional[PuzzleState] = None
            for a in augmented_states:
                state: PuzzleState = a["originalState"]
                kind = a.get("kind", "normal")
                _ensure_node(state, parent_state, kind)
                if kind == "goal":
                    goal_state = state
                elif kind == "repeat":
                    state.set_heuristic_value(None)

            # Mark any explored duplicates from informed search.
            if explored_nodes:
                for s in explored_nodes:
                    _set_kind(s, "explored")

            # Highlight goal path and set completion.
            if goal_state is not None:
                self.goal_state = goal_state
                ancestor = goal_state.get_parent()
                while ancestor is not None:
                    _set_kind(ancestor, "goal_path")
                    ancestor = ancestor.get_parent()

                if goal_state.get_expansion_order() == 0:
                    goal_state.set_expansion_order(self._expansion_order)
                    self._expansion_order += 1

                self.state = "complete"

            # Update stats.
            if self.algorithm is not None:
                self.statistics = list(self.algorithm.get_statistics())

            # Update "next" highlight.
            next_state = self.algorithm.peek() if self.algorithm is not None else None
            if next_state is not None:
                next_id = next_state.get_long_identifier()
                if self._last_next_state_id is not None and self._last_next_state_id != next_id:
                    prev_node = self._states_to_nodes.get(self._last_next_state_id)
                    if prev_node is not None and prev_node.get_attributes().get("kind") == "next":
                        prev_node.get_attributes()["kind"] = "normal"

                # Don't override culled/goal/goal_path/explored.
                current_kind = _get_kind(next_state)
                if current_kind not in {"culled", "goal", "goal_path", "explored"}:
                    _set_kind(next_state, "next")
                self._last_next_state_id = next_id

        # Reset expansion order on initial state (matches JS)
        initial_state.set_expansion_order(0)

        # Seed the tree with the root immediately so the GUI mirrors the web app.
        # The algorithms may still call on_discover() during construction, so we
        # separately apply the initial "next" highlight after algorithm setup.
        root_id = initial_state.get_long_identifier()
        root_node = SearchTreeNode(None, initial_state, {"kind": "normal"})
        self.search_tree.set_root_node(root_node)
        self._states_to_nodes = {root_id: root_node}
        self._last_next_state_id = root_id

        if alg_key == "bfs":
            self.algorithm = BreadthFirstSearch(
                initial_state=initial_state,
                is_goal_state=is_goal_state,
                on_discover=on_discover,
            )
        elif alg_key == "dfs":
            self.algorithm = DepthFirstSearch(
                initial_state=initial_state,
                is_goal_state=is_goal_state,
                on_discover=on_discover,
            )
        elif alg_key == "ids":
            self.algorithm = IterativeDeepeningSearch(
                initial_state=initial_state,
                is_goal_state=is_goal_state,
                on_discover=on_discover,
                on_reset_expansion_order=on_reset_expansion_order,
            )
        elif alg_key == "greedy":
            self.algorithm = GreedySearch(
                initial_state=initial_state,
                is_goal_state=is_goal_state,
                on_discover=on_discover,
                heuristic_function=heuristic_function,
            )
        elif alg_key == "astar":
            self.algorithm = AStarSearch(
                initial_state=initial_state,
                is_goal_state=is_goal_state,
                on_discover=on_discover,
                heuristic_function=heuristic_function,
            )
        else:
            raise ValueError(f"Unknown algorithm: {alg_key}")

        # Apply initial "next" highlight (matches the web view even before stepping).
        next_state = self.algorithm.peek()
        if next_state is not None:
            _set_kind(next_state, "next")
            self._last_next_state_id = next_state.get_long_identifier()

        self.statistics = self.algorithm.get_statistics()
        self.state = "complete" if self.algorithm.was_goal_found() else "running"
        return self

    def next(self) -> "ApplicationState":
        if self.algorithm is None:
            raise RuntimeError("No algorithm has been started. Call start() first.")
        if not self.is_running():
            return self

        done = self.algorithm.iterate()
        self.statistics = self.algorithm.get_statistics()

        if done or self.algorithm.was_goal_found():
            self.state = "complete"
        return self

    def run_to_completion(self, max_steps: Optional[int] = None) -> "ApplicationState":
        steps = 0
        while self.is_running():
            self.next()
            steps += 1
            if max_steps is not None and steps >= max_steps:
                break
        return self
