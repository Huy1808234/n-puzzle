from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

from .application_state import ApplicationState
from .puzzle_state import PuzzleState
from .configuration import Configuration
from .tree_canvas import TreeCanvas


ALGORITHMS = {
    "bfs": ("Breadth-first search", False),
    "dfs": ("Depth-first search", False),
    "ids": ("Iterative deepening DFS", False),
    "greedy": ("Greedy search", True),
    "astar": ("A* search", True),
}

HEURISTICS: dict[str, str] = {
    "euclidean": "Euclidean distance",
    "manhattan": "Manhattan distance",
    "tiles": "Tiles out-of-place",
}


class BoardWidget(ttk.Frame):
    def __init__(
        self,
        master: tk.Widget,
        *,
        title: str,
        state: Optional[PuzzleState],
        editable: bool,
        size: int,
    ) -> None:
        super().__init__(master)
        self.state: Optional[PuzzleState] = None
        self.editable = editable
        self.size = int(size)

        self._title = ttk.Label(self, text=title, font=("Segoe UI", 10, "bold"))
        self._title.grid(row=0, column=0, columnspan=self.size, pady=(0, 6))

        self._grid = ttk.Frame(self)
        self._grid.grid(row=1, column=0, sticky="nsew")

        self._buttons: list[ttk.Button] = []
        self._build_grid(self.size)
        self.set_state(state)

    def _build_grid(self, size: int) -> None:
        for child in list(self._grid.winfo_children()):
            child.destroy()
        self._buttons = []

        # Slightly narrower tiles for 4x4.
        width = 6 if size <= 3 else 4

        for y in range(size):
            for x in range(size):
                btn = ttk.Button(self._grid, text="", width=width)
                btn.grid(row=y, column=x, padx=3, pady=3, sticky="nsew")
                if self.editable:
                    btn.configure(command=lambda x=x, y=y: self._edit_cell(x, y))
                self._buttons.append(btn)

        for i in range(size):
            self._grid.grid_columnconfigure(i, weight=1)
            self._grid.grid_rowconfigure(i, weight=1)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

    def set_size(self, size: int) -> None:
        size = int(size)
        if size == self.size:
            return
        self.size = size
        self._title.configure(font=("Segoe UI", 10, "bold"))
        self._title.grid_configure(columnspan=self.size)
        self._build_grid(self.size)
        self.refresh()

    def refresh(self) -> None:
        if self.state is None:
            for btn in self._buttons:
                btn.configure(text="")
            return

        # Defensive: if something changed the underlying PuzzleState size,
        # keep the widget grid consistent.
        if self.state.get_size() != self.size:
            self.set_size(self.state.get_size())

        for y in range(self.size):
            for x in range(self.size):
                t = self.state.get_tile(x, y)
                text = "-" if t == 0 else str(t)
                self._buttons[x + y * self.size].configure(text=text)

    def set_state(self, state: Optional[PuzzleState]) -> None:
        if state is not None and state.get_size() != self.size:
            self.set_size(state.get_size())
        self.state = state
        self.refresh()

    def _edit_cell(self, x: int, y: int) -> None:
        if not self.editable:
            return
        if self.state is None:
            return

        dlg = tk.Toplevel(self)
        dlg.title("Set tile")
        dlg.resizable(False, False)

        ttk.Label(dlg, text=f"Set tile at ({x},{y}) to:").grid(row=0, column=0, padx=10, pady=(10, 5), sticky="w")

        current = self.state.get_tile(x, y)
        var = tk.StringVar(value=str(current))
        values = [str(i) for i in range(0, self.size * self.size)]
        cb = ttk.Combobox(dlg, textvariable=var, values=values, state="readonly", width=5)
        cb.grid(row=1, column=0, padx=10, pady=5, sticky="w")

        def apply() -> None:
            try:
                tile = int(var.get())
                self.state.set_tile(x, y, tile)
                # Use set_state to re-sync size if needed.
                self.set_state(self.state)
                dlg.destroy()
            except Exception as e:
                messagebox.showerror("Invalid", str(e))

        btns = ttk.Frame(dlg)
        btns.grid(row=2, column=0, padx=10, pady=(5, 10), sticky="e")
        ttk.Button(btns, text="OK", command=apply).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(btns, text="Cancel", command=dlg.destroy).grid(row=0, column=1)

        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        cb.focus_set()


