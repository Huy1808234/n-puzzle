from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass
from typing import Callable, Optional

from .search_tree import SearchTreeNode
from .puzzle_state import PuzzleState


_NODE_COLORS = {
    "culled": "#f0f",  # purple
    "explored": "#999",  # grey
    "goal": "#0f0",  # green
    "goal_path": "#fdbe00",  # gold
    "next": "#f00",  # red
    "normal": "#00f",  # blue
    "repeat": "#999",  # grey
}

# Public alias for building UI legends.
NODE_COLORS = _NODE_COLORS


@dataclass
class _LayoutBox:
    x: float
    y: float


@dataclass
class _TidyAttrs:
    ancestor: Optional[SearchTreeNode] = None
    prelim: float = 0.0
    modifier: float = 0.0
    change: float = 0.0
    shift: float = 0.0
    thread: Optional[SearchTreeNode] = None
    number: Optional[int] = None


class _WebTreeLayout:
    """A port of the web TreeLayout (Reingold–Tilford tidy tree).

    This produces much more compact layouts than the naive leaf-index layout,
    and matches the web app's spacing rules closely.
    """

    def __init__(
        self,
        *,
        node_width: int,
        node_height: int,
        level_separation: int = 40,
        sibling_separation: int = 10,
        subtree_separation: int = 25,
    ) -> None:
        self.node_width = int(node_width)
        self.node_height = int(node_height)
        self.level_separation = int(level_separation)
        self.sibling_separation = int(sibling_separation)
        self.subtree_separation = int(subtree_separation)

        self._attrs: dict[SearchTreeNode, _TidyAttrs] = {}
        self._coords: dict[SearchTreeNode, _LayoutBox] = {}

    def position(
        self,
        root: Optional[SearchTreeNode],
        *,
        children_fn: Callable[[SearchTreeNode], list[SearchTreeNode]],
    ) -> dict[SearchTreeNode, _LayoutBox]:
        self._attrs = {}
        self._coords = {}
        if root is None:
            return {}

        self._children_fn = children_fn
        self._first_walk(root, left_sibling=None)
        # Shift the whole tree so the root ends up at x=0 (matches web).
        self._second_walk(root, m=-self._get(root).prelim, level=0, level_start=0)
        return self._coords

    def _get(self, node: SearchTreeNode) -> _TidyAttrs:
        attr = self._attrs.get(node)
        if attr is None:
            attr = _TidyAttrs()
            self._attrs[node] = attr
        return attr

    def _get_number(self, node: SearchTreeNode) -> int:
        attr = self._get(node)
        if attr.number is not None:
            return attr.number
        parent = node.get_parent()
        if parent is None:
            attr.number = 0
            return 0
        attr.number = max(0, parent.get_index_of_child(node))
        return attr.number

    def _calculate_distance(self, a: SearchTreeNode, b: SearchTreeNode) -> float:
        if a.get_parent() == b.get_parent():
            return float(self.node_width + self.sibling_separation)
        return float(self.node_width + self.subtree_separation)

    def _next_left(self, v: SearchTreeNode) -> Optional[SearchTreeNode]:
        children = self._children_fn(v)
        if not children:
            return self._get(v).thread
        return children[0]

    def _next_right(self, v: SearchTreeNode) -> Optional[SearchTreeNode]:
        children = self._children_fn(v)
        if not children:
            return self._get(v).thread
        return children[-1]

    def _ancestor(
        self,
        node: SearchTreeNode,
        right_neighbour: SearchTreeNode,
        default_ancestor: SearchTreeNode,
    ) -> SearchTreeNode:
        anc = self._get(node).ancestor
        parent = right_neighbour.get_parent()
        if anc is not None and parent is not None and parent.get_index_of_child(anc) > -1:
            return anc
        return default_ancestor

    def _move_subtree(
        self,
        w_minus: SearchTreeNode,
        w_plus: SearchTreeNode,
        parent: SearchTreeNode,
        shift: float,
    ) -> None:
        subtrees = self._get_number(w_plus) - self._get_number(w_minus)
        if subtrees <= 0:
            return

        w_plus_attr = self._get(w_plus)
        w_minus_attr = self._get(w_minus)

        w_plus_attr.change -= shift / subtrees
        w_plus_attr.shift += shift
        w_minus_attr.change += shift / subtrees
        w_plus_attr.prelim += shift
        w_plus_attr.modifier += shift

    def _execute_shifts(self, node: SearchTreeNode) -> None:
        shift = 0.0
        change = 0.0
        children = self._children_fn(node)
        for child in reversed(children):
            child_attr = self._get(child)
            change += child_attr.change
            child_attr.prelim += shift
            child_attr.modifier += shift
            shift += child_attr.shift + change

    def _apportion(
        self,
        node: SearchTreeNode,
        default_ancestor: SearchTreeNode,
        left_sibling: Optional[SearchTreeNode],
        parent_of_node: SearchTreeNode,
    ) -> SearchTreeNode:
        if left_sibling is None:
            return default_ancestor

        v_o_plus = node
        v_i_plus = node
        v_i_minus = left_sibling
        parent_children = self._children_fn(parent_of_node)
        v_o_minus = parent_children[0] if parent_children else parent_of_node

        s_i_plus = self._get(v_i_plus).modifier
        s_o_plus = self._get(v_o_plus).modifier
        s_i_minus = self._get(v_i_minus).modifier
        s_o_minus = self._get(v_o_minus).modifier

        next_right_v_i_minus = self._next_right(v_i_minus)
        next_left_v_i_plus = self._next_left(v_i_plus)

        while next_right_v_i_minus is not None and next_left_v_i_plus is not None:
            v_i_minus = next_right_v_i_minus
            v_i_plus = next_left_v_i_plus
            v_o_minus = self._next_left(v_o_minus) or v_o_minus
            v_o_plus = self._next_right(v_o_plus) or v_o_plus
            self._get(v_o_plus).ancestor = node

            shift = (
                (self._get(v_i_minus).prelim + s_i_minus)
                - (self._get(v_i_plus).prelim + s_i_plus)
                + self._calculate_distance(v_i_minus, v_i_plus)
            )

            if shift > 0:
                self._move_subtree(
                    self._ancestor(v_i_minus, node, default_ancestor),
                    node,
                    parent_of_node,
                    shift,
                )
                s_i_plus += shift
                s_o_plus += shift

            s_i_minus += self._get(v_i_minus).modifier
            s_i_plus += self._get(v_i_plus).modifier
            s_o_minus += self._get(v_o_minus).modifier
            s_o_plus += self._get(v_o_plus).modifier

            next_right_v_i_minus = self._next_right(v_i_minus)
            next_left_v_i_plus = self._next_left(v_i_plus)

        if next_right_v_i_minus is not None and self._next_right(v_o_plus) is None:
            self._get(v_o_plus).thread = next_right_v_i_minus
            self._get(v_o_plus).modifier += s_i_minus - s_o_plus

        if next_left_v_i_plus is not None and self._next_left(v_o_minus) is None:
            self._get(v_o_minus).thread = next_left_v_i_plus
            self._get(v_o_minus).modifier += s_i_plus - s_o_minus
            default_ancestor = node

        return default_ancestor

    def _first_walk(self, node: SearchTreeNode, *, left_sibling: Optional[SearchTreeNode]) -> None:
        children = self._children_fn(node)
        if not children:
            if left_sibling is not None:
                self._get(node).prelim = self._get(left_sibling).prelim + self._calculate_distance(node, left_sibling)
            else:
                self._get(node).prelim = 0.0
            return

        first_child = children[0]
        last_child = children[-1]
        default_ancestor = first_child
        previous_child: Optional[SearchTreeNode] = None

        for child in children:
            self._first_walk(child, left_sibling=previous_child)
            default_ancestor = self._apportion(child, default_ancestor, previous_child, node)
            previous_child = child

        self._execute_shifts(node)

        mid_point = (self._get(first_child).prelim + self._get(last_child).prelim) / 2.0

        if left_sibling is not None:
            prelim = self._get(left_sibling).prelim + self._calculate_distance(node, left_sibling)
            self._get(node).prelim = prelim
            self._get(node).modifier = prelim - mid_point
        else:
            self._get(node).prelim = mid_point

    def _second_walk(self, v: SearchTreeNode, *, m: float, level: int, level_start: float) -> None:
        x = self._get(v).prelim + m
        y = level_start + level * (self.node_height + self.level_separation)
        self._coords[v] = _LayoutBox(x=float(x), y=float(y))

        children = self._children_fn(v)
        if not children:
            return

        next_m = m + self._get(v).modifier
        for child in children:
            self._second_walk(child, m=next_m, level=level + 1, level_start=level_start)


