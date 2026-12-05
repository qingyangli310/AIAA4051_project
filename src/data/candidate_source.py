"""Load sanitized frozen candidates for paired pipeline experiments."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from src.data.build_nov14_dataset import shortest_path
from src.data.environment import environment_id as canonical_environment_id
from src.data.ppnl_io import load_records


CONDITIONS = {"id_single_error", "ood_double_error"}
GRID_FIELDS = ("environment_id", "rows", "cols", "start", "goal", "obstacles")


def load_candidate_records(
    path: str | Path,
    *,
    condition: str,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Load candidates, validating the entire source before applying ``limit``."""
    if condition not in CONDITIONS:
        raise ValueError(f"condition must be one of {sorted(CONDITIONS)}")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("limit must be a positive integer")

    rows = load_records(path)
    validate_candidate_ids(rows)
    output: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row {index} must be an object")
        grid = _normalize_grid(row)
        candidate = _candidate_plan(row)
        sample_id = _sample_id(row)
        base_sample_id = row["base_sample_id"]
        environment_id = grid["environment_id"]

        corruption = deepcopy(row.get("corruption_type"))
        if condition == "id_single_error":
            if isinstance(corruption, list):
                if len(corruption) != 1:
                    raise ValueError(f"ID row {sample_id} must describe one corruption")
            elif not isinstance(corruption, str) or not corruption:
                raise ValueError(f"ID row {sample_id} must identify one corruption")
        elif not isinstance(corruption, list) or len(corruption) != 2:
            raise ValueError(f"OOD row {sample_id} must describe two corruptions")

        output.append(
            {
                "sample_id": sample_id,
                "base_sample_id": base_sample_id,
                "environment_id": environment_id,
                "condition": condition,
                "grid": grid,
                "candidate_plan": candidate,
                "corruption_type": corruption,
                "optimal_length": _optimal_length(row),
            }
        )
    return output if limit is None else output[:limit]


def _sample_id(row: dict[str, Any]) -> str:
    return row.get("sample_id", row.get("example_id", row.get("id")))


def validate_candidate_ids(rows: list[dict[str, Any]]) -> None:
    """Reject missing or duplicate IDs across all candidate rows."""
    seen = {"sample_id": set(), "base_sample_id": set()}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row {index} must be an object")
        for key, value in (("sample_id", _sample_id(row)),
                           ("base_sample_id", row.get("base_sample_id"))):
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError(f"row {index} has invalid {key}")
            if value in seen[key]:
                raise ValueError(f"duplicate {key}: {value}")
            seen[key].add(value)


def validate_candidate_grid(record: dict[str, Any], runtime_grid: dict[str, Any]) -> None:
    """Require the candidate's declared grid to equal the grid the pipeline uses."""
    _normalize_grid(record)
    runtime = _normalize_grid({"grid": runtime_grid})
    candidate = _normalize_grid(record)
    if candidate != runtime:
        differing = [field for field in GRID_FIELDS if candidate[field] != runtime[field]]
        raise ValueError(f"candidate grid differs from runtime grid: {differing}")


def _candidate_plan(row: dict[str, Any]) -> list[str]:
    task_input = row.get("input")
    if not isinstance(task_input, dict):
        task_input = {}
    for container, key in (
        (task_input, "candidate_plan"),
        (row, "candidate_plan"),
        (task_input, "corrupted_plan"),
        (row, "corrupted_plan"),
    ):
        candidate = container.get(key)
        if candidate is not None:
            if not isinstance(candidate, list) or any(
                not isinstance(action, str) for action in candidate
            ):
                raise ValueError(f"{key} must be a list of action strings")
            return deepcopy(candidate)
    raise ValueError("record requires candidate_plan or corrupted_plan")


def _normalize_grid(row: dict[str, Any]) -> dict[str, Any]:
    task_input = row.get("input")
    nested = task_input.get("grid") if isinstance(task_input, dict) else None
    top_level = row.get("grid")
    if isinstance(nested, dict) and isinstance(top_level, dict):
        if _normalize_grid_fields(nested, row) != _normalize_grid_fields(top_level, row):
            raise ValueError("input.grid and grid fields disagree")
    source = nested if isinstance(nested, dict) else top_level if isinstance(top_level, dict) else row
    return _normalize_grid_fields(source, row)


def _normalize_grid_fields(source: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    grid = deepcopy(source)
    if "rows" not in grid or "cols" not in grid:
        size = grid.get("grid_size", grid.get("size"))
        if not isinstance(size, (list, tuple)) or len(size) != 2:
            raise ValueError("grid requires rows/cols or a two-element grid_size")
        grid["rows"], grid["cols"] = size
    if not grid.get("environment_id"):
        grid["environment_id"] = row.get("environment_id")
    missing = [field for field in GRID_FIELDS if grid.get(field) is None]
    if missing:
        raise ValueError(f"grid is missing required fields: {missing}")
    rows, cols = grid["rows"], grid["cols"]
    if any(type(value) is not int or value <= 0 for value in (rows, cols)):
        raise ValueError("grid dimensions must be positive integers")
    for alias in ("grid_size", "size"):
        if alias in grid and grid[alias] not in ([rows, cols], (rows, cols)):
            raise ValueError("grid dimensions disagree with size alias")
    if not isinstance(grid["obstacles"], (list, tuple)):
        raise ValueError("obstacles must be a coordinate sequence")
    for point in (grid["start"], grid["goal"], *grid["obstacles"]):
        if (
            not isinstance(point, (list, tuple))
            or len(point) != 2
            or any(type(value) is not int for value in point)
            or not (0 <= point[0] < rows and 0 <= point[1] < cols)
        ):
            raise ValueError("invalid grid coordinate")
    obstacles = sorted([list(point) for point in grid["obstacles"]])
    if len({tuple(point) for point in obstacles}) != len(obstacles):
        raise ValueError("duplicate obstacles")
    for key in ("start", "goal"):
        grid[key] = list(grid[key])
        if grid[key] in obstacles:
            raise ValueError(f"{key} is blocked")
    grid["obstacles"] = obstacles
    environment_id = grid["environment_id"]
    if row.get("environment_id", environment_id) != environment_id:
        raise ValueError("row and grid environment_id disagree")
    expected = canonical_environment_id(rows, cols, obstacles)
    if environment_id != expected:
        raise ValueError("environment_id does not match canonical grid")
    return {field: deepcopy(grid[field]) for field in GRID_FIELDS}


def _optimal_length(row: dict[str, Any]) -> int | None:
    """Return a BFS-verified optimum or ``None`` when no trusted value exists."""
    declared = [row[key] for key in ("shortest_length", "optimal_length")
                if row.get(key) is not None]
    if not declared:
        return None
    shortest = shortest_path(_normalize_grid(row))
    if shortest is None or any(type(value) is not int or value != len(shortest)
                               for value in declared):
        raise ValueError("declared optimal length disagrees with BFS")
    return declared[0]
