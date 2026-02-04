# npuzzle (Python)

Minimal Python implementation of n-puzzle search algorithms with both CLI and Tkinter GUI.

## Run (GUI)

From this folder (`n-puzzle/python`):

- `npuzzle-gui`

Note: if you run `npuzzle-gui` from inside the package folder (`n-puzzle/python/npuzzle`), Python may fail to import `npuzzle`. Either:

- `cd ..` then run `npuzzle-gui`, or
- install the project once: `python -m pip install -e .` (from `n-puzzle/python`)

If the console script is not installed, you can also run:

- `python -m npuzzle.gui`

## Run (CLI)

Example (3x3):

- `npuzzle --algorithm astar --heuristic manhattan --initial "3,2,4,5,0,8,7,6,1" --goal "3,6,2,5,0,4,7,1,8"`

Benchmark mode:

- `npuzzle bench --algorithms "bfs,dfs,astar" --heuristics "manhattan,tiles" --initial "3,2,4,5,0,8,7,6,1" --goal "3,6,2,5,0,4,7,1,8"`

## Dev

Optional (tests):

- `pip install pytest`
- `pytest`
