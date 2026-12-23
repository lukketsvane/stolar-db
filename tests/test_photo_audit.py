"""Reproduce the image review without republishing any museum photographs."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from katalog import photo_audit
from katalog.common import FACTS, by_id, hashfile, read_rows


class PhotoAudit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name)
        media = self.cache / "media"
        media.mkdir()
        self.rows = {}
        for key in ("second", "first"):
            file = media / (key + ".jpg")
            Image.new("RGB", (64, 97), (125, 99, 32)).save(file, comment=key.encode())
            self.rows[key] = dict(id=key, image_sha256=hashfile(file))
        self.assertEqual(photo_audit.audit(self.cache, self.rows.values()), (2, 1))
        self.photos = by_id(read_rows(self.cache / "photos.jsonl"))
        self.pairs = list(read_rows(self.cache / "photo_pairs.jsonl"))

    def test_decoded_pixels_and_preserved_references(self):
        self.assertNotEqual(self.rows["first"]["image_sha256"], self.rows["second"]["image_sha256"])
        self.assertTrue(self.pairs[0]["identical"])
        directory = self.cache / "snapshot"
        dst = self.cache / "target"
        for restore, cache in ((False, self.cache), (True, dst)):
            self.assertEqual(photo_audit.transfer(self.rows, cache, restore=restore, directory=directory), (2, 1))
        self.assertEqual({p.name for p in directory.iterdir()}, {"photos.jsonl.gz", "photo_pairs.jsonl.gz"})
        for f in ("photos.jsonl", "photo_pairs.jsonl"):
            self.assertEqual((self.cache / f).read_bytes(), (dst / f).read_bytes())
        self.assertFalse((dst / "media").exists())

    def test_duplicate_missing_inaccurate_or_stale(self):
        pair = self.pairs[0]
        for wrong in ([], [pair, pair], [dict(pair, distance=3)], [dict(pair, identical=False)],
                      [dict(pair, max_error=20)], [dict(pair, left="other")]):
            with self.assertRaises(ValueError):
                photo_audit.validate(self.rows, self.photos, wrong)
        for field, value in (("image_sha256", "a" * 64), ("phash", "bad"), ("image_width_px", 0)):
            photos = {**self.photos, "first": {**self.photos["first"], field: value}}
            with self.assertRaisesRegex(ValueError, "signature"):
                photo_audit.validate(self.rows, photos, self.pairs)

    def test_snapshot_matches_photographs(self):
        from katalog.inputs import select_snapshot
        rows, _ = select_snapshot()
        photos = by_id(read_rows(FACTS / "photos.jsonl.gz"))
        pairs = list(read_rows(FACTS / "photo_pairs.jsonl.gz"))
        photo_audit.validate(rows, photos, pairs)
        self.assertTrue(pairs)
