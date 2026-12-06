"""Convert the versioned cell source into a standard Kaggle notebook."""

from typing import Any

import json
from pathlib import Path

SOURCE = Path(__file__).with_name("kaggle_step6c_preliminary.py")
OUTPUT = SOURCE.with_suffix(".ipynb")


def build() -> Any:
    cells: list[dict[str, Any]] = []
    kind = None
    lines: list[str] = []

    def append() -> Any:
        if kind is None:
            return
        source = "".join(lines).lstrip("\n")
        if kind == "markdown":
            source = "".join(
                line[2:] if line.startswith("# ") else line[1:] if line.startswith("#") else line
                for line in source.splitlines(keepends=True)
            )
        elif "Any" in source and "from typing import Any" not in source:
            # Ruff treats each notebook cell as an independent Python unit.
            source = "from typing import Any\n" + source
        cells.append(
            {
                "cell_type": kind,
                "metadata": {},
                "source": source.splitlines(keepends=True),
                **({"execution_count": None, "outputs": []} if kind == "code" else {}),
            }
        )

    for line in SOURCE.read_text(encoding="utf8").splitlines(keepends=True):
        if line.startswith("# %%"):
            append()
            kind = "markdown" if "[markdown]" in line else "code"
            lines = []
        else:
            lines.append(line)
    append()
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.10"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    OUTPUT.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return OUTPUT, len(cells)


if __name__ == "__main__":
    print(build())
