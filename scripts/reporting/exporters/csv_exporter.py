"""Export analysis results to structured CSV files."""

import csv
from pathlib import Path
from typing import Any


def export_results(data: dict[str, Any], output_dir: str) -> None:
    """Export analysis results to a set of structured CSV files.

    One CSV file is created per top-level key in *data*.  Each value can be
    either:

    * A **list of dicts** -- written as rows, using the dict keys as the
      CSV header.
    * A **flat dict** -- written as a two-column (key, value) CSV.
    * A **nested dict** -- flattened with dot-notation keys and written as
      a two-column CSV.

    Args:
        data: Dictionary whose keys become file names and whose values
              provide the rows.
        output_dir: Directory in which to create the CSV files.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    for name, payload in data.items():
        filepath = out / f"{name}.csv"

        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            _write_list_of_dicts(filepath, payload)
        elif isinstance(payload, dict):
            flat = _flatten_dict(payload)
            _write_key_value(filepath, flat)
        else:
            # Scalar or unsupported -- wrap in a single-row dict
            _write_key_value(filepath, {name: payload})


def _write_list_of_dicts(filepath: Path, rows: list[dict[str, Any]]) -> None:
    """Write a list of dicts as a standard CSV with a header row."""
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)

    with filepath.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_key_value(filepath: Path, mapping: dict[str, Any]) -> None:
    """Write a flat dict as a two-column (key, value) CSV."""
    with filepath.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["key", "value"])
        for key, value in mapping.items():
            writer.writerow([key, value])


def _flatten_dict(
    d: dict[str, Any],
    parent_key: str = "",
    sep: str = ".",
) -> dict[str, Any]:
    """Recursively flatten a nested dict using dot-separated keys."""
    items: list[tuple[str, Any]] = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(_flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)
