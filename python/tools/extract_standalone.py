from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def _copy_tree(src: Path, dst: Path) -> None:
    ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.pyd",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "*.egg-info",
        "dist",
        "build",
    )
    shutil.copytree(src, dst, ignore=ignore)


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).resolve()
    python_dir = here.parents[1]  # .../n-puzzle/python
    repo_root = python_dir.parent  # .../n-puzzle

    parser = argparse.ArgumentParser(
        prog="extract-standalone",
        description="Extract the self-contained Python npuzzle project into a clean folder.",
    )
    parser.add_argument(
        "--dest",
        default=str(repo_root / "npuzzle-python-standalone"),
        help="Destination folder to create (default: %(default)s)",
    )
    parser.add_argument(
        "--no-tests",
        action="store_true",
        help="Do not copy the tests/ folder",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite destination if it already exists",
    )

    args = parser.parse_args(argv)
    dest = Path(args.dest).expanduser().resolve()

    if dest.exists():
        if not args.force:
            raise SystemExit(f"Destination already exists: {dest} (use --force to overwrite)")
        shutil.rmtree(dest)

    dest.mkdir(parents=True, exist_ok=True)

    # Files that define the Python project.
    for filename in ["pyproject.toml", "README.md", "requirements-dev.txt"]:
        src_file = python_dir / filename
        if src_file.exists():
            shutil.copy2(src_file, dest / filename)

    # Prefer the top-level LICENSE if present.
    license_src = repo_root / "LICENSE"
    if license_src.exists():
        shutil.copy2(license_src, dest / "LICENSE")

    _copy_tree(python_dir / "npuzzle", dest / "npuzzle")

    if not args.no_tests and (python_dir / "tests").exists():
        _copy_tree(python_dir / "tests", dest / "tests")

    print(f"Extracted standalone project to: {dest}")
    print("Next steps:")
    print(f"  cd \"{dest}\"")
    print("  python -m pip install -e .")
    print("  python -m pytest")
    print("  npuzzle --help")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