class NpuzzleGui(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master)
        self.master = master

        self.cfg = Configuration()
        self.app_state: Optional[ApplicationState] = None
        self._running = False

        self.size_var = tk.IntVar(value=3)
        self.render_limit_var = tk.IntVar(value=450)
        self.auto_focus_var = tk.BooleanVar(value=True)

        self.initial_state = PuzzleState(size=self.size_var.get())
        self.goal_state = PuzzleState(size=self.size_var.get())

        # Two-column layout: left controls + right tree canvas (web-like)
        left = ttk.Frame(self)
        right = ttk.Frame(self)

        self.initial_board = BoardWidget(left, title="Initial", state=self.initial_state, editable=True, size=self.size_var.get())
        self.goal_board = BoardWidget(left, title="Goal", state=self.goal_state, editable=True, size=self.size_var.get())

        # Control panel
        control = ttk.LabelFrame(left, text="Controls")

        self.alg_var = tk.StringVar(value="astar")
        self.heur_var = tk.StringVar(value="manhattan")

        ttk.Label(control, text="Size").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 2))
        size_combo = ttk.Combobox(
            control,
            textvariable=self.size_var,
            values=[2, 3, 4],
            state="readonly",
            width=12,
        )
        size_combo.grid(row=1, column=0, sticky="w", padx=8, pady=(0, 8))
        size_combo.bind("<<ComboboxSelected>>", lambda e: self._on_size_change())

        ttk.Label(control, text="Algorithm").grid(row=2, column=0, sticky="w", padx=8, pady=(8, 2))
        alg_combo = ttk.Combobox(
            control,
            textvariable=self.alg_var,
            values=list(ALGORITHMS.keys()),
            state="readonly",
            width=12,
        )
        alg_combo.grid(row=3, column=0, sticky="w", padx=8, pady=(0, 8))
        alg_combo.bind("<<ComboboxSelected>>", lambda e: self._sync_heuristic_enabled())

        ttk.Label(control, text="Heuristic").grid(row=2, column=1, sticky="w", padx=8, pady=(8, 2))
        self.heur_combo = ttk.Combobox(
            control,
            textvariable=self.heur_var,
            values=list(HEURISTICS.keys()),
            state="readonly",
            width=12,
        )
        self.heur_combo.grid(row=3, column=1, sticky="w", padx=8, pady=(0, 8))

        ttk.Label(control, text="Render limit").grid(row=4, column=0, sticky="w", padx=8, pady=(2, 2))
        render_combo = ttk.Combobox(
            control,
            textvariable=self.render_limit_var,
            values=[200, 450, 1000],
            state="readonly",
            width=12,
        )
        render_combo.grid(row=5, column=0, sticky="w", padx=8, pady=(0, 8))
        render_combo.bind("<<ComboboxSelected>>", lambda e: self._on_render_limit_change())

        auto_focus_cb = ttk.Checkbutton(
            control,
            text="Auto focus",
            variable=self.auto_focus_var,
            command=self._on_auto_focus_change,
        )
        auto_focus_cb.grid(row=5, column=1, sticky="w", padx=8, pady=(0, 8))

        self.start_btn = ttk.Button(control, text="Start", command=self.on_start)
        self.step_btn = ttk.Button(control, text="Step", command=self.on_step, state="disabled")
        self.run_btn = ttk.Button(control, text="Run", command=self.on_run, state="disabled")
        self.pause_btn = ttk.Button(control, text="Pause", command=self.on_pause, state="disabled")
        self.reset_btn = ttk.Button(control, text="Reset", command=self.on_reset)

        self.start_btn.grid(row=6, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.step_btn.grid(row=6, column=1, sticky="ew", padx=8, pady=(0, 6))
        self.run_btn.grid(row=7, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.pause_btn.grid(row=7, column=1, sticky="ew", padx=8, pady=(0, 6))
        self.reset_btn.grid(row=8, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))

        tf = ttk.LabelFrame(left, text="Transition Function")
        ttk.Label(
            tf,
            text="Move empty tile (0): U / D / L / R\nSwap with adjacent tile (in-bounds).",
            justify="left",
        ).grid(row=0, column=0, padx=8, pady=8, sticky="w")

        # Stats (must be in the left panel; otherwise fullscreen/resizes can break layout)
        stats = ttk.LabelFrame(left, text="Stats")
        self._stats_tabs = ttk.Notebook(stats)

        stats_tab = ttk.Frame(self._stats_tabs)
        solution_tab = ttk.Frame(self._stats_tabs)
        self._stats_tabs.add(stats_tab, text="Stats")
        self._stats_tabs.add(solution_tab, text="Solution")
        self._stats_tabs.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")

        self.stats_text = tk.Text(stats_tab, height=6, width=28)
        self.stats_text.configure(state="disabled")
        self.stats_text.grid(row=0, column=0, sticky="nsew")

        self.solution_text = tk.Text(solution_tab, height=6, width=28)
        self.solution_text.configure(state="disabled")
        self.solution_text.grid(row=0, column=0, sticky="nsew")

        stats.grid_columnconfigure(0, weight=1)
        stats.grid_rowconfigure(0, weight=1)
        stats_tab.grid_columnconfigure(0, weight=1)
        stats_tab.grid_rowconfigure(0, weight=1)
        solution_tab.grid_columnconfigure(0, weight=1)
        solution_tab.grid_rowconfigure(0, weight=1)

        self.tree_canvas = TreeCanvas(right)
        # Render all nodes in detailed mode (web-like). Use Render limit to control performance.
        self.tree_canvas.set_render_limits(max_nodes=int(self.render_limit_var.get()), detail_depth=-1)
        self.tree_canvas.set_auto_focus(bool(self.auto_focus_var.get()))

        # Layout (left)
        self.initial_board.grid(row=0, column=0, padx=10, pady=(10, 8), sticky="n")
        self.goal_board.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="n")
        control.grid(row=2, column=0, padx=10, pady=(0, 8), sticky="ew")
        stats.grid(row=3, column=0, padx=10, pady=(0, 8), sticky="nsew")
        tf.grid(row=4, column=0, padx=10, pady=(0, 10), sticky="ew")

        left.grid_rowconfigure(3, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Layout (right)
        self.tree_canvas.grid(row=0, column=0, sticky="nsew")
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        left.grid(row=0, column=0, sticky="ns")
        right.grid(row=0, column=1, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._sync_heuristic_enabled()
        self._render_stats([])
        self._render_solution(None)
        self._render_tree()

    def _on_auto_focus_change(self) -> None:
        try:
            self.tree_canvas.set_auto_focus(bool(self.auto_focus_var.get()))
            self._render_tree()
        except Exception as e:
            messagebox.showerror("Auto focus", str(e))

    def _on_render_limit_change(self) -> None:
        try:
            self.tree_canvas.set_render_limits(max_nodes=int(self.render_limit_var.get()), detail_depth=-1)
            self._render_tree()
        except Exception as e:
            messagebox.showerror("Render limit", str(e))

    def _on_size_change(self) -> None:
        if self._running:
            messagebox.showwarning("Running", "Pause or Reset before changing size.")
            return
        self.on_reset()

        size = int(self.size_var.get())
        self.initial_state = PuzzleState(size=size)
        self.goal_state = PuzzleState(size=size)

        self.initial_board.set_size(size)
        self.goal_board.set_size(size)

        self.initial_board.set_state(self.initial_state)
        self.goal_board.set_state(self.goal_state)
        self._render_tree()

    def _sync_heuristic_enabled(self) -> None:
        uses = ALGORITHMS[self.alg_var.get()][1]
        self.heur_combo.configure(state="readonly" if uses else "disabled")

    def _render_stats(self, stats: list[dict]) -> None:
        self.stats_text.configure(state="normal")
        self.stats_text.delete("1.0", "end")
        for s in stats:
            self.stats_text.insert("end", f"{s['name']}: {s['value']}\n")
        self.stats_text.configure(state="disabled")

    def _render_solution(self, goal_state: Optional[PuzzleState]) -> None:
        self.solution_text.configure(state="normal")
        self.solution_text.delete("1.0", "end")

        if goal_state is None:
            self.solution_text.insert("end", "No solution yet.\n")
            self.solution_text.configure(state="disabled")
            return

        # Reconstruct path via parent pointers.
        states: list[PuzzleState] = []
        s: Optional[PuzzleState] = goal_state
        while s is not None:
            states.append(s)
            s = s.get_parent()
        states.reverse()

        moves: list[str] = []
        for i in range(1, len(states)):
            p = states[i - 1]
            c = states[i]
            px, py = p.get_blank_position()
            cx, cy = c.get_blank_position()
            dx = cx - px
            dy = cy - py
            if dx == -1 and dy == 0:
                moves.append("L")
            elif dx == 1 and dy == 0:
                moves.append("R")
            elif dx == 0 and dy == -1:
                moves.append("U")
            elif dx == 0 and dy == 1:
                moves.append("D")
            else:
                moves.append("?")

        self.solution_text.insert("end", f"Steps: {len(moves)}\n")
        if moves:
            self.solution_text.insert("end", "Moves (blank): " + " ".join(moves) + "\n")
        self.solution_text.configure(state="disabled")

    def _find_goal_state(self) -> Optional[PuzzleState]:
        if self.app_state is None:
            return None
        root = self.app_state.get_tree().get_root_node()
        if root is None:
            return None

        stack = [root]
        while stack:
            node = stack.pop()
            attrs = node.get_attributes() or {}
            if attrs.get("kind") == "goal":
                return node.get_state()
            stack.extend(reversed(node.get_children()))
        return None

    def _render_tree(self) -> None:
        if self.app_state is None:
            self.tree_canvas.set_stats_text("")
            self.tree_canvas.redraw(None)
            return

        goal_state = self._find_goal_state()
        stats_lines = [f"{s['name']}: {s['value']}" for s in self.app_state.get_statistics()]
        if goal_state is not None:
            # Mirror the Solution tab in the canvas overlay.
            states: list[PuzzleState] = []
            s: Optional[PuzzleState] = goal_state
            while s is not None:
                states.append(s)
                s = s.get_parent()
            states.reverse()

            moves: list[str] = []
            for i in range(1, len(states)):
                p = states[i - 1]
                c = states[i]
                px, py = p.get_blank_position()
                cx, cy = c.get_blank_position()
                dx = cx - px
                dy = cy - py
                if dx == -1 and dy == 0:
                    moves.append("L")
                elif dx == 1 and dy == 0:
                    moves.append("R")
                elif dx == 0 and dy == -1:
                    moves.append("U")
                elif dx == 0 and dy == 1:
                    moves.append("D")
                else:
                    moves.append("?")

            stats_lines.append("")
            stats_lines.append(f"Solution steps: {len(moves)}")
            if moves:
                stats_lines.append("Moves (blank): " + " ".join(moves))

        self.tree_canvas.set_stats_text("\n".join(stats_lines))
        self.tree_canvas.redraw(self.app_state.get_tree().get_root_node())

    def on_start(self) -> None:
        try:
            alg = self.alg_var.get()
            heur = self.heur_var.get() if ALGORITHMS[alg][1] else None

            initial_tiles = list(self.initial_state.tiles or ())
            goal_tiles = list(self.goal_state.tiles or ())
            if not initial_tiles or not goal_tiles:
                raise ValueError("Initial/Goal state is not set")
            initial = PuzzleState().set_tiles(initial_tiles)
            goal = PuzzleState().set_tiles(goal_tiles)

            if initial.get_size() != goal.get_size():
                raise ValueError("Initial and Goal sizes must match")

            self.cfg = Configuration()
            self.cfg.set_initial_state(initial)
            self.cfg.set_goal_state(goal)
            self.cfg.set_algorithm(alg)
            self.cfg.set_heuristic(heur)

            self.app_state = ApplicationState(self.cfg)
            self.app_state.start()
            self._render_stats(self.app_state.get_statistics())
            self._render_solution(self._find_goal_state())
            self._render_tree()

            self.start_btn.configure(state="disabled")
            self.step_btn.configure(state="normal")
            self.run_btn.configure(state="normal")
            self.pause_btn.configure(state="disabled")

        except Exception as e:
            messagebox.showerror("Start failed", str(e))

    def on_step(self) -> None:
        try:
            if self.app_state is None:
                raise RuntimeError("Not started")
            self.app_state.next()
            self._render_stats(self.app_state.get_statistics())
            goal_state = self._find_goal_state()
            self._render_solution(goal_state)
            self._render_tree()
            if self.app_state.is_complete():
                self.step_btn.configure(state="disabled")
                self.run_btn.configure(state="disabled")
                self._running = False
                self.pause_btn.configure(state="disabled")
                messagebox.showinfo("Solved", "Goal state found.")
        except Exception as e:
            messagebox.showerror("Step failed", str(e))

    def _run_tick(self) -> None:
        if not self._running:
            return
        if self.app_state is None:
            self._running = False
            return

        # Do work in a batch, then redraw once to keep UI responsive.
        for _ in range(50):
            if not self.app_state.is_running():
                self._running = False
                break
            self.app_state.next()
            if self.app_state.is_complete():
                self._running = False
                break

        self._render_stats(self.app_state.get_statistics())
        self._render_solution(self._find_goal_state())
        self._render_tree()
        if self._running:
            # Throttle redraw rate (~60fps max) to prevent lag.
            self.after(16, self._run_tick)

    def on_run(self) -> None:
        if self.app_state is None:
            messagebox.showwarning("Not started", "Click Start first.")
            return
        self._running = True
        self.run_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal")
        self.step_btn.configure(state="disabled")
        self.after(1, self._run_tick)

    def on_pause(self) -> None:
        self._running = False
        self.pause_btn.configure(state="disabled")
        self.run_btn.configure(state="normal")
        if self.app_state is not None and self.app_state.is_running():
            self.step_btn.configure(state="normal")

    def on_reset(self) -> None:
        self._running = False

        if self.app_state is not None:
            self.app_state.reset()
        self.app_state = None

        self._render_stats([])
        self._render_solution(None)
        self._render_tree()

        self.start_btn.configure(state="normal")
        self.step_btn.configure(state="disabled")
        self.run_btn.configure(state="disabled")
        self.pause_btn.configure(state="disabled")


def main() -> int:
    root = tk.Tk()
    root.title("N-Puzzle (Python GUI)")

    try:
        style = ttk.Style(root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass

    app = NpuzzleGui(root)
    app.pack(fill="both", expand=True)
    root.minsize(900, 520)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
