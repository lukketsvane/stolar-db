"""A compact catalogue is a single HTML file with local code and images."""

import base64
import gzip
import io
import json
from pathlib import Path
import re
import tempfile
from unittest import TestCase

from PIL import Image

from katalog import portable, projections
from katalog.common import compressed, digest, dumps


class Portable(TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.web = Path(d.name)
        image = io.BytesIO()
        with Image.new("RGBA", (384, 384), (90, 45, 20, 120)) as im:
            im.save(image, format="WEBP")
        self.preview = self.web / "preview" / "CH" / "sample.webp"
        self.preview.parent.mkdir(parents=True)
        self.preview.write_bytes(image.getvalue())
        self.sample = "</script><script>fake()</script><!-- résumé & å"
        row = dict(id="sample", museum="CH", title=self.sample, preview_path="preview/CH/sample.webp",
                   preview_sha256=digest(image.getvalue()))
        self.rows = [row]
        self.mask = self.web / projections.path(row)
        self.mask.parent.mkdir(parents=True)
        with Image.new("1", (960, 320), 0) as mask:
            mask.save(self.mask)
        table = (dumps(row) + "\n").encode()
        self.data = compressed(table)
        (self.web / "catalogue.jsonl.gz").write_bytes(self.data)
        self.info = dict(entries=1, models={"sample": dict(silhouettes_sha256=digest(self.mask.read_bytes()))},
                         catalogue_sha256=digest(table), catalogue_gzip_bytes=len(self.data), terms=self.sample)

    def test_all_local_data_and_bundles(self):
        content = portable.render(self.web, self.rows, self.info)
        self.assertEqual(content, portable.render(self.web, self.rows, self.info))
        text = content.decode()
        self.assertNotIn(self.sample, text)
        self.assertNotIn("<script src", text)
        self.assertNotIn("<script defer", text)
        self.assertNotIn("url(assets/", text)
        self.assertNotIn('"stolar.svg"', text)
        self.assertIn("fflate-LICENSE.txt", text)
        self.assertIn("draco-LICENSE.txt", text)
        self.assertIn("literata-LICENSE.txt", text)
        self.assertIn("data:font/woff2;base64,", text)
        self.assertEqual(text.count("</script>"), 5)
        data = json.loads(re.search(r'id="stolar-compact">([^<]+)</script>', text)[1])
        self.assertEqual(data["info"], self.info)
        self.assertEqual(json.loads(gzip.decompress(base64.b64decode(data["table"]))), self.rows[0])
        thumb, mask = map(base64.b64decode, data["images"]["sample"])
        self.assertEqual(mask, self.mask.read_bytes())
        with Image.open(io.BytesIO(thumb)) as im:
            self.assertEqual(im.size, (portable.EDGE, portable.EDGE))
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.format, "WEBP")

    def test_checks_assets_before_embedding(self):
        for path, label in ((self.preview, "preview"), (self.mask, "silhouette"),
                            (self.web / "catalogue.jsonl.gz", "catalogue")):
            original = path.read_bytes()
            path.write_bytes(original + b"!")
            with self.assertRaisesRegex(ValueError, label):
                portable.payload(self.web, self.rows, self.info)
            path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Incomplete model list"):
            portable.payload(self.web, self.rows, dict(self.info, entries=2))
        with self.assertRaisesRegex(ValueError, "Bad source preview"):
            portable.thumbnail(self.mask.read_bytes())
