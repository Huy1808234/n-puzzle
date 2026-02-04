from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .puzzle_state import PuzzleState


class SearchTreeNode:
    def __init__(
        self,
        parent: Optional["SearchTreeNode"] = None,
        state: Optional[PuzzleState] = None,
        attributes: Optional[dict[str, Any]] = None,
    ) -> None:
        self._children: list[SearchTreeNode] = []
        self._parent = parent
        self._state = state
        self._attributes = attributes or {}
        self._depth = 0

        if parent is not None:
            parent.get_children().append(self)
            self._depth = parent.get_depth() + 1

    def get_attributes(self) -> dict[str, Any]:
        return self._attributes

    def get_child(self, index: int) -> Optional["SearchTreeNode"]:
        if 0 <= index < len(self._children):
            return self._children[index]
        return None

    def get_child_count(self) -> int:
        return len(self._children)

    def get_children(self) -> list["SearchTreeNode"]:
        return self._children

    def get_depth(self) -> int:
        return self._depth

    def get_index_of_child(self, child: "SearchTreeNode") -> int:
        try:
            return self._children.index(child)
        except ValueError:
            return -1

    def get_left_sibling(self) -> Optional["SearchTreeNode"]:
        if self._parent is None:
            return None
        index = self._parent.get_index_of_child(self)
        if index > 0:
            return self._parent.get_child(index - 1)
        return None

    def get_parent(self) -> Optional["SearchTreeNode"]:
        return self._parent

    def get_right_sibling(self) -> Optional["SearchTreeNode"]:
        if self._parent is None:
            return None
        index = self._parent.get_index_of_child(self)
        if 0 <= index < self._parent.get_child_count() - 1:
            return self._parent.get_child(index + 1)
        return None

    def get_state(self) -> Optional[PuzzleState]:
        return self._state

    def has_left_sibling(self) -> bool:
        if self._parent is None:
            return False
        return self._parent.get_index_of_child(self) > 0

    def has_right_sibling(self) -> bool:
        if self._parent is None:
            return False
        index = self._parent.get_index_of_child(self)
        return 0 <= index < self._parent.get_child_count() - 1

    def is_leaf(self) -> bool:
        return len(self._children) == 0

    def remove_child(self, child: "SearchTreeNode") -> bool:
        idx = self.get_index_of_child(child)
        if idx == -1:
            return False
        self._children.pop(idx)
        return True


@dataclass
class SearchTree:
    root_node: Optional[SearchTreeNode] = None

    def get_root_node(self) -> Optional[SearchTreeNode]:
        return self.root_node

    def set_root_node(self, root_node: Optional[SearchTreeNode]) -> None:
        self.root_node = root_node
