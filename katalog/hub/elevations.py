"""Reuse the exact released WebP strips and masks, rendering only new GLBs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .. import publish
from ..common import by_id, digest


def decoded(file, schema=None):
    import pyarrow.parquet as pq

    with pq.ParquetFile(file) as table:
        if schema is not None and not table.schema_arrow.equals(schema, check_metadata=True):
            raise ValueError("Unexpected elevation table")
        for batch in table.iter_batches(batch_size=64, use_threads=False):
            yield from batch.to_pylist()


def hashes(rows):
    return {r["id"]: (digest(r["views"]["bytes"]), digest(r["silhouettes"]["bytes"])) for r in rows}


def assemble(source, folder, rows, original, extra):
    """Merge in ID order. Only PyArrow is required to restore a signed release."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    file = folder / publish.ELEVATIONS
    if file.exists():
        raise FileExistsError(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    spec = pq.read_schema(source / publish.ELEVATIONS)
    records = by_id(decoded(source / publish.ELEVATIONS, spec))
    if records.keys() != original.keys():
        raise ValueError("The view set differs from the reference catalogue")
    new = by_id(decoded(extra, spec)) if extra else {}
    if set(new) != {r["id"] for r in rows} - records.keys():
        raise ValueError("Unexpected or missing new elevations")
    records.update(new)
    signed = {}
    with pq.ParquetWriter(file, spec, compression="zstd", compression_level=3,
                          use_dictionary=False, write_statistics=False) as writer:
        for start in range(0, len(rows), 64):
            batch = []
            for row in rows[start:start + 64]:
                item = records[row["id"]]
                for k in item.keys() - {"photo_group_id", "views", "silhouettes",
                                       "views_sha256", "silhouettes_sha256"}:
                    if item[k] != row[k]:
                        raise ValueError(f"Changed {k} in elevation of {row['id']}")
                batch.append(dict(item, photo_group_id=row["photo_group_id"]))
            signed.update(hashes(batch))
            writer.write_table(pa.Table.from_pylist(batch, schema=spec))
    return signed


def combine(source, folder, rows, original, library):
    from .. import elevations

    additions = [r for r in rows if r["id"] not in original]
    with TemporaryDirectory() as tmp:
        extra = None
        if additions:
            extra = Path(tmp) / "new.parquet"
            expected = elevations.write(folder, additions, extra, library)
            elevations.check(extra, additions, expected)
        signed = assemble(source, folder, rows, original, extra)
    elevations.check(folder / publish.ELEVATIONS, rows, signed)
