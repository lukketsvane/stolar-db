"""Object, photo and measurement joins for the Walters CC0 catalogue."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from katalog import fetch, views, walters
from katalog.catalogue import normalize
from katalog.common import FACTS, hashfile, read_rows
from katalog.unit_pairs import compare


class Walters(unittest.TestCase):
    def setUp(self):
        self.record = dict(ObjectID="40387", AccessionNumber="65.111", Title="Armchair in Louis XIV Style",
                           ObjectName="armchairs", ResourceURL=walters.PAGE + "65.111", Images="PL9_65.111_Fnt_BW_T91.jpg",
                           Dimensions="H: 48 9/16 × W: 27 15/16 × D: 34 1/16 in. (123.3 × 71 × 86.5 cm)",
                           Creators="6238", CollectionID="CHN", Culture="Chinese", Style="Louis XIV",
                           Medium="carved rosewood", Classification="Wood", Dynasty="Qing [Ch'ing] Dynasty",
                           CreditLine="Walters Art Museum, 1987, by purchase.",
                           DateBeginYear="1850", DateEndYear="1899", DateText="2nd half 19th century")
        name = self.record["Images"]
        self.photo = dict(ObjectID="40387", AccessionNumber="65.111", Filename=name, MediaType="Image",
                          ImageURL=walters.IMAGE + name, Rank="1")
        self.authors = {"6238": dict(id="6238", name="Chinese")}
        self.collections = {"CHN": dict(CollectionName="China  ")}

    def chair(self, **changes):
        return normalize(walters.observation(dict(self.record, **changes), [self.photo],
                                             self.authors, self.collections))

    def test_cultural_attribution_is_not_an_artist(self):
        row = self.chair()
        self.assertEqual((row["attribution"], row["culture"], row["makers"]), ("Chinese", "Chinese", []))
        self.assertEqual(row["accession_year"], 1987)
        self.assertEqual(row["collections"], ["China"])
        self.assertEqual((row["year_from"], row["year_to"]), (1850, 1899))
        self.assertEqual([x["status"] for x in compare(row)], ["consistent"] * 3)
        self.authors["6238"]["name"] = "Artist"
        with self.assertRaisesRegex(ValueError, "artist credit"):
            self.chair()

    def test_both_unit_systems_must_match(self):
        caption = self.record["Dimensions"]
        for text in (caption.replace("86.5", "89.5"), caption.replace("H:", "Seat height:"),
                     caption.replace("W:", "D:"), caption + " " + caption):
            with self.assertRaisesRegex(ValueError, "unit systems"):
                self.chair(Dimensions=text)

    def test_photo_rank_filename_credit_and_both_ids(self):
        row = self.chair()
        link, = views.candidates(row, (self.record, [self.photo]))
        self.assertEqual(link["image_rights"], views.CC0)
        self.assertEqual(link["source"], "WAM · media.csv")
        for changes in (dict(ObjectID="1"), dict(AccessionNumber="65.118"), dict(Rank="3"),
                        dict(ImageURL=link["image_url"] + "?size=large"), dict(MediaType="Video")):
            with self.assertRaises(ValueError):
                list(views.candidates(row, (self.record, [dict(self.photo, **changes)])))
        for photos in ([], [self.photo, self.photo]):
            with self.assertRaises(ValueError):
                walters.media(self.record, photos)
        for changes in (dict(image_url=link["image_url"].replace("65.111", "65.118")),
                        dict(image_rights=views.BY), dict(image_credit="unrelated")):
            self.assertFalse(views.matches(row, dict(link, **changes)))

    def test_reconstruction_uses_original_bytes_and_respects_existing_files(self):
        with TemporaryDirectory() as folder:
            for raw in read_rows(FACTS / "observations.jsonl.gz"):
                if raw["museum"] != "WAM":
                    continue
                row = normalize(raw)
                photo = Path(folder) / "media" / (row["id"] + ".jpg")
                for _ in range(2):
                    self.assertFalse(fetch.museum_photo(None, Path(folder), row, row["image_url"]))
                    self.assertEqual(hashfile(photo), row["image_sha256"])
                with self.assertRaisesRegex(ValueError, "differs"):
                    fetch.museum_photo(None, Path(folder), dict(row, image_sha256="0" * 64), row["image_url"])
                photo.write_bytes(b"other photo")
                with self.assertRaisesRegex(ValueError, "already exists"):
                    fetch.museum_photo(None, Path(folder), row, row["image_url"])
                self.assertEqual(photo.read_bytes(), b"other photo")

    def test_selected_objects_and_detail_views(self):
        rows = {r["id"]: normalize(r) for r in read_rows(FACTS / "observations.jsonl.gz")
                if r["museum"] == "WAM"}
        self.assertEqual(set(rows), {"WAM-18084", "WAM-28157", "WAM-40387"})
        for row in rows.values():
            walters.validate(row)
        tall = rows["WAM-28157"]
        self.assertEqual(tall["height_cm"], 209.55)
        self.assertEqual(tall["attribution"], "Venetian · French")
        pictures = views.index()[tall["id"]]["images"]
        self.assertGreaterEqual(len(pictures), 6)
        self.assertNotIn(tall["image_url"], [p["image_url"] for p in pictures])
        self.assertTrue(all(views.matches(tall, p) for p in pictures))
