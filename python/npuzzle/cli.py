from __future__ import annotations

import argparse
import sys
import time
from typing import Optional

from .application_state import ApplicationState
from .configuration import Configuration
from .puzzle_state import PuzzleState


def _parse_tiles(s: str) -> list[int]:
    parts = [p.strip() for p in s.split(",") if p.strip() != ""]
    return [int(p) for p in parts]


def _solve_main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="npuzzle")
    parser.add_argument(
        "--algorithm",
        choices=["bfs", "dfs", "ids", "greedy", "astar"],
        default="astar",
    )
    parser.add_argument(
        "--heuristic",
        choices=["euclidean", "manhattan", "tiles"],
        default="manhattan",
    )
    parser.add_argument(
        "--initial",
        required=True,
        help='Comma-separated N^2 tiles, e.g. "3,2,4,5,0,8,7,6,1"',
    )
    parser.add_argument(
        "--goal",
        required=True,
        help='Comma-separated N^2 tiles, e.g. "3,6,2,5,0,4,7,1,8"',
    )
    parser.add_argument("--max-steps", type=int, default=None)

    args = parser.parse_args(argv)

    initial = PuzzleState().set_tiles(_parse_tiles(args.initial))
    goal = PuzzleState().set_tiles(_parse_tiles(args.goal))

    cfg = Configuration().set_initial_state(initial).set_goal_state(goal)
    cfg.set_algorithm(args.algorithm)
    if cfg.get_available_algorithms()[args.algorithm]["usesHeuristic"]:
        cfg.set_heuristic(args.heuristic)

    app = ApplicationState(cfg)
    app.start().run_to_completion(max_steps=args.max_steps)

    stats = {s["name"]: s["value"] for s in app.get_statistics()}
    print(f"state={app.state}")
    for k in sorted(stats.keys()):
        print(f"{k}: {stats[k]}")

    goal_state = app.get_goal_state()
    if goal_state is not None:
        print(f"Solution depth: {goal_state.get_depth()}")

    return 0


def _bench_main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="npuzzle bench")
    parser.add_argument(
        "--algorithms",
        default="bfs,dfs,astar",
        help='Comma-separated algorithms, e.g. "bfs,dfs,astar"',
    )
    parser.add_argument(
        "--heuristics",
        default="manhattan,euclidean,tiles",
        help='Comma-separated heuristics for heuristic-based algorithms, e.g. "manhattan,tiles"',
    )
    parser.add_argument(
        "--initial",
        required=True,
        help='Comma-separated N^2 tiles, e.g. "3,2,4,5,0,8,7,6,1"',
    )
    parser.add_argument(
        "--goal",
        required=True,
        help='Comma-separated N^2 tiles, e.g. "3,6,2,5,0,4,7,1,8"',
    )
    parser.add_argument("--max-steps", type=int, default=None)

    args = parser.parse_args(argv)

    algorithm_keys = [a.strip() for a in args.algorithms.split(",") if a.strip()]
    heuristic_keys = [h.strip() for h in args.heuristics.split(",") if h.strip()]

    initial = PuzzleState().set_tiles(_parse_tiles(args.initial))
    goal = PuzzleState().set_tiles(_parse_tiles(args.goal))

    available_algs = Configuration.get_available_algorithms()
    available_heurs = Configuration.get_available_heuristics()

    for a in algorithm_keys:
        if a not in available_algs:
            raise SystemExit(f"Unknown algorithm: {a}. Choices: {sorted(available_algs.keys())}")
    for h in heuristic_keys:
        if h not in available_heurs:
            raise SystemExit(f"Unknown heuristic: {h}. Choices: {sorted(available_heurs.keys())}")

    rows: list[dict] = []

    def run_one(*, algorithm: str, heuristic: Optional[str]) -> None:
        cfg = Configuration().set_initial_state(PuzzleState().copy_from(initial)).set_goal_state(PuzzleState().copy_from(goal))
        cfg.set_algorithm(algorithm)
        if available_algs[algorithm]["usesHeuristic"]:
            cfg.set_heuristic(heuristic)

        app = ApplicationState(cfg)
        app.start()
        max_open = 0
        max_closed = 0
        steps = 0
        start = time.perf_counter()
        while app.is_running():
            app.next()
            steps += 1
            stats = {s["name"]: int(s["value"]) for s in app.get_statistics() if s.get("name") in {"Open list", "Closed list"}}
            max_open = max(max_open, stats.get("Open list", 0))
            max_closed = max(max_closed, stats.get("Closed list", 0))
            if args.max_steps is not None and steps >= args.max_steps:
                break
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        final_stats = {s["name"]: int(s["value"]) for s in app.get_statistics() if s.get("name") in {"Open list", "Closed list"}}
        goal_state = app.get_goal_state()
        rows.append(
            {
                "algorithm": algorithm,
                "heuristic": heuristic or "-",
                "solved": "yes" if goal_state is not None else "no",
                "depth": goal_state.get_depth() if goal_state is not None else "-",
                "steps": steps,
                "time_ms": elapsed_ms,
                "max_open": max_open,
                "max_closed": max_closed,
                "final_open": final_stats.get("Open list", 0),
                "final_closed": final_stats.get("Closed list", 0),
            }
        )

    for alg in algorithm_keys:
        if available_algs[alg]["usesHeuristic"]:
            for heur in heuristic_keys:
                run_one(algorithm=alg, heuristic=heur)
        else:
            run_one(algorithm=alg, heuristic=None)

    # Markdown table output (easy to paste into reports)
    print("| algorithm | heuristic | solved | depth | steps | time_ms | max_open | max_closed | final_open | final_closed |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        print(
            f"| {r['algorithm']} | {r['heuristic']} | {r['solved']} | {r['depth']} | {r['steps']} | {r['time_ms']} | {r['max_open']} | {r['max_closed']} | {r['final_open']} | {r['final_closed']} |"
        )

    return 0


def main(argv: Optional[list[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    if argv and argv[0] == "bench":
        return _bench_main(argv[1:])
    return _solve_main(argv)
