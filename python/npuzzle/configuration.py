from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from .puzzle_state import PuzzleState


@dataclass
class Configuration:
    algorithm: str = "bfs"
    heuristic: Optional[str] = "euclidean"
    mode: str = "single"
    initial: PuzzleState = field(default_factory=PuzzleState)
    goal: PuzzleState = field(default_factory=PuzzleState)

    def get_algorithm(self) -> str:
        return self.algorithm

    def get_goal_state(self) -> PuzzleState:
        return self.goal

    def get_heuristic(self) -> Optional[str]:
        return self.heuristic

    def get_initial_state(self) -> PuzzleState:
        return self.initial

    def get_mode(self) -> str:
        return self.mode

    def set_algorithm(self, algorithm: str) -> "Configuration":
        self.algorithm = algorithm
        if self.get_available_algorithms()[algorithm]["usesHeuristic"]:
            if self.heuristic is None:
                self.heuristic = self.get_default_heuristic()
        else:
            self.heuristic = None
        return self

    def set_heuristic(self, heuristic: Optional[str]) -> "Configuration":
        if self.get_available_algorithms()[self.algorithm]["usesHeuristic"]:
            self.heuristic = heuristic
        else:
            self.heuristic = None
        return self

    def set_mode(self, mode: str) -> "Configuration":
        self.mode = mode
        return self

    def set_initial_state(self, state: PuzzleState) -> "Configuration":
        self.initial = state
        return self

    def set_goal_state(self, state: PuzzleState) -> "Configuration":
        self.goal = state
        return self

    @staticmethod
    def get_available_algorithms() -> dict[str, dict]:
        return {
            "bfs": {
                "name": "Breadth-first search",
                "usesHeuristic": False,
            },
            "dfs": {
                "name": "Depth-first search",
                "usesHeuristic": False,
            },
            "ids": {
                "name": "Iterative deepening search",
                "usesHeuristic": False,
            },
            "greedy": {
                "name": "Greedy search",
                "usesHeuristic": True,
            },
            "astar": {
                "name": "A* search",
                "usesHeuristic": True,
            },
        }

    @staticmethod
    def get_available_heuristics() -> dict[str, dict]:
        return {
            "euclidean": {
                "name": "Euclidean distance",
                "fnName": "calculate_euclidean_distance",
            },
            "manhattan": {
                "name": "Manhattan distance",
                "fnName": "calculate_manhattan_distance",
            },
            "tiles": {
                "name": "Tiles out-of-place",
                "fnName": "calculate_tiles_out_of_place",
            },
        }

    @staticmethod
    def get_default_algorithm() -> str:
        return "bfs"

    @staticmethod
    def get_default_heuristic() -> str:
        return "euclidean"

    @staticmethod
    def get_default_control_mode() -> str:
        return "single"
