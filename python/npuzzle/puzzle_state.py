from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable, Optional


class InvalidPuzzleState(ValueError):
    pass


@dataclass
class PuzzleState:
    """3x3 sliding puzzle state.

    Tile values are 0..8 where 0 is the empty tile.

    This is a direct port of `src/js/models/PuzzleState.js`.
    """

    size: int = 3
    tiles: Optional[tuple[int, ...]] = None
    parent: Optional["PuzzleState"] = None
    depth: int = 0
    expansion_order: int = 0
    heuristic_value: Optional[int] = None

    def __post_init__(self) -> None:
        if not isinstance(self.size, int) or self.size < 2:
            raise InvalidPuzzleState("Puzzle size must be an integer >= 2.")

        if self.tiles is None:
            self.tiles = tuple(list(range(1, self.size * self.size)) + [0])

        if len(self.tiles) != self.size * self.size:
            raise InvalidPuzzleState(
                f"Tile array must have a length of {self.size * self.size} for a {self.size}x{self.size} puzzle."
            )

        self._validate_tiles(self.tiles, self.size)
        if self.parent is not None:
            self.depth = self.parent.depth + 1

    @staticmethod
    def _validate_tiles(tiles: Iterable[int], size: int) -> None:
        tiles_list = list(tiles)
        expected_len = size * size
        if len(tiles_list) != expected_len:
            raise InvalidPuzzleState(f"Tile array must have a length of {expected_len}.")
        used = set()
        for t in tiles_list:
            if not isinstance(t, int) or t < 0 or t > (expected_len - 1) or t in used:
                raise InvalidPuzzleState(
                    f"Tile array must use all the values 0 through {expected_len - 1} exactly once each."
                )
            used.add(t)

    def copy_from(self, src: "PuzzleState") -> "PuzzleState":
        if isinstance(src, PuzzleState) and src.tiles is not None:
            self.size = src.size
            self.tiles = tuple(src.tiles)
            return self
        raise InvalidPuzzleState("Invalid source state")

    def generate_successors(self) -> list["PuzzleState"]:
        successors: list[PuzzleState] = []
        assert self.tiles is not None
        n = self.size
        # Find 0 position scanning x, then y (matches JS)
        for x in range(n):
            for y in range(n):
                if self.tiles[x + y * n] == 0:
                    zero = (x, y)
                    if x > 0:
                        new_state = PuzzleState(n, self.tiles, parent=self)
                        new_state.swap_tiles(zero, (x - 1, y))
                        successors.append(new_state)
                    if x < (n - 1):
                        new_state = PuzzleState(n, self.tiles, parent=self)
                        new_state.swap_tiles(zero, (x + 1, y))
                        successors.append(new_state)
                    if y > 0:
                        new_state = PuzzleState(n, self.tiles, parent=self)
                        new_state.swap_tiles(zero, (x, y - 1))
                        successors.append(new_state)
                    if y < (n - 1):
                        new_state = PuzzleState(n, self.tiles, parent=self)
                        new_state.swap_tiles(zero, (x, y + 1))
                        successors.append(new_state)
                    return successors
        raise RuntimeError("Failed to generate successors.")

    def get_size(self) -> int:
        return self.size

    def get_depth(self) -> int:
        return self.depth

    def get_expansion_order(self) -> int:
        return self.expansion_order

    def get_heuristic_value(self) -> Optional[int]:
        return self.heuristic_value

    def get_long_identifier(self) -> str:
        s = self.to_string()
        p = self.parent
        while p is not None:
            s = p.to_string() + ":" + s
            p = p.parent
        return s

    def get_blank_position(self) -> tuple[int, int]:
        assert self.tiles is not None
        n = self.size
        for x in range(n):
            for y in range(n):
                if self.tiles[x + y * n] == 0:
                    return (x, y)
        raise RuntimeError("Empty tile not found")

    def get_parent(self) -> Optional["PuzzleState"]:
        return self.parent

    def get_tile(self, x: int, y: int) -> int:
        if x < 0 or x >= self.size or y < 0 or y >= self.size:
            raise IndexError("Tile position is out of bounds.")
        assert self.tiles is not None
        return self.tiles[x + y * self.size]

    def is_equal_to(self, other: object) -> bool:
        return isinstance(other, PuzzleState) and other.to_string() == self.to_string()

    def set_expansion_order(self, value: int) -> None:
        self.expansion_order = int(value)

    def set_heuristic_value(self, value: Optional[int]) -> None:
        self.heuristic_value = None if value is None else int(value)

    def set_tile(self, x: int, y: int, tile: int) -> "PuzzleState":
        if x < 0 or x >= self.size or y < 0 or y >= self.size:
            raise IndexError("Tile position is out of bounds.")
        max_tile = self.size * self.size - 1
        if tile < 0 or tile > max_tile:
            raise ValueError("Tile value is out of bounds.")

        assert self.tiles is not None

        idx = x + y * self.size
        current = self.tiles[idx]
        if current == tile:
            return self

        tiles = list(self.tiles)
        # Find where the tile value currently is, swap it with current.
        for dy in range(self.size):
            for dx in range(self.size):
                other_idx = dx + dy * self.size
                if tiles[other_idx] == tile:
                    tiles[other_idx] = current
                    tiles[idx] = tile
                    self.tiles = tuple(tiles)
                    return self

        raise RuntimeError(f"Failed to set tile at ({x},{y}) to {tile}")

    def set_tiles(self, tiles: Iterable[int]) -> "PuzzleState":
        tiles_list = list(tiles)
        if len(tiles_list) == 0:
            raise InvalidPuzzleState("Tile array must not be empty")

        # Infer N from length if possible.
        root = int(math.isqrt(len(tiles_list)))
        if root * root != len(tiles_list):
            raise InvalidPuzzleState("Tile array length must be a perfect square.")
        self.size = root
        self._validate_tiles(tiles_list, self.size)
        self.tiles = tuple(tiles_list)
        return self

    def swap_tiles(self, a: tuple[int, int], b: tuple[int, int]) -> "PuzzleState":
        ax, ay = a
        bx, by = b
        if ax < 0 or ax >= self.size or ay < 0 or ay >= self.size:
            raise IndexError("Tile position for first tile is out of bounds.")
        if bx < 0 or bx >= self.size or by < 0 or by >= self.size:
            raise IndexError("Tile position for second tile is out of bounds.")

        assert self.tiles is not None

        tiles = list(self.tiles)
        a_idx = ax + ay * self.size
        b_idx = bx + by * self.size
        tiles[a_idx], tiles[b_idx] = tiles[b_idx], tiles[a_idx]
        self.tiles = tuple(tiles)
        return self

    def to_string(self) -> str:
        # Match JS Array.toString() output
        assert self.tiles is not None
        return ",".join(str(t) for t in self.tiles)

    def __str__(self) -> str:
        return self.to_string()

    def __hash__(self) -> int:
        return hash(self.tiles)

    # --- Heuristics (static) ---

    @staticmethod
    def calculate_euclidean_distance(a: "PuzzleState", b: "PuzzleState") -> int:
        if a.size != b.size:
            raise InvalidPuzzleState("Cannot compare heuristic between puzzles of different sizes")
        distance = 0
        n = a.size
        for y in range(n):
            for x in range(n):
                target = a.get_tile(x, y)
                found = False
                for dy in range(n):
                    for dx in range(n):
                        if target == b.get_tile(dx, dy):
                            h = abs(dx - x)
                            v = abs(dy - y)
                            distance += int(math.floor(math.sqrt(v * v + h * h)))
                            found = True
                            break
                    if found:
                        break
        return distance

    @staticmethod
    def calculate_manhattan_distance(a: "PuzzleState", b: "PuzzleState") -> int:
        if a.size != b.size:
            raise InvalidPuzzleState("Cannot compare heuristic between puzzles of different sizes")
        distance = 0
        n = a.size
        for y in range(n):
            for x in range(n):
                tile = a.get_tile(x, y)
                if tile != 0:
                    found = False
                    for dy in range(n):
                        for dx in range(n):
                            if tile == b.get_tile(dx, dy):
                                distance += abs(dx - x) + abs(dy - y)
                                found = True
                                break
                        if found:
                            break
        return distance

    @staticmethod
    def calculate_tiles_out_of_place(a: "PuzzleState", b: "PuzzleState") -> int:
        if a.size != b.size:
            raise InvalidPuzzleState("Cannot compare heuristic between puzzles of different sizes")
        tiles_out = 0
        n = a.size
        for y in range(n):
            for x in range(n):
                tile = a.get_tile(x, y)
                if tile != 0 and tile != b.get_tile(x, y):
                    tiles_out += 1
        return tiles_out