class TreeCanvas(ttk.Frame):
    def __init__(self, master: tk.Widget) -> None:
        super().__init__(master)

        self.canvas = tk.Canvas(self, background="white", highlightthickness=0)
        # Use classic Tk scrollbars for clearer, always-visible scroll UI on Windows.
        # Some ttk themes (e.g. vista) render a very subtle trough which looks
        # like the bar is missing or floating.
        self.vbar = tk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            width=16,
            troughcolor="#e6e6e6",
            background="#cfcfcf",
            activebackground="#bdbdbd",
        )
        self.hbar = tk.Scrollbar(
            self,
            orient="horizontal",
            command=self.canvas.xview,
            width=16,
            troughcolor="#e6e6e6",
            background="#cfcfcf",
            activebackground="#bdbdbd",
        )
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")
        self.hbar.grid(row=1, column=0, sticky="ew")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._node_min_w = 110
        self._node_min_h = 110
        self._layout = _WebTreeLayout(node_width=self._node_min_w, node_height=self._node_min_h)

        self._auto_focus = True
        self._last_focus_state_id: Optional[str] = None
        self._user_has_navigated = False

        # Panning state: a click alone should not count as user navigation.
        self._panning_armed = False

        # Pan/scroll helpers (web-like navigation)
        self._drag_panning = True
        self._bind_navigation()

        # Performance knobs (defaults are intentionally conservative)
        self._max_nodes = 450
        self._detail_depth = 2
        self._always_detailed_kinds = {"next", "goal", "goal_path"}
        # Nodes that should always be visible when present.
        self._pinned_kinds = {"next", "goal", "goal_path"}

    def _bind_navigation(self) -> None:
        # Click-drag to pan.
        def on_press(e: tk.Event) -> str:
            if not self._drag_panning:
                return "break"
            self._panning_armed = True
            self.canvas.scan_mark(e.x, e.y)
            return "break"

        def on_release(_: tk.Event) -> str:
            self._panning_armed = False
            return "break"

        def on_drag(e: tk.Event) -> str:
            if not self._drag_panning:
                return "break"
            if self._panning_armed:
                self._user_has_navigated = True
            # gain=1 gives a natural feel.
            self.canvas.scan_dragto(e.x, e.y, gain=1)
            return "break"

        # Mouse wheel scrolling (Windows). Shift+wheel scrolls horizontally.
        def on_wheel(e: tk.Event) -> str:
            try:
                delta = int(getattr(e, "delta", 0))
            except Exception:
                delta = 0
            if delta == 0:
                return "break"
            self._user_has_navigated = True
            steps = -1 if delta > 0 else 1

            # Tk uses bitmask in event.state; shift is typically 0x0001.
            is_shift = bool(getattr(e, "state", 0) & 0x0001)
            if is_shift:
                self.canvas.xview_scroll(steps, "units")
            else:
                self.canvas.yview_scroll(steps, "units")
            return "break"

        self.canvas.bind("<ButtonPress-1>", on_press)
        self.canvas.bind("<B1-Motion>", on_drag)
        self.canvas.bind("<ButtonRelease-1>", on_release)
        self.canvas.bind("<MouseWheel>", on_wheel)

        # Optional: middle-button pan for users who prefer it.
        self.canvas.bind("<ButtonPress-2>", on_press)
        self.canvas.bind("<B2-Motion>", on_drag)
        self.canvas.bind("<ButtonRelease-2>", on_release)

    def set_auto_focus(self, enabled: bool) -> None:
        self._auto_focus = bool(enabled)
        # If the user turns auto-focus back on, allow the next redraw to re-center.
        if self._auto_focus:
            self._user_has_navigated = False
            self._last_focus_state_id = None

    def set_render_limits(self, *, max_nodes: int, detail_depth: int) -> None:
        self._max_nodes = int(max_nodes)
        self._detail_depth = int(detail_depth)

        self._stats_frame = ttk.Frame(self)
        self._stats_frame.place(x=12, y=12)
        self._stats_label = ttk.Label(self._stats_frame, text="", justify="left", background="#fafafa")
        self._stats_label.grid(row=0, column=0, padx=8, pady=6)

    def set_stats_text(self, text: str) -> None:
        self._stats_label.configure(text=text)

    def redraw(self, root: Optional[SearchTreeNode]) -> None:
        self.canvas.delete("all")
        allowed = self._collect_nodes(root)

        def children_fn(node: SearchTreeNode):
            return [c for c in node.get_children() if c in allowed]

        coords = self._layout.position(root, children_fn=children_fn)
        if root is None:
            self.canvas.configure(scrollregion=(0, 0, 1, 1))
            return

        # Shift/layout similar to the web view: keep a top margin and
        # center horizontally when the tree is narrower than the viewport.
        self.update_idletasks()
        vw = max(1, self.canvas.winfo_width())

        min_x = min(b.x for b in coords.values())
        max_x = max(b.x for b in coords.values()) + self._node_min_w
        min_y = min(b.y for b in coords.values())
        max_y = max(b.y for b in coords.values()) + self._node_min_h
        bounding_w = max(1.0, max_x - min_x)

        margin_left = 40
        margin_top = 30
        x_offset = max((vw - bounding_w) / 2.0, float(margin_left)) - min_x
        y_offset = float(margin_top) - min_y

        def to_px(box: _LayoutBox) -> tuple[int, int]:
            return (int(box.x + x_offset), int(box.y + y_offset))

        # Precompute node rectangles (x, y, w, h)
        rects: dict[SearchTreeNode, tuple[int, int, int, int]] = {}
        focus_node: Optional[SearchTreeNode] = None
        for node, box in coords.items():
            state = node.get_state()
            if state is None:
                continue
            x, y = to_px(box)
            w, h = self._measure_node(state, detailed=self._is_detailed(node))
            rects[node] = (x, y, w, h)

            if focus_node is None and (node.get_attributes() or {}).get("kind") == "next":
                focus_node = node

        if focus_node is None:
            focus_node = root

        # Lines first
        for node in rects.keys():
            parent = node.get_parent()
            if parent is None or parent not in rects:
                continue
            px, py, pw, ph = rects[parent]
            cx, cy, cw, ch = rects[node]
            self.canvas.create_line(
                px + pw // 2,
                py + ph,
                cx + cw // 2,
                cy,
                fill="#000",
            )

        # Nodes
        for node, (x, y, w, h) in rects.items():
            state = node.get_state()
            if state is None:
                continue
            kind = node.get_attributes().get("kind", "normal")
            color = _NODE_COLORS.get(kind, "#999")
            self._draw_node(state, x, y, w=w, h=h, outline=color, detailed=self._is_detailed(node))

        # Scrollregion based on actual rectangles.
        min_px = min(x for x, _, _, _ in rects.values())
        min_py = min(y for _, y, _, _ in rects.values())
        max_px = max(x + w for x, _, w, _ in rects.values())
        max_py = max(y + h for _, y, _, h in rects.values())
        margin = 120
        self.canvas.configure(scrollregion=(min_px - margin, min_py - margin, max_px + margin, max_py + margin))

        # Auto focus the view on the next node (or root).
        if self._auto_focus and (not self._user_has_navigated) and focus_node is not None and focus_node in rects:
            state = focus_node.get_state()
            focus_id = state.get_long_identifier() if state is not None else None
            if focus_id is not None and focus_id != self._last_focus_state_id:
                fx, fy, fw, fh = rects[focus_node]
                self._focus_rect(fx, fy, fw, fh)
                self._last_focus_state_id = focus_id

    def _collect_nodes(self, root: Optional[SearchTreeNode]) -> set[SearchTreeNode]:
        if root is None:
            return set()
        # First, pin any important nodes (goal/goal_path/next) and their ancestors.
        pinned: set[SearchTreeNode] = {root}
        goal_node: Optional[SearchTreeNode] = None

        walk: list[SearchTreeNode] = [root]
        seen: set[SearchTreeNode] = set()
        while walk:
            node = walk.pop()
            if node in seen:
                continue
            seen.add(node)

            kind = (node.get_attributes() or {}).get("kind")
            if kind in self._pinned_kinds:
                pinned.add(node)
                if kind == "goal":
                    goal_node = node

                anc = node.get_parent()
                while anc is not None:
                    pinned.add(anc)
                    anc = anc.get_parent()

            for child in node.get_children():
                walk.append(child)

        max_nodes = max(1, int(self._max_nodes))
        if len(pinned) >= max_nodes:
            # If the goal path alone exceeds the cap, keep the chain root->goal.
            if goal_node is not None:
                chain: list[SearchTreeNode] = []
                cur: Optional[SearchTreeNode] = goal_node
                while cur is not None:
                    chain.append(cur)
                    cur = cur.get_parent()
                chain.reverse()
                return set(chain[-max_nodes:])
            # Otherwise, fall back to an arbitrary subset that at least contains root.
            out: set[SearchTreeNode] = {root}
            for node in pinned:
                out.add(node)
                if len(out) >= max_nodes:
                    break
            return out

        # Then, fill the remaining budget with a depth-first walk so the rendered
        # subset forms compact subtrees rather than a wide, shallow slice.
        allowed: set[SearchTreeNode] = set(pinned)
        stack: list[SearchTreeNode] = [root]
        while stack and len(allowed) < max_nodes:
            node = stack.pop()
            if node in allowed:
                continue
            allowed.add(node)
            for child in reversed(node.get_children()):
                if len(allowed) >= max_nodes:
                    break
                stack.append(child)

        return allowed

    def _is_detailed(self, node: SearchTreeNode) -> bool:
        # When detail_depth < 0, force all rendered nodes to be detailed.
        if self._detail_depth < 0:
            return True
        kind = (node.get_attributes() or {}).get("kind", "normal")
        if kind in self._always_detailed_kinds:
            return True
        return node.get_depth() <= self._detail_depth

    def _measure_node(self, state: PuzzleState, *, detailed: bool) -> tuple[int, int]:
        if not detailed:
            return (self._node_min_w, self._node_min_h)

        n = state.get_size()
        cell = 18 if n <= 3 else 14
        pad = 6
        grid_px = n * cell
        bottom_rows = 2
        w = max(self._node_min_w, grid_px + pad * 2)
        h = max(self._node_min_h, grid_px + pad * 2 + bottom_rows * 18)
        return w, h

    def _focus_rect(self, x: int, y: int, w: int, h: int) -> None:
        # Center the viewport on the given rectangle.
        try:
            self.update_idletasks()
            vw = max(1, self.canvas.winfo_width())
            vh = max(1, self.canvas.winfo_height())
            x0, y0, x1, y1 = map(float, self.canvas.cget("scrollregion").split())
            sw = max(1.0, x1 - x0)
            sh = max(1.0, y1 - y0)

            cx = x + w / 2
            cy = y + h / 2
            left = cx - vw / 2
            top = cy - vh / 2
            fx = (left - x0) / sw
            fy = (top - y0) / sh
            self.canvas.xview_moveto(min(max(fx, 0.0), 1.0))
            self.canvas.yview_moveto(min(max(fy, 0.0), 1.0))
        except Exception:
            # If scrollregion is not ready, do nothing.
            return

    def _draw_node(
        self,
        state: PuzzleState,
        x: int,
        y: int,
        *,
        w: int,
        h: int,
        outline: str,
        detailed: bool,
    ) -> None:
        # Outer rect
        self.canvas.create_rectangle(x, y, x + w, y + h, outline=outline, width=2)

        depth = state.get_depth()
        heur = state.get_heuristic_value()
        exp = state.get_expansion_order()
        heur_txt = "" if heur is None else f"h={heur}"
        exp_txt = "" if not exp or exp <= 0 else f"#{exp}"

        if not detailed:
            # Compact node: draw a lightweight multi-line grid so nodes don't
            # look empty, while keeping the draw cost low.
            n = state.get_size()
            cell_w = 2 if n >= 4 else 1

            lines: list[str] = []
            for yy in range(n):
                row: list[str] = []
                for xx in range(n):
                    t = state.get_tile(xx, yy)
                    row.append("-".rjust(cell_w) if t == 0 else str(t).rjust(cell_w))
                lines.append(" ".join(row))

            grid_txt = "\n".join(lines)
            self.canvas.create_text(
                x + w / 2,
                y + h / 2,
                text=grid_txt,
                font=("Consolas", 9),
                justify="center",
            )

            # Keep small metadata in corners (web-like).
            self.canvas.create_text(x + 10, y + 12, anchor="w", text=f"d={depth}", font=("Segoe UI", 8))
            if heur_txt:
                self.canvas.create_text(x + w - 10, y + 12, anchor="e", text=heur_txt, font=("Segoe UI", 8))
            if exp_txt:
                self.canvas.create_text(x + w / 2, y + h - 12, text=exp_txt, font=("Segoe UI", 8, "bold"))
            return

        n = state.get_size()
        cell = 18 if n <= 3 else 14
        pad = 6
        grid_px = n * cell

        # Grid
        gx = x + pad
        gy = y + pad
        for yy in range(n):
            for xx in range(n):
                t = state.get_tile(xx, yy)
                tx0 = gx + xx * cell
                ty0 = gy + yy * cell
                self.canvas.create_rectangle(tx0, ty0, tx0 + cell, ty0 + cell, outline="#ccc")
                text = "" if t == 0 else str(t)
                self.canvas.create_text(tx0 + cell / 2, ty0 + cell / 2, text=text, font=("Segoe UI", 8))

        # Depth / heuristic row
        row_y = gy + grid_px + 8
        self.canvas.create_text(x + 10, row_y, anchor="w", text=f"d={depth}", font=("Segoe UI", 8))
        if heur_txt:
            self.canvas.create_text(x + w - 10, row_y, anchor="e", text=heur_txt, font=("Segoe UI", 8))

        # Expansion order
        if exp_txt:
            self.canvas.create_text(
                x + w / 2,
                row_y + 18,
                text=exp_txt,
                font=("Segoe UI", 8, "bold"),
            )
