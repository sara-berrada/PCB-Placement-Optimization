"""Export the existing PCB benchmarks as traceable test-card snapshots.

Run from the repository root with ``python scripts/export_test_cards.py``.
The exported instances keep the data loader's schema and original values.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_loader import load_benchmark  # noqa: E402


SOURCE = ROOT / "data" / "raw" / "benchmarks"
DESTINATION = ROOT / "data" / "test_cards"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def validate(instance: dict, label: str) -> int:
    metadata = instance["metadata"]
    components = instance["components"]
    terminals = instance["terminals"]
    nets = instance["nets"]
    width, height = metadata["outline"]

    if width <= 0 or height <= 0:
        raise ValueError(f"{label}: invalid outline")
    if len(components) != metadata["num_blocks"]:
        raise ValueError(f"{label}: block count differs from source header")
    if len(terminals) != metadata["num_terminals"]:
        raise ValueError(f"{label}: terminal count differs from source header")
    if any(part["width"] <= 0 or part["height"] <= 0 for part in components):
        raise ValueError(f"{label}: non-positive component dimensions")

    ids = [part["id"] for part in components + terminals]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{label}: duplicate component or terminal ID")
    known = set(ids)
    if any(len(net) < 2 or len(net) != len(set(net)) or not set(net) <= known for net in nets):
        raise ValueError(f"{label}: invalid net membership")

    return sum(
        not (0 <= terminal["x"] <= width and 0 <= terminal["y"] <= height)
        for terminal in terminals
    )


def export_cards() -> list[dict]:
    sources = sorted(SOURCE.glob("*/*.block"))
    if not sources:
        raise FileNotFoundError(f"No benchmark .block files found in {SOURCE}")

    cards = []
    for block_path in sources:
        nets_path = block_path.with_suffix(".nets")
        if not nets_path.is_file():
            raise FileNotFoundError(f"Missing companion file: {nets_path}")

        label = f"{block_path.parent.name}/{block_path.stem}"
        instance = load_benchmark(block_path, nets_path)
        outside = validate(instance, label)
        card_path = DESTINATION / block_path.parent.name / f"{block_path.stem}.json"
        write_json(card_path, instance)
        cards.append({
            "id": label,
            "card": card_path.relative_to(DESTINATION).as_posix(),
            "source_block": block_path.relative_to(ROOT).as_posix(),
            "source_nets": nets_path.relative_to(ROOT).as_posix(),
            "source_block_sha256": sha256(block_path),
            "source_nets_sha256": sha256(nets_path),
            "card_sha256": sha256(card_path),
            "components": len(instance["components"]),
            "terminals": len(instance["terminals"]),
            "nets": len(instance["nets"]),
            "outline": instance["metadata"]["outline"],
            "terminals_outside_outline": outside,
        })

    cards.sort(key=lambda card: (card["id"].split("/")[0], card["components"], card["id"]))
    write_json(DESTINATION / "manifest.json", {
        "format_version": 1,
        "origin": "Existing GSRC and MCNC .block/.nets benchmark pairs",
        "cards": cards,
    })
    return cards


if __name__ == "__main__":
    exported = export_cards()
    print(f"Exported {len(exported)} test cards to {DESTINATION}")
