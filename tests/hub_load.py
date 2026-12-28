"""Exercise the distribution through the same high-level API used by Hub clients."""

import argparse
import json
from collections import Counter
from pathlib import Path

import datasets
from huggingface_hub import DatasetCard


def run(root):
    root = root.resolve()
    info = json.loads((root / "release.json").read_text(encoding="utf8"))
    card = DatasetCard.load(root / "README.md")
    names = {"objects", "models", "elevations", "creators", "measurements", "axis_checks"}
    assert {r["config_name"] for r in card.data.configs} == names
    assert datasets.get_dataset_default_config_name(str(root)) == "objects"
    assert set(datasets.get_dataset_config_names(str(root))) == names
    sizes = {"objects": info["objects"], "creators": info["credits"], "measurements": info["part_measurements"],
             "axis_checks": info["axis_checks"], "models": info["models"], "elevations": info["models"]}
    tables = {}
    for name, number in sizes.items():
        data = datasets.load_dataset(str(root), None if name == "objects" else name, split="train")
        assert len(data) == number
        tables[name] = data
        print(name, data.num_rows, "rows", data.num_columns, "columns", flush=True)
    objects = tables["objects"]
    ids = set(objects["id"])
    assert len(ids) == info["objects"]
    selected = [r["id"] for r in objects if r["has_3d"]]
    assert selected == list(tables["models"]["id"]) == list(tables["elevations"]["id"])
    for key in ("creators", "measurements", "axis_checks"):
        assert set(tables[key]["id"]) <= ids
    flagged = [r for r in tables["axis_checks"] if r["status"] != "consistent"]
    assert len(flagged) == info["flagged_axes"]
    assert len({r["id"] for r in flagged}) == info["flagged_dimensions"]
    heights = {r["id"]: r["value_cm"] for r in tables["measurements"] if r["kind"] == "seat_height"}
    assert len(heights) == info["seat_heights"]
    assert all(heights.get(r["id"]) == r["seat_height_cm"] for r in objects)
    assert dict(Counter(objects["institution"])) == info["institutions"]
    assert dict(Counter(objects["title_scope"])) == info["title_scopes"]
    assert dict(Counter(objects["measurement_scope"])) == info["measurement_scopes"]
    assert dict(Counter(tag for row in objects for tag in row["material_groups"])) == info["material_groups"]
    for i in (0, len(selected) // 2, len(selected) - 1):
        item = tables["elevations"][i]
        assert item["views"].size == (672, 224)
        assert item["silhouettes"].width == item["silhouettes"].height * 3
        assert (root / item["model_path"]).is_file()
    for r in tables["models"].select([0, len(selected) // 2, len(selected) - 1]):
        assert (root / r["preview_path"]).is_file()
        assert isinstance(r["makers"], list) and isinstance(r["shape_neighbors"], list)
    print("Default table, joins, images and model paths passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    run(args.folder)
