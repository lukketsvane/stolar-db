"""Build a complete Hugging Face tree from the immutable release and local reviews."""

import argparse
from pathlib import Path

from .. import inputs, records, release
from ..common import read_rows
from . import card, catalogue, elevations, models, publish, tables


def build(source, folder, library, *, cache=None):
    folder, source = folder.resolve(), source.resolve()
    if folder.exists() or folder.is_relative_to(source):
        raise ValueError("Choose a new directory outside the reference release")
    if not library.is_file():
        raise FileNotFoundError(library)
    decisions = list(read_rows(models.REVIEWS))
    original = models.original(source)
    folder.mkdir(parents=True)
    print("Checked the original 2.0.0 catalogue and asset checksums", flush=True)
    rows = models.stage(source, folder, original, library.resolve(), decisions=decisions, cache=cache)
    print(f"Checked {len(rows):,} models and rebuilt their groups and shape matches", flush=True)
    data = catalogue.registry(rows, original)
    release.write_tables(folder, rows)
    inputs.write_json(folder / "stats.json", records.summary(rows))
    tables.write(folder, data)
    (folder / "TERMS.md").write_text(card.terms(), encoding="utf8")
    (folder / "README.md").write_text(card.render(tables.statistics(*data), rows), encoding="utf8")
    tables.check(folder, data)
    release.check_tables(folder, rows)
    print(f"Checked all table exports for {len(data[0]):,} objects", flush=True)
    elevations.combine(source, folder, rows, original, library.resolve())
    print("Checked every elevation, silhouette, image hash and projection", flush=True)
    release.validate_glbs(folder, rows)
    release.manifest(folder, rows, extra_files=tables.EXTRA)
    hashes, count, stats = publish.verify(folder)
    print(f"Verified {len(hashes):,} files, {stats['objects']:,} objects and {count:,} models", flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="A checked download of STOLAR 2.0.0")
    parser.add_argument("output", type=Path)
    parser.add_argument("--raster", type=Path, required=True)
    parser.add_argument("--feature-cache", type=Path, help="Optional external cache indexed by GLB SHA-256")
    args = parser.parse_args()
    build(args.source, args.output, args.raster, cache=args.feature_cache)


if __name__ == "__main__":
    main()
