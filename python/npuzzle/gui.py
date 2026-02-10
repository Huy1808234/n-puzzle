from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
import random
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
    "ida": ("IDA* search", True),
}

HEURISTICS: dict[str, str] = {
    "euclidean": "Euclidean distance",
    "manhattan": "Manhattan distance",
    "linear_conflict": "Manhattan + Linear conflict",
    "tiles": "Tiles out-of-place",
}


# Web demo presets (3x3) from https://tristanpenman.com/demos/n-puzzle/
# Initial:
#   - 2 3
#   1 4 5
#   8 7 6
# Goal:
#   1 2 3
#   8 - 4
#   7 6 5
_WEB_PRESET_3_INITIAL = (0, 2, 3, 1, 4, 5, 8, 7, 6)
_WEB_PRESET_3_GOAL = (1, 2, 3, 8, 0, 4, 7, 6, 5)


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

    def set_enabled(self, enabled: bool) -> None:
        """Enable/disable tile buttons (used to prevent edits during animation)."""

        st = "normal" if enabled else "disabled"
        for btn in self._buttons:
            try:
                btn.configure(state=st)
            except Exception:
                pass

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

        # Solution viewer state (populated when a goal is found)
        self._solution_states: list[PuzzleState] = []
        self._solution_moves: list[str] = []
        self._solution_step_var = tk.IntVar(value=0)
        self._solution_playing = False
        self._solution_after_id: Optional[str] = None
        self._solution_anim_delay_ms = 200
        self._solution_key: Optional[str] = None

        self.size_var = tk.IntVar(value=3)
        self.render_limit_var = tk.IntVar(value=450)
        self.auto_focus_var = tk.BooleanVar(value=True)

        self.initial_state = PuzzleState(size=self.size_var.get())
        self.goal_state = PuzzleState(size=self.size_var.get())

        self._apply_web_preset_if_available()

        # Two-column layout: left controls + right tree canvas (web-like)
        left = ttk.Frame(self)
        right = ttk.Frame(self)

        self.initial_board = BoardWidget(left, title="Initial", state=self.initial_state, editable=True, size=self.size_var.get())
        self.goal_board = BoardWidget(left, title="Goal", state=self.goal_state, editable=True, size=self.size_var.get())

        # Control panel
        control = ttk.LabelFrame(left, text="Controls")

        self.alg_var = tk.StringVar(value="astar")
        self.heur_var = tk.StringVar(value="manhattan")
        self.depth_limit_var = tk.StringVar(value="")
        self.shuffle_difficulty_var = tk.StringVar(value="Medium")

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

        auto_focus_cb = ttk.Checkbutton(
            control,
            text="Auto focus",
            variable=self.auto_focus_var,
            command=self._on_auto_focus_change,
        )
        auto_focus_cb.grid(row=1, column=1, sticky="w", padx=8, pady=(0, 8))

        ttk.Label(control, text="Algorithm").grid(row=2, column=0, sticky="w", padx=8, pady=(8, 2))
        alg_combo = ttk.Combobox(
            control,
            textvariable=self.alg_var,
            values=list(ALGORITHMS.keys()),
            state="readonly",
            width=12,
        )
        alg_combo.grid(row=3, column=0, sticky="w", padx=8, pady=(0, 8))
        alg_combo.bind("<<ComboboxSelected>>", lambda e: self._sync_algorithm_controls())

        ttk.Label(control, text="Heuristic").grid(row=2, column=1, sticky="w", padx=8, pady=(8, 2))
        self.heur_combo = ttk.Combobox(
            control,
            textvariable=self.heur_var,
            values=list(HEURISTICS.keys()),
            state="readonly",
            width=12,
        )
        self.heur_combo.grid(row=3, column=1, sticky="w", padx=8, pady=(0, 8))

        ttk.Label(control, text="Depth limit").grid(row=4, column=1, sticky="w", padx=8, pady=(2, 2))
        self.depth_combo = ttk.Combobox(
            control,
            textvariable=self.depth_limit_var,
            values=["", 2, 3, 4, 5, 6, 7, 8, 10, 12, 15],
            state="disabled",
            width=12,
        )
        self.depth_combo.grid(row=5, column=1, sticky="w", padx=8, pady=(0, 8))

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

        ttk.Label(control, text="Difficulty").grid(row=6, column=0, sticky="w", padx=8, pady=(2, 2))
        self.shuffle_difficulty_combo = ttk.Combobox(
            control,
            textvariable=self.shuffle_difficulty_var,
            values=["Easy", "Medium", "Hard"],
            state="readonly",
            width=12,
        )
        self.shuffle_difficulty_combo.grid(row=7, column=0, sticky="w", padx=8, pady=(0, 8))
        ttk.Label(control, text="(affects shuffle distance)").grid(row=7, column=1, sticky="w", padx=8, pady=(0, 8))

        self.shuffle_btn = ttk.Button(control, text="Shuffle", command=self.on_shuffle)
        self.shuffle_btn.grid(row=8, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))

        self.start_btn = ttk.Button(control, text="Start", command=self.on_start, state="normal")
        self.step_btn = ttk.Button(control, text="Step", command=self.on_step, state="disabled")
        self.run_btn = ttk.Button(control, text="Run", command=self.on_run, state="disabled")
        self.pause_btn = ttk.Button(control, text="Pause", command=self.on_pause, state="disabled")
        self.reset_btn = ttk.Button(control, text="Reset", command=self.on_reset)

        self.start_btn.grid(row=9, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.step_btn.grid(row=9, column=1, sticky="ew", padx=8, pady=(0, 6))
        self.run_btn.grid(row=10, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.pause_btn.grid(row=10, column=1, sticky="ew", padx=8, pady=(0, 6))
        self.reset_btn.grid(row=11, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))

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

        # Solution viewer (step-through)
        self.solution_view_board = BoardWidget(
            solution_tab,
            title="Current step",
            state=None,
            editable=False,
            size=self.size_var.get(),
        )
        self.solution_view_board.grid(row=0, column=0, padx=6, pady=(6, 6), sticky="n")

        solution_controls = ttk.Frame(solution_tab)
        solution_controls.grid(row=1, column=0, padx=6, pady=(0, 6), sticky="ew")
        solution_controls.grid_columnconfigure(1, weight=1)

        self.solution_prev_btn = ttk.Button(solution_controls, text="Prev", command=self._on_solution_prev, state="disabled")
        self.solution_play_btn = ttk.Button(solution_controls, text="Play", command=self._on_solution_play_toggle, state="disabled")
        self.solution_next_btn = ttk.Button(solution_controls, text="Next", command=self._on_solution_next, state="disabled")
        self.solution_prev_btn.grid(row=0, column=0, sticky="w")
        self.solution_play_btn.grid(row=0, column=1)
        self.solution_next_btn.grid(row=0, column=2, sticky="e")

        # Use classic Tk Scale for integer stepping.
        self.solution_scale = tk.Scale(
            solution_controls,
            from_=0,
            to=0,
            orient="horizontal",
            showvalue=False,
            variable=self._solution_step_var,
            command=self._on_solution_scale,
            resolution=1,
        )
        self.solution_scale.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(2, 0))

        self.solution_step_label = ttk.Label(solution_controls, text="Step: -")
        self.solution_move_label = ttk.Label(solution_controls, text="Move: -")
        self.solution_step_label.grid(row=2, column=0, sticky="w", pady=(2, 0))
        self.solution_move_label.grid(row=2, column=2, sticky="e", pady=(2, 0))

        # Keep the existing textual summary.
        self.solution_text = tk.Text(solution_tab, height=6, width=28)
        self.solution_text.configure(state="disabled")
        self.solution_text.grid(row=3, column=0, sticky="nsew")

        stats.grid_columnconfigure(0, weight=1)
        stats.grid_rowconfigure(0, weight=1)
        stats_tab.grid_columnconfigure(0, weight=1)
        stats_tab.grid_rowconfigure(0, weight=1)
        solution_tab.grid_columnconfigure(0, weight=1)
        solution_tab.grid_rowconfigure(3, weight=1)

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

        self._sync_algorithm_controls()
        self._render_stats([])
        self._render_solution(None)
        self._render_tree()

        # Ensure the window is large enough to show all left-panel controls.
        # This helps on high-DPI displays and for larger puzzle sizes.
        self._ensure_min_window_size()

    def _ensure_min_window_size(self) -> None:
        root = self.winfo_toplevel()
        try:
            self.update_idletasks()
            req_w = int(self.winfo_reqwidth())
            req_h = int(self.winfo_reqheight())

            screen_w = int(root.winfo_screenwidth())
            screen_h = int(root.winfo_screenheight())

            # Keep a conservative margin so the window fits typical taskbars.
            max_w = max(200, screen_w - 80)
            max_h = max(200, screen_h - 120)

            min_w = min(max(900, req_w), max_w)
            min_h = min(max(520, req_h), max_h)
            root.minsize(min_w, min_h)
        except Exception:
            # Layout sizing is best-effort.
            pass

    def _apply_web_preset_if_available(self) -> None:
        """Apply the web demo's default Initial/Goal for 3x3.

        Only applies when size == 3; for other sizes we keep the canonical
        default (1..N,0) until the user edits the boards.
        """

        if int(self.size_var.get()) != 3:
            return

        self.initial_state.set_tiles(_WEB_PRESET_3_INITIAL)
        self.goal_state.set_tiles(_WEB_PRESET_3_GOAL)

    def _on_render_limit_change(self) -> None:
        try:
            self.tree_canvas.set_render_limits(max_nodes=int(self.render_limit_var.get()), detail_depth=-1)
            self._render_tree()
        except Exception as e:
            messagebox.showerror("Render limit", str(e))

    def _on_auto_focus_change(self) -> None:
        try:
            self.tree_canvas.set_auto_focus(bool(self.auto_focus_var.get()))
            self._render_tree()
        except Exception as e:
            messagebox.showerror("Auto focus", str(e))

    def _on_size_change(self) -> None:
        if self._running:
            messagebox.showwarning("Running", "Pause or Reset before changing size.")
            return
        self.on_reset()

        size = int(self.size_var.get())
        self.initial_state = PuzzleState(size=size)
        self.goal_state = PuzzleState(size=size)

        self._apply_web_preset_if_available()

        self.initial_board.set_size(size)
        self.goal_board.set_size(size)

        self.initial_board.set_state(self.initial_state)
        self.goal_board.set_state(self.goal_state)
        self._render_tree()

        self._ensure_min_window_size()

    def _sync_algorithm_controls(self) -> None:
        alg = self.alg_var.get()
        uses_heur = ALGORITHMS[alg][1]
        self.heur_combo.configure(state="readonly" if uses_heur else "disabled")

        # Depth limit is only meaningful for IDS.
        if alg == "ids":
            self.depth_combo.configure(state="readonly")
        else:
            self.depth_combo.configure(state="disabled")
            self.depth_limit_var.set("")

    def _render_stats(self, stats: list[dict]) -> None:
        self.stats_text.configure(state="normal")
        self.stats_text.delete("1.0", "end")
        for s in stats:
            self.stats_text.insert("end", f"{s['name']}: {s['value']}\n")
        self.stats_text.configure(state="disabled")

    def _compute_solution_path(self, goal_state: Optional[PuzzleState]) -> tuple[list[PuzzleState], list[str]]:
        if goal_state is None:
            return ([], [])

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

        return (states, moves)

    def _set_solution_view_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        try:
            self.solution_prev_btn.configure(state=state)
            self.solution_play_btn.configure(state=state)
            self.solution_next_btn.configure(state=state)
            self.solution_scale.configure(state=state)
        except Exception:
            pass

    def _stop_solution_animation(self) -> None:
        self._solution_playing = False
        if self._solution_after_id is not None:
            try:
                self.after_cancel(self._solution_after_id)
            except Exception:
                pass
            self._solution_after_id = None
        try:
            self.solution_play_btn.configure(text="Play")
        except Exception:
            pass
        # Re-enable boards after stopping.
        try:
            self.initial_board.set_enabled(True)
            self.goal_board.set_enabled(True)
        except Exception:
            pass

    def _start_solution_animation(self) -> None:
        if not self._solution_states:
            return
        if self._solution_playing:
            return

        # If already at the end, restart from the beginning.
        if int(self._solution_step_var.get()) >= len(self._solution_states) - 1:
            self._render_solution_step(0)

        self._solution_playing = True
        try:
            self.solution_play_btn.configure(text="Stop")
        except Exception:
            pass

        # Prevent edits while animating.
        try:
            self.initial_board.set_enabled(False)
            self.goal_board.set_enabled(False)
        except Exception:
            pass
        self._solution_after_id = self.after(self._solution_anim_delay_ms, self._solution_anim_tick)

    def _solution_anim_tick(self) -> None:
        self._solution_after_id = None
        if not self._solution_playing or not self._solution_states:
            self._stop_solution_animation()
            return

        idx = int(self._solution_step_var.get())
        last = len(self._solution_states) - 1
        if idx >= last:
            self._stop_solution_animation()
            return

        self._render_solution_step(idx + 1)
        self._solution_after_id = self.after(self._solution_anim_delay_ms, self._solution_anim_tick)

    def _on_solution_play_toggle(self) -> None:
        if not self._solution_states:
            return

        if self._solution_playing:
            self._stop_solution_animation()
            return

        self._start_solution_animation()

    def _render_solution_step(self, index: int) -> None:
        if not self._solution_states:
            self.solution_view_board.set_state(None)
            self.solution_step_label.configure(text="Step: -")
            self.solution_move_label.configure(text="Move: -")
            return

        index = max(0, min(int(index), len(self._solution_states) - 1))
        # Keep Scale/Var consistent without triggering recursion.
        if int(self._solution_step_var.get()) != index:
            self._solution_step_var.set(index)

        step_count = max(0, len(self._solution_states) - 1)
        self.solution_step_label.configure(text=f"Step: {index}/{step_count}")
        move = "-" if index == 0 else (self._solution_moves[index - 1] if index - 1 < len(self._solution_moves) else "?")
        self.solution_move_label.configure(text=f"Move: {move}")
        self.solution_view_board.set_state(self._solution_states[index])

        # Mirror the step onto the Initial board (animation on main board).
        try:
            tiles = list(self._solution_states[index].tiles or ())
            if tiles:
                self.initial_board.set_state(PuzzleState().set_tiles(tiles))
        except Exception:
            pass

        # Button enablement at bounds.
        self.solution_prev_btn.configure(state="normal" if index > 0 else "disabled")
        self.solution_next_btn.configure(state="normal" if index < len(self._solution_states) - 1 else "disabled")

    def _on_solution_scale(self, value: str) -> None:
        try:
            self._stop_solution_animation()
            self._render_solution_step(int(float(value)))
        except Exception:
            return

    def _on_solution_prev(self) -> None:
        if not self._solution_states:
            return
        self._stop_solution_animation()
        self._render_solution_step(int(self._solution_step_var.get()) - 1)

    def _on_solution_next(self) -> None:
        if not self._solution_states:
            return
        self._stop_solution_animation()
        self._render_solution_step(int(self._solution_step_var.get()) + 1)

    def _render_solution(self, goal_state: Optional[PuzzleState]) -> None:
        self.solution_text.configure(state="normal")
        self.solution_text.delete("1.0", "end")

        if goal_state is None:
            self._stop_solution_animation()
            self._solution_states = []
            self._solution_moves = []
            self._solution_key = None
            self.solution_scale.configure(from_=0, to=0)
            self._solution_step_var.set(0)
            self._set_solution_view_enabled(False)
            self._render_solution_step(0)
            self.solution_text.insert("end", "No solution yet.\n")
            self.solution_text.configure(state="disabled")
            return

        # Only rebuild/reset the viewer when we have a new solution.
        key = goal_state.get_long_identifier()
        is_new_solution = key != self._solution_key
        if is_new_solution:
            states, moves = self._compute_solution_path(goal_state)
            self._solution_states = states
            self._solution_moves = moves
            self._solution_key = key

            max_step = max(0, len(states) - 1)
            self.solution_scale.configure(from_=0, to=max_step)
            self._set_solution_view_enabled(bool(states))

            self._stop_solution_animation()
            self._solution_step_var.set(0)
            self._render_solution_step(0)

            # Auto-play once when a solution first appears.
            if len(states) > 1:
                self._start_solution_animation()

        moves = self._solution_moves

        self.solution_text.insert("end", f"Steps: {len(moves)}\n")
        if moves:
            self.solution_text.insert("end", "Moves (blank): " + " ".join(moves) + "\n")
        self.solution_text.configure(state="disabled")

    def _render_tree(self) -> None:
        if self.app_state is None:
            self.tree_canvas.set_stats_text("")
            self.tree_canvas.redraw(None)
            return

        goal_state = self.app_state.get_goal_state()
        stats_lines = [f"{s['name']}: {s['value']}" for s in self.app_state.get_statistics()]
        if goal_state is not None:
            # Mirror the Solution tab in the canvas overlay.
            _, moves = self._compute_solution_path(goal_state)

            stats_lines.append("")
            stats_lines.append(f"Solution steps: {len(moves)}")
            if moves:
                stats_lines.append("Moves (blank): " + " ".join(moves))

        self.tree_canvas.set_stats_text("\n".join(stats_lines))
        self.tree_canvas.redraw(self.app_state.get_tree().get_root_node())

    def _start_search(self) -> None:
        try:
            alg = self.alg_var.get()
            heur = self.heur_var.get() if ALGORITHMS[alg][1] else None
            depth_limit: Optional[int] = None
            if alg == "ids":
                raw = (self.depth_limit_var.get() or "").strip()
                if raw != "":
                    depth_limit = int(raw)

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
            if alg == "ids":
                self.cfg.set_depth_limit(depth_limit)

            self.app_state = ApplicationState(self.cfg)
            self.app_state.start()
            self._render_stats(self.app_state.get_statistics())
            self._render_solution(self.app_state.get_goal_state())
            self._render_tree()

            self.shuffle_btn.configure(state="disabled")
            self.shuffle_difficulty_combo.configure(state="disabled")
            self.start_btn.configure(state="disabled")
            # Enable stepping/running only if the search isn't already complete.
            if self.app_state.is_complete():
                self.step_btn.configure(state="disabled")
                self.run_btn.configure(state="disabled")
                self.pause_btn.configure(state="disabled")
            else:
                self.step_btn.configure(state="normal")
                self.run_btn.configure(state="normal")
            self.pause_btn.configure(state="disabled")

        except Exception as e:
            self.app_state = None
            self._render_stats([])
            self._render_solution(None)
            self._render_tree()
            try:
                self.start_btn.configure(state="normal")
                self.step_btn.configure(state="disabled")
                self.run_btn.configure(state="disabled")
                self.pause_btn.configure(state="disabled")
            except Exception:
                pass
            messagebox.showerror("Start failed", str(e))

    def on_start(self) -> None:
        if self._running:
            messagebox.showwarning("Running", "Pause or Reset before starting.")
            return

        # If a search is already initialized, do not re-start without reset.
        if self.app_state is not None:
            messagebox.showinfo("Started", "Search is already started. Use Step/Run, or Reset to start over.")
            return

        self._start_search()

    def on_shuffle(self) -> None:
        if self._running:
            messagebox.showwarning("Running", "Pause or Reset before shuffling.")
            return

        # Clear any existing run state so the tree/controls remain consistent.
        if self.app_state is not None:
            self.on_reset()

        try:
            goal_tiles = list(self.goal_state.tiles or ())
            if not goal_tiles:
                raise ValueError("Goal state is not set")

            # Random-walk from the goal so the shuffled initial is guaranteed solvable.
            current = PuzzleState().set_tiles(goal_tiles)
            size = int(current.get_size())

            # IMPORTANT: if we shuffle too far away (especially for 4x4),
            # uninformed algorithms (BFS/DFS/IDS) and even A* can blow up and the
            # tree will take a very long time to finish.
            alg = self.alg_var.get()
            uninformed = alg in {"bfs", "dfs", "ids"}
            difficulty = (self.shuffle_difficulty_var.get() or "Medium").strip() or "Medium"
            if difficulty not in {"Easy", "Medium", "Hard"}:
                difficulty = "Medium"

            if size == 2:
                table = {"Easy": 5, "Medium": 10, "Hard": 15}
            elif size == 3:
                table = (
                    {"Easy": 8, "Medium": 15, "Hard": 25}
                    if uninformed
                    else {"Easy": 15, "Medium": 30, "Hard": 45}
                )
            elif size == 4:
                table = (
                    {"Easy": 10, "Medium": 18, "Hard": 25}
                    if uninformed
                    else {"Easy": 20, "Medium": 35, "Hard": 55}
                )
            else:
                table = {"Easy": 10, "Medium": 20, "Hard": 35}

            steps = int(table[difficulty])

            prev: Optional[str] = None
            recent: set[str] = {current.to_string()}
            for _ in range(int(steps)):
                succs = current.generate_successors()

                # Prefer successors that don't immediately undo the previous move
                # and also avoid short cycles when possible.
                preferred = succs
                if prev is not None:
                    preferred = [s for s in preferred if s.to_string() != prev] or preferred
                preferred2 = [s for s in preferred if s.to_string() not in recent] or preferred

                chosen = random.choice(preferred2)
                prev = current.to_string()
                # Detach parent chain to keep the board state clean.
                current = PuzzleState().set_tiles(list(chosen.tiles or ()))
                recent.add(current.to_string())
                # Cap memory; we only need short-cycle avoidance.
                if len(recent) > 200:
                    recent = set(list(recent)[-100:])

            self.initial_state.set_tiles(list(current.tiles or ()))
            self.initial_board.set_state(self.initial_state)
            self._render_tree()
        except Exception as e:
            messagebox.showerror("Shuffle failed", str(e))

    def on_step(self) -> None:
        try:
            if self.app_state is None:
                messagebox.showinfo("Not started", "Click Start first.")
                return
            self.app_state.next()
            self._render_stats(self.app_state.get_statistics())
            goal_state = self.app_state.get_goal_state()
            self._render_solution(goal_state)
            self._render_tree()
            if self.app_state.is_complete():
                self.step_btn.configure(state="disabled")
                self.run_btn.configure(state="disabled")
                self._running = False
                self.pause_btn.configure(state="disabled")
                if goal_state is not None or self.app_state.get_goal_state() is not None:
                    messagebox.showinfo("Solved", "Goal state found.")
                else:
                    messagebox.showinfo(
                        "Complete",
                        "Search finished without finding the goal (may have hit a depth limit or exhausted the search space).",
                    )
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
        goal_state = self.app_state.get_goal_state()
        self._render_solution(goal_state)
        self._render_tree()
        if self._running:
            # Throttle redraw rate (~60fps max) to prevent lag.
            self.after(16, self._run_tick)
            return

        # Completed (either solved or exhausted/cutoff).
        if self.app_state.is_complete():
            self.step_btn.configure(state="disabled")
            self.run_btn.configure(state="disabled")
            self.pause_btn.configure(state="disabled")

            if goal_state is not None or self.app_state.get_goal_state() is not None:
                messagebox.showinfo("Solved", "Goal state found.")
            else:
                messagebox.showinfo(
                    "Complete",
                    "Search finished without finding the goal (may have hit a depth limit or exhausted the search space).",
                )

    def on_run(self) -> None:
        if self.app_state is None:
            messagebox.showinfo("Not started", "Click Start first.")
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

        self._stop_solution_animation()

        # Restore the editable boards to the current configured states.
        try:
            self.initial_board.set_state(self.initial_state)
            self.goal_board.set_state(self.goal_state)
            self.initial_board.set_enabled(True)
            self.goal_board.set_enabled(True)
        except Exception:
            pass

        if self.app_state is not None:
            self.app_state.reset()
        self.app_state = None

        self._render_stats([])
        self._render_solution(None)
        self._render_tree()

        self.shuffle_btn.configure(state="normal")
        self.shuffle_difficulty_combo.configure(state="readonly")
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
