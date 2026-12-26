"""Provenance, image eligibility and the distinction between photos and objects."""

import unittest
from xml.etree import ElementTree

from katalog import views
from katalog.common import FACTS, by_id, read_rows
from katalog.inputs import select_snapshot


def sample():
    return dict(id="MET-42", museum="MET", source_id="42", accession="X.2", image_credit="The Met",
                image_url="https://images.metmuseum.org/CRDImages/ad/web-large/a.jpg",
                image_rights=views.CC0, image_sha256="a" * 64, pixel_sha256="b" * 64, phash="0" * 16)


def met():
    raw = dict(objectID=42, accessionNumber="X.2", isPublicDomain=True,
               additionalImages=["https://images.metmuseum.org/CRDImages/ad/original/figure 1.jpg"])
    link, = views.candidates(sample(), raw)
    return dict(link, sha256="d" * 64, pixel_sha256="e" * 64, phash="f" * 16, width_px=500, height_px=600)


class MuseumPhotos(unittest.TestCase):
    def test_hamburg_detail_is_distinct_and_bound_to_same_object_and_credit(self):
        from katalog import hamburg
        row = dict(sample(), id="MKG-mkg-e00120899", museum="MKG", accession="2014.462",
                   source_id="mkg-e00120899", image_credit=hamburg.MUSEUMS["MKG"])
        fragment = f"""<resourceSet lido:sortorder="2"><resourceRepresentation lido:type="thumbnail">
            <linkResource>http://example.org/thumb</linkResource></resourceRepresentation>
            <resourceRepresentation lido:type="provided_image">
              <linkResource>http://resources.digicult-museen.net/dam/provided_image/m123</linkResource>
            </resourceRepresentation>
            <rightsResource><rightsType><conceptID>{views.CC0}</conceptID></rightsType></rightsResource>
          </resourceSet>"""
        raw = ElementTree.fromstring(f"""<row xmlns:lido="http://www.lido-schema.org">
           <recordID>mkg-e00120899</recordID><workID>2014.462</workID>
           {fragment.replace('sortorder="2"', 'sortorder="1"')}{fragment}</row>""")
        link, = views.candidates(row, raw)
        self.assertEqual(link["source"], "MKG · resourceSet")
        self.assertEqual(link["image_url"], "https://resources.digicult-museen.net/dam/provided_image/m123")
        self.assertTrue(views.matches(row, link))
        self.assertFalse(views.matches(row, dict(link, image_url=link["image_url"] + "?x=1")))
        self.assertFalse(views.matches(row, dict(link, image_url=link["image_url"].replace("net/", "net.test/"))))
        for change in (dict(image_credit="Other"), dict(image_rights=hamburg.BY)):
            self.assertFalse(list(views.candidates(dict(row, **change), raw)))
        for change in (dict(source_id="mkg-other"), dict(accession="B")):
            with self.assertRaises(ValueError):
                list(views.candidates(dict(row, **change), raw))

    def test_national_museum_links_require_manifest_and_individual_credit(self):
        key = "OK-00042"
        page = "https://www.nasjonalmuseet.no/samlingen/objekt/" + key
        row = dict(sample(), id=key, museum="NM", source_id=key, accession=key,
                   museum_url=page, image_rights=views.NM_TERMS, image_credit="First photo")
        original = key + " 02.tif"
        image = dict(originalFile=original, photocredit=["Museum / Photographer"], panorama=False,
                     is360=False, isGigapixel=False, manifestUrl=views.NM_IIIF + original + "/info.json")
        bad = [dict(image, is360=True), dict(image, isGigapixel=True), dict(image, panorama=True),
               dict(image, originalFile="other.tif"), dict(image, photocredit=[]),
               dict(image, manifestUrl=None), dict(image, manifestUrl="https://example.org/info.json")]
        raw = dict(info={"@id": page}, attrs={"Inventarnr.": {"value": key}}, images=[*bad, image])
        link, = views.candidates(row, raw)
        self.assertEqual(link["image_credit"], "Museum / Photographer")
        self.assertEqual(link["source"], "NM · images")
        self.assertEqual(link["image_url"], views.NM_IIIF + "OK-00042+02.tif/full/1024,/0/default.jpg")
        for name in ["../01.tif", "%2f01.tif", "01.jpg", "01.tif&other=2", "01..tif", "other/01.tif"]:
            self.assertFalse(views.matches(row, dict(link, image_url=views.NM_IIIF + name + views.NM_SIZE)))
        self.assertFalse(views.matches(row, dict(link, image_rights=views.CC0)))
        for change in [dict(source_id="A"), dict(museum_url=page + "1"), dict(accession="B")]:
            with self.assertRaises(ValueError):
                list(views.candidates(dict(row, **change), raw))

    def test_smithsonian_media_requires_individual_cc0_and_matching_assets(self):
        for museum, (unit, prefix) in views.SI_UNITS.items():
            row = dict(sample(), museum=museum, source_id=unit.lower() + "_12", image_credit="Collection")
            asset = prefix + "-CHA788_01"
            image = dict(id="media:" + asset, type="Images", usage={"access": "CC0"},
                         content=views.SI_IMAGES + asset)
            others = [
                dict(image, type="Video"), dict(image, usage=None), dict(image, usage={"access": "Restricted"}),
                dict(image, id="media:" + prefix + "-other"), dict(image, content=image["content"] + "&x=1"),
                dict(image, id="media:other-01", content=views.SI_IMAGES + "other-01"),
                dict(image, content="https://example.org/?id=" + asset), dict(image, id=asset),
            ]
            details = dict(unit_code=unit, record_ID=row["source_id"], data_source="Collection",
                           online_media={"media": [image, *others]})
            content = dict(descriptiveNonRepeating=details,
                           freetext={"identifier": [{"label": "Object number", "content": row["accession"]}]})
            raw = {"content": content}
            result, = views.candidates(row, raw)
            self.assertEqual(result["image_url"], image["content"] + "&max=950")
            self.assertEqual(result["source"], museum + " · online_media")
            self.assertTrue(views.matches(row, result))
            for changed in [dict(image_url=result["image_url"] + "&max=3000"),
                            dict(image_rights=views.BY), dict(image_credit="Other"),
                            dict(source="VA · images")]:
                self.assertFalse(views.matches(row, dict(result, **changed)))
            self.assertEqual(list(views.candidates(dict(row, image_rights=views.BY), raw)), [])
            for attr in ["accession", "source_id", "image_credit"]:
                with self.assertRaises(ValueError):
                    list(views.candidates(dict(row, **{attr: "different"}), raw))
            details["unit_code"] = "OTHER"
            with self.assertRaises(ValueError):
                list(views.candidates(row, raw))

    def test_met_link_is_source_bound(self):
        row = sample()
        extra = met()
        self.assertEqual(extra["image_url"], "https://images.metmuseum.org/CRDImages/ad/web-large/figure%201.jpg")
        self.assertEqual(extra["source"], "MET · additionalImages")
        raw = dict(objectID=42, accessionNumber="X.2", isPublicDomain=False, primaryImageSmall=row["image_url"])
        self.assertEqual(list(views.candidates(row, raw)), [])
        for change in [dict(objectID=41), dict(accessionNumber="X.3")]:
            with self.assertRaises(ValueError):
                list(views.candidates(row, {**raw, **change}))
        for change in (dict(image_url=extra["image_url"] + "#foo"), dict(image_rights=views.BY),
                       dict(image_url=extra["image_url"].replace("org/", "org.example/")),
                       dict(image_url=extra["image_url"].replace("web-large", "%2e%2e")),
                       dict(image_credit="Someone else"), dict(source="CMA · alternate_images")):
            self.assertFalse(views.matches(row, {**extra, **change}))

    def test_victoria_checks_sensitive_flag_credit_and_accession(self):
        row = dict(sample(), museum="VA", id="O42", source_id="O42", image_rights=views.VA_TERMS)
        images = dict(_images_meta=[
            dict(assetRef="A1", copyright="© V&A", sensitiveImage=False),
            dict(assetRef="A2", copyright="Credit", sensitiveImage=True),
            dict(assetRef="A3", copyright="Credit"),
            dict(assetRef="A4", sensitiveImage=False),
            dict(assetRef="OTHER", copyright="Credit", sensitiveImage=False),
            dict(assetRef="../invalid", copyright="Credit", sensitiveImage=False),
        ])
        source = dict(record=dict(systemNumber="O42", accessionNumber="X.2",
                                  images=["A1", "A2", "A3", "A4", "../invalid"]), meta=dict(images=images))
        photo, = views.candidates(row, source)
        self.assertEqual(photo["image_credit"], "© V&A")
        self.assertEqual(photo["image_rights"], views.VA_TERMS)
        self.assertEqual(photo["image_url"], "https://framemark.vam.ac.uk/collections/A1/full/!800,800/0/default.jpg")
        self.assertFalse(views.matches(row, dict(photo, image_rights=views.CC0)))
        self.assertFalse(views.matches(row, dict(photo, image_url=photo["image_url"] + "?other")))
        with self.assertRaisesRegex(ValueError, "Wrong source"):
            list(views.candidates(dict(row, accession="Other"), source))

    def test_cleveland_requires_cc0_and_accession_path(self):
        row = dict(sample(), museum="CMA", id="CMA-42", image_credit="Cleveland Museum of Art")
        url = "https://openaccess-cdn.clevelandart.org/X.2/X.2_alt1_web.jpg"
        raw = dict(id=42, accession_number="X.2", share_license_status="CC0", alternate_images=[
            {"web": {"url": url}}, {"web": {"url": url.replace("X.2", "X.3")}}, {"web": None}])
        item, = views.candidates(row, raw)
        self.assertTrue(views.matches(row, item))
        self.assertFalse(views.matches(dict(row, accession="X.3"), item))
        self.assertEqual(list(views.candidates(row, dict(raw, share_license_status="other"))), [])
        primary = {"web": {"url": url.replace("_alt1", "")}}
        first, second = views.candidates(row, dict(raw, images=primary))
        self.assertEqual(first["source"], "CMA · images")
        self.assertEqual(first["image_url"], primary["web"]["url"])
        self.assertEqual(second, item)
        ref = dict(row, image_url=url)
        photo = dict(image_sha256="a", pixel_sha256="b", phash="0000")
        other = dict(first, sha256="c", pixel_sha256="d", phash="ffff")
        self.assertEqual(views.distinct(ref, photo, [other, dict(item, sha256="a", pixel_sha256="b", phash="0000")]), [other])

    def test_finna_uses_own_credit_and_exact_image_index(self):
        row = dict(sample(), museum="FI", id="FI-x.4", source_id="x.4", institution="Museo")
        url = "https://www.finna.fi/Cover/Show?source=Solr&id=x.4&index=1&size=large"
        image = dict(url=url, rights={"copyright": "CC BY 4.0", "rightsHolders": [{"name": "Kuvaaja"}]})
        raw = dict(id="x.4", rawData={"identifier": ["X.2"]}, institutions=[{"value": "Museo"}],
                   collections=["Esineet"], imagesExtended=[{}, image, image,
                       dict(image, url=url.replace("index=1", "index=3"), rights={"copyright": "CC BY-NC"})])
        raw["imagesExtended"].extend(
            dict(image, url=url.replace("index=1", f"index={i}"), name=name)
            for i, name in enumerate(["NBA99050_108_4.jpg", "NBA99050_228_1_2.jpg"], 4)
        )
        raw["imagesExtended"][1]["name"] = "99050_108.jpg"
        item, = views.candidates(row, raw)
        self.assertEqual(item["image_credit"], "Kuvaaja · Museo · Esineet")
        self.assertEqual(item["image_rights"], views.BY)
        for wrong in (url + "&index=1", url.replace("x.4", "x.5"), url.replace("index=1", "index=0"),
                      url.replace("/Cover/Show", "/Cover/ShowMore"), url.replace("large", "small")):
            self.assertFalse(views.matches(row, dict(item, image_url=wrong)))

    def test_finna_retains_original_licence_and_credit_after_a_switch(self):
        url = "https://www.finna.fi/Cover/Show?source=Solr&id=x.4&index=0&size=large"
        new = url.replace("index=0", "index=2")
        row = dict(sample(), museum="FI", id="FI-x.4", source_id="x.4", institution="Museo", image_url=new)
        copyright = {"copyright": "CC BY 4.0", "rightsHolders": [{"name": "Studio"}]}
        raw = dict(id="x.4", rawData={"identifier": ["X.2"]}, institutions=[{"value": "Museo"}],
                   collections=["Esineet"], imagesExtended=[dict(url=url, rights=copyright), {},
                                                          dict(url=new, rights={"copyright": "CC0"})])
        first, other = views.candidates(row, raw)
        self.assertEqual(first["image_url"], url)
        self.assertEqual(first["image_credit"], "Studio · Museo · Esineet")
        self.assertEqual(first["image_rights"], views.BY)
        self.assertEqual(other["image_rights"], views.CC0)
        for invalid in (url, new.replace("x.4", "x.5"), new + "&index=1", new + "#part",
                        new.replace("www.finna.fi", "example.net"), new.replace("index=2", "index=02")):
            self.assertFalse(views.matches(dict(row, image_url=invalid), first))
        self.assertFalse(views.matches(row, dict(first, image_url=url.replace("index=0", "index=00"))))

    def test_deduplication_tracks_replacement_photos(self):
        row, extra = sample(), met()
        for change in (dict(image_url=row["image_url"]), dict(sha256=row["image_sha256"]),
                       dict(pixel_sha256=row["pixel_sha256"]), dict(phash="000000000000001f")):
            image = {**extra, **change}
            self.assertEqual(views.distinct(row, row, [image]), [])
            with self.assertRaisesRegex(ValueError, "Repeated"):
                views.distinct(row, row, [image], strict=True)
        record = dict(id=row["id"], accession=row["accession"], source_id=row["source_id"], images=[extra, extra])
        lookup = {row["id"]: record}
        self.assertEqual(views.for_chair(row, row, lookup), [extra])
        self.assertEqual(views.for_chair(dict(row, image_url=extra["image_url"]), row, lookup), [])
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            views.for_chair(dict(row, accession="X.3"), row, lookup)

    def test_all_frozen_links_match_catalogue_and_photo(self):
        rows, _ = select_snapshot()
        photos = by_id(read_rows(FACTS / "photos.jsonl.gz"))
        index = views.index()
        self.assertGreater(len(index), 0)
        self.assertTrue(index.keys() <= rows.keys())
        for key, record in index.items():
            self.assertTrue(record["images"])
            output = views.for_chair(rows[key], photos[key], index)
            self.assertEqual(output, views.distinct(rows[key], photos[key], output, strict=True))
            self.assertEqual(record["accession"], rows[key]["accession"])
            for image in output:
                self.assertTrue(views.matches(rows[key], image))
                self.assertGreaterEqual(min(image["width_px"], image["height_px"]), 125)
