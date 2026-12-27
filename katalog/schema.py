"""A single, documented type contract for JSONL, Parquet, CSV and SQLite."""

from . import acquisition, features, history
from .catalogue import MATERIALS, TYPES

FOOT_CORNERS = ("-X -Z", "-X +Z", "+X -Z", "+X +Z")
FRAME_REPAIRS = {"stretchers_mm": "stretcher", "back_rails_mm": "back_rail",
                 "uprights_mm": "upright", "armrests_mm": "armrest"}
VERSION = "2.0.0"
REPOSITORY = "https://github.com/lukketsvane/stolar-db"
TAG = "stolar-v" + VERSION
FILES_REF = TAG + "-files"
DOWNLOAD = f"https://raw.githubusercontent.com/lukketsvane/stolar-db/{FILES_REF}/"
GALLERY = f"{REPOSITORY}/archive/refs/tags/{TAG}-gallery.zip"
DATASET = "STOLAR"
RELEASE = REPOSITORY + "/releases/tag/" + TAG
SHA256 = r"^[0-9a-f]{64}$"
IDENTIFIER = r"^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$"
SEATING = ("pair", "set", "ensemble")
CATALOGUE_KINDS = (*SEATING, "parent", "inventory")
CATALOGUE_BASES = ("museum_link", "title", "shared_parent", "accession")
MATCH_BASES = ("identifier", "name_dates", "name_context", "date_variants")
SEARCH_KINDS = ("wood", "substance", "technique", "style", "place", "feature")
COLOUR_FAMILIES = ("black", "grey", "white", "brown", "beige", "red", "orange", "yellow",
                   "green", "teal", "blue", "purple", "pink")
MAX_COLOURS = 4
GROUP_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


def string(description, *, optional=False, pattern=None):
    column = dict(type=["string", "null"] if optional else "string",
                  minLength=1, description=description)
    if pattern:
        column["pattern"] = pattern
    return column


def choice(description, values):
    return dict(type="string", enum=list(values), description=description)


def numeric(description, *, integer=False, optional=False, minimum=0, maximum=None):
    t = "integer" if integer else "number"
    col = dict(type=[t, "null"] if optional else t, description=description)
    if minimum is not None:
        col["minimum"] = minimum
    if maximum is not None:
        col["maximum"] = maximum
    return col


def year(description):
    return numeric(description, integer=True, optional=True, minimum=-5000, maximum=2026)


def flag(description):
    return dict(type="boolean", description=description)


def link(description, *, optional=False):
    return string(description, pattern=r"^https://[^/\s]+(?:/[^ \t\r\n]*)?$", optional=optional)


def checksum(description, *, optional=False):
    return string(description, pattern=SHA256, optional=optional)


def array(description, item=None, *, required=False):
    return dict(type="array", items=item or {"type": "string", "minLength": 1}, description=description,
                minItems=1 if required else 0)


def record(fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def named(kind):
    return record(dict(
        name=string(kind + " as catalogued."),
        role=string("Relationship stated by the source.", optional=True),
        authority=string("Source-local authority ID or external identifier.", optional=True),
        qualifier=string("Short attribution qualifier when supplied.", optional=True),
    ))


MORPHOLOGY = {
    "model_volume_m3": numeric("Signed volume enclosed by the full GLB in cubic metres. Model-derived."),
    "hull_volume_m3": numeric("Volume of the convex hull of all full-resolution GLB vertices in cubic metres."),
    "hull_box_fraction": numeric("Convex hull volume divided by axis-aligned bounding box volume.", maximum=1),
    "model_hull_fraction": numeric("Enclosed model volume divided by convex hull volume.", maximum=1),
    "sphericity": numeric("Surface area of an equal-volume sphere divided by model surface area.", maximum=1),
    "inertia_ratio": numeric("Smallest divided by largest centroidal principal moment of inertia, "
                             "assuming uniform density throughout the model.", maximum=1),
    **{f"model_centroid_{axis}_cm": numeric(
        f"Volume centroid of the model along {axis.upper()} in cm from the centre of the base of its bounding box. "
        "The real chair's centre of mass depends on its materials and construction.",
        minimum=0 if axis == "y" else None) for axis in "xyz"},
    "upward_area_fraction": numeric("Share of total model area with outward unit normal Y above 0.8.", maximum=1),
    "downward_area_fraction": numeric("Share of total model area with outward unit normal Y below −0.8.", maximum=1),
    "vertical_area_fraction": numeric("Near-vertical faces as a fraction of total model surface area. "
                                      "Absolute Y of each outward unit normal is below 0.3.", maximum=1),
}

COLUMNS = {
    "id": string("Stable STOLAR identifier. Historical NM and VA identifiers are unchanged.", pattern=IDENTIFIER),
    "museum": string("Source collection code. FI denotes the Finna aggregator, CH denotes Cooper Hewitt.",
                     pattern=r"^[A-Z]{2,8}$"),
    "institution": string("Holding institution or the named source museum."),
    "source_id": string("Identifier used in the source catalogue."),
    "accession": string("Original inventory number as text, including leading zeroes and punctuation."),
    "title": string("Museum title or, for untitled objects, the museum object term."),
    "alternative_titles": array("Other catalogue titles and language variants from the museum."),
    "object_type": string("Source object term or object designation."),
    "type": choice("Normalized seating type in Nynorsk.", TYPES.values()),
    "type_en": choice("English equivalent of the primary type. Defaults to chair without a more specific term.", TYPES),
    "type_terms": array(
        "Specific types evidenced by the museum record. First entry determines the primary type. "
        "Includes secondary types, such as armchair for a folding armchair. Empty for a generic chair.",
        record(dict(label_en=choice("English seating term.", [name for name in TYPES if name != "chair"]),
                    label_nn=choice("Nynorsk seating term.", [name for key, name in TYPES.items() if key != "chair"]),
                    source_field=choice("Field containing the source phrase.",
                                        ["title", "object_type", "part_types", "alternative_titles", "keywords"]),
                    matched_text=string("Exact field value supporting this label, including the original case.")))),
    "collections": array("Names or source codes of departmental or collection affiliations."),
    "production_type": string("Source production category, such as prototype or limited edition.", optional=True),
    "part_numbers": array("Additional part numbers supplied by the museum. Keep punctuation and case."),
    "part_types": array("Terms for parts of the accession. The order does not correspond to part_numbers."),
    "other_numbers": array("Other recorded identifiers, including superseded numbers. Consult kind.",
                           record(dict(number=string("Original identifier."),
                                       kind=string("Identifier type.", optional=True)))),
    "marks": array(
        "Selected short museum entries for inscriptions, labels, stamps, signatures or former inventory "
        "numbers. A museum entry can describe a mark or transcribe it. It does not establish authorship.",
        record(dict(
            source_field=string("Source field in the museum record."),
            source_position=numeric("Zero-based source item, note or line number. Zero for a single field.",
                                    integer=True),
            text=string("Short catalogue reading or description. Original language and uncertainty retained."),
            kind=string("Museum term for the mark.", optional=True),
            location=string("Reported position on the object.", optional=True),
            method=string("Technique recorded for this mark.", optional=True),
            language=string("Language term supplied by the museum.", optional=True),
            note=string("Short descriptive detail associated with the same mark.", optional=True),
        ))),
    "related_objects": array("Other museum objects explicitly linked by the source, including objects outside "
                             "this release. A relationship need not be reciprocal.",
                             record(dict(source_id=string("Related object's source ID."),
                                         accession=string("Accession label at the source of the link.", optional=True),
                                         relation=string("Relationship term, when stated.", optional=True),
                                         url=link("Related object's museum page.")))),
    "catalogue_groups": array(
        "Groups with at least two objects in this release. A common parent or accession stem alone "
        "makes no claim that objects were designed together.",
        record(dict(
            group_id=string("Release-local key made from the kind and the lowest included object ID.",
                            pattern=IDENTIFIER),
            kind=choice("Pair, set or ensemble, shared parent record, or inventory series.", CATALOGUE_KINDS),
            basis=choice("Direct catalogue links, reviewed titles and accessions, a shared Part of "
                         "target or a literal accession prefix.", CATALOGUE_BASES),
            members=numeric("Objects represented here. The museum may hold more.", integer=True, minimum=2),
            reference=string("Museum relationship term, member's title, parent source ID or shared number stem."),
        ))),
    "associated_entities": array("People, institutions, places, events or cultures linked to the object "
                                 "in the catalogue. Read the role separately from production credits.",
                                 record(dict(name=string("Source label."),
                                             kind=choice("Kind of association.", ("agent", "place", "event", "culture")),
                                             role=string("Source relationship. Finnish käyttö denotes use."),
                                             authority=string("Museum-local authority ID.", optional=True)))),
    "history_events": array("Documented periods of use and exhibitions, separate from object dating.",
                            record(dict(
                                kind=choice("Use of the object or a public exhibition.", ["use", "exhibition"]),
                                title=string("Exhibition title from the source.", optional=True),
                                source=choice("Catalogue event or field.", history.SOURCES),
                                source_id=string("Exhibition ID scoped to the source.", optional=True, pattern=r"^\d+$"),
                                date_label=string("Original display date or the museum opening date.", optional=True),
                                date_kind=choice("The type of date. Text retains an uncertain or complex period "
                                                 "without inferring year bounds.", history.KINDS),
                                year_from=year("Stated first year, year of use or year of opening."),
                                year_to=year("Stated final year or year of use. An opening alone supplies no end."),
                                start_date=string("Exact start or opening day, ISO 8601.", optional=True,
                                                  pattern=r"^\d{4}-\d{2}-\d{2}$"),
                                end_date=string("Exact last day, ISO 8601.", optional=True,
                                                pattern=r"^\d{4}-\d{2}-\d{2}$")))),
    "bibliography": array("Short references supplied by the museum. One entry per recorded citation.",
                          record(dict(citation=string("Reference in plain text."),
                                      locator=string("Page, figure, lot or other source detail.", optional=True),
                                      url=link("Publication link from the catalogue.", optional=True),
                                      authority=string("Museum bibliography identifier.", optional=True)))),
    "keywords": array("Topics, classifications and terms from the source."),
    "term_links": array("Controlled terms as supplied by each source. One row per label and language. "
                        "A shared spelling need not indicate a shared concept.",
                        record(dict(
                            label=string("Original term in the indicated language."),
                            language=string("Language tag when explicitly provided.", optional=True,
                                            pattern=r"^[a-z]{2,3}(-[A-Za-z0-9]+)*$"),
                            kind=choice("Use of this term on this object.",
                                        ["subject", "category", "object_type", "material", "technique", "style",
                                         "maker_role"]),
                            authority=string("Local term ID or source concept URI. V&A IDs are museum-local.",
                                             optional=True),
                            aat_id=string("Getty Art & Architecture Thesaurus ID linked by the museum.",
                                          optional=True, pattern=r"^[0-9]+$"),
                            wikidata_id=string("Wikidata item for the concept.", optional=True,
                                               pattern=r"^Q[1-9][0-9]*$"),
                        ))),
    "museum_url": link("Object page at the holding institution or collection portal."),
    "record_url": link("Source record, collection API or persistent identifier."),
    "object_authorities": array("Other identifiers for the same museum object."),
    "record_created": string("Date of catalogue record creation, distinct from making or acquisition.",
                             optional=True, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    "record_modified": string("Last update date supplied by the source, ISO 8601.", optional=True,
                              pattern=r"^\d{4}-\d{2}-\d{2}$"),
    "accession_year": year("Year of accession or acquisition explicitly recorded by the museum."),
    "acquisition_method": dict(string(
        "Method stated in the acquisition field or an explicit museum credit. "
        "Unspecified, ambiguous and conflicting accounts are left blank.", optional=True),
        enum=[*acquisition.METHODS, None]),
    "acquisition_statement": string(
        "Original Dutch Verwerving field on the Rijksmuseum object page, including date precision. "
        "For other institutions consult credit_line.", optional=True),
    "credit_line": string("Acquisition or collection credit from the source.", optional=True),
    "object_rights": string("Rights notice for the catalogued work as reported by the museum. "
                            "Separate from image terms. Null means no notice recorded here.", optional=True),
    "object_rights_holders": array("Named rights holders for the work, when explicitly indexed by the source."),
    "dating": string("Display dating. See source_dating and date_note for conflicts."),
    "year_from": year("Lower search bound, negative for BCE. May be null for an upper-bound-only date."),
    "year_to": year("Upper search bound, negative for BCE. May be null for a lower-bound-only date."),
    "date_kind": choice("How to read the dating, including uncertainty and open intervals.",
                        ["year", "range", "period", "approximate", "lower_bound", "upper_bound"]),
    "date_source": string("Source field or event used for the displayed chronology."),
    "source_dating": string("Original museum dating label or era term, preserved even if contradicted."),
    "source_year_from": year("Lower year in the source extract before reconciliation, including v1 for NM."),
    "source_year_to": year("Upper year in the source extract before reconciliation, including v1 for NM."),
    "date_note": string("Explicit rule used to resolve conflicting dates, if any.", optional=True),
    "date_events": array("Design, production and component dates. Finna's valmistus means production and suunnittelu design. "
                         "The Met distinguishes chair frames and woodwork from upholstery, textiles and weaving. "
                         "V&A · briefDescription quotes a differing date without assigning year bounds.",
                         record(dict(label=string("Source date text."),
                                     role=string("Event or source of the quoted date.", optional=True),
                                     year_from=year("Earliest event year."), year_to=year("Latest event year."),
                                     qualifier=string("Source uncertainty.", optional=True)))),
    "makers": array("Named contributors only. Names can identify people or organizations. "
                    "STOLAR:KANTO: identifies editorial links to the National Library of Finland.", named("Maker name")),
    "maker_matches": array(
        "Editorial links between selected credits in different source catalogues. "
        "A link identifies a contributor. Keep the role and uncertainty of the original credit.",
        record(dict(
            credit_position=numeric("Zero-based index into makers on this row.", integer=True),
            group_id=string("Stable STOLAR group for a person or firm.", pattern=GROUP_PATTERN),
            display_name=string("Shared name for search. The museum wording stays in makers."),
            basis=choice("Evidence used in review. identifier means a shared ULAN or Wikidata ID. "
                         "name_dates uses matching life or activity dates. name_context uses object details "
                         "and roles. date_variants flags differing dates for the same contributor.", MATCH_BASES)))),
    "maker_profiles": array(
        "Linked authority records in first-credit order. Join by museum and makers.authority. "
        "For roles, scope and attribution qualifiers consult makers.",
        record(dict(
            authority=string("Join key within the source collection. STOLAR:KANTO: marks an editorial match."),
            name=string("Display name from the authority record."),
            kind=choice("Type of contributor when distinguished by the source.",
                        ["person", "organisation", "group", "unknown"]),
            dates=string("Life, activity or company dates, sometimes with place or period qualifiers. "
                         "An open end means that the corresponding date was not supplied.", optional=True),
            nationality=string("National or geographic attribution given for the maker.", optional=True),
            occupation=string("Profession or trade in the authority record, distinct from the object role.",
                              optional=True),
            aliases=array("Other name forms recorded by the source, including inverted names."),
            wikidata_id=string("Wikidata identifier linked by the museum.", pattern=r"^Q[1-9]\d*$", optional=True),
            ulan_id=string("Getty Union List of Artist Names identifier linked by the museum.",
                           pattern=r"^\d+$", optional=True),
            url=link("Source of these details, including KANTO for linked Finnish contributors."),
        )),
    ),
    "maker_status": choice("Availability of named contributors.",
                           ["named", "anonymous", "unidentified", "unrecorded"]),
    "attribution": string("Source wording for attribution, including possible or former attributions.",
                          optional=True),
    "culture": string("Cultural attribution, separate from an explicit place.", optional=True),
    "places": array("Origin, design, manufacture or source geography, including alternatives. Consult the roles."),
    "location_status": choice("Availability of geographical or cultural attribution.",
                              ["recorded", "culture_only", "unrecorded"]),
    "place_roles": array("Distinct place relationships in the catalogue."),
    "place_relations": array("Place terms with source associations and identifiers where known.", named("Place")),
    "geographic_terms": array("Other source index terms, which may include use, acquisition or discovery."),
    "medium": string("Materials and techniques statement, or joined material terms. MV terms are transcribed from physicalDescription. FI rows with materials_source = medium use verified phrases from the museum's LIDO object description."),
    "materials": array("Source terms or clauses from the medium statement.", required=True),
    "materials_source": choice("Origin of the materials list.", ["indexed", "medium"]),
    "material_authorities": array("Source-local material identifiers and their original labels.",
                                  record(dict(name=string("Material label."), authority=string("Identifier.")))),
    "material_groups": array("Search facets derived from source terms. One chair can have several groups.",
                             choice("Material group.", MATERIALS), required=True),
    "techniques": array("Techniques explicitly indexed by the source."),
    "search_terms": array(
        "Bilingual index of wood types and trade names, other materials, techniques, styles, places and furniture features. A mention can "
        "describe one part, a repair, a design location or an uncertain attribution. Check the source field.",
        record(dict(kind=choice("Index category.", SEARCH_KINDS),
                    label_en=string("English search label."),
                    label_nn=string("Norwegian Nynorsk search label."),
                    source_field=choice("Catalogue or museum description field containing the match.",
                                        ["materials", "techniques", "medium", "styles", "places", "title",
                                         "object_type", "part_types", "alternative_titles",
                                         *sorted(set(features.DESCRIPTIONS.values()))]),
                    matched_text=string("One exact phrase in that field, preserving case.")))),
    "styles": array("Style, period or dynasty terms supplied by the source."),
    "legacy_style": string("STOLAR v1 classification for continuity. This is a project label.", optional=True),
    "legacy_type": string("STOLAR v1 type retained for cross-reference.", optional=True),
    "legacy_page_url": link("Original STOLAR record at the pinned v1 revision, matched by ID and museum link.",
                            optional=True),
    "height_cm": numeric("Catalogued overall height in centimetres.", minimum=20, maximum=210),
    "width_cm": numeric("Catalogued overall width in centimetres.", minimum=20, maximum=210),
    "depth_cm": numeric("Catalogued overall depth in centimetres.", minimum=20, maximum=210),
    "measurement_source": string("Source measurement field and any axis selection rule."),
    "measurement_text": string("Source measurements or their labelled transcription, including part qualifiers."),
    "dimension_readings": array(
        "Individual length readings from Nasjonalmuseet. The object page can show just one of several "
        "values in the 2020 catalogue. Use the three overall fields above for the scale of the model.",
        record({
            "axis": choice("Measurement term in English.", ["height", "width", "depth", "diameter", "across",
                                                             "back_length", "thickness", "circumference"]),
            "label": string("Measurement term as recorded by the museum."),
            "text": string("Value as displayed on the page or transcribed from the 2020 number and unit."),
            "value_cm": numeric("Centimetres only when a unit is present.", optional=True),
            "source": choice("Object page under Mål or the earlier catalogue in earlier_catalogue_url.",
                             ["object_page", "catalogue_2020"]),
            "scope": choice("Overall only for Hovedmål in the 2020 export. An unspecified height "
                            "does not identify the seat.", ["overall", "unspecified"]),
        })),
    "legacy_seat_height_cm": numeric(
        "Seat height retained in the STOLAR v1 API. For NM this was an interpretation of a height "
        "without a named part. Use seat_height_cm for explicitly labelled measurements.", optional=True),
    "dimension_checks": array(
        "Paired inches and metric values in source order, only for identifiable overall measurements. "
        "The model follows height_cm, width_cm and depth_cm.",
        record({
            "axis": choice("Axis of the overall dimension.", ["height", "width", "depth"]),
            "inches_text": string("Inch reading with the source fraction or decimal, without unit."),
            "converted_cm": numeric("Inches multiplied by 2.54 and rounded to three decimal places in cm."),
            "printed_cm": numeric("Metric reading in the source, expressed in centimetres."),
            "status": choice("Consistent within 0.37 cm, conflicting printed units, separate overall field "
                             "differs from the caption, unusual axis order or an interpreted axis label.",
                             ["consistent", "unit_conflict", "overall_differs", "axis_order", "axis_inferred"]),
        })),
    "weight_kg": numeric("Recorded weight converted to kilograms.", optional=True),
    "weight_label": string("Source statement supporting weight_kg, including any approximation or part qualifier.",
                           optional=True),
}
SEATS = {
    "seat_height": "Seat height",
    "seat_rail_height": "Height of seat rail",
    "seat_width": "Seat width",
    "seat_depth": "Seat depth",
    "seat_front_width": "Width at the front of the seat",
    "seat_back_width": "Width at the back of the seat",
}
for key, label in SEATS.items():
    COLUMNS[key + "_cm"] = numeric(label + " in centimetres, only when explicitly identified.", optional=True)
    COLUMNS[key + "_label"] = string("Evidence for " + label.lower() + " or the checked source field.", optional=True)

COLUMNS.update({
    "image_url": link("Source image reference from the collection. External links can change."),
    "archived_image_url": link("Pinned STOLAR v1 reference photograph, when available.", optional=True),
    "image_credit": string("Image credit or attribution to retain with the source link."),
    "image_rights": link("Source image licence, rights mark or institution terms. Consult TERMS.md."),
    "image_sha256": checksum("SHA-256 of the reference photograph, using the archived file when present."),
    "pixel_sha256": checksum("SHA-256 of little-endian width and height followed by EXIF-oriented RGB pixels."),
    "phash": string("64-bit perceptual image hash in hexadecimal.", pattern="^[a-f0-9]{16}$"),
    "image_width_px": numeric("Reference photograph width after EXIF orientation.", integer=True, minimum=1),
    "image_height_px": numeric("Reference photograph height after EXIF orientation.", integer=True, minimum=1),
    "photo_palette": dict(array(
        "Estimated foreground colours in the reference photograph, largest share first. "
        "Lighting, ageing, shadows and monochrome reproduction can affect these values. "
        "They describe the photo and cannot establish the original finish.",
        record(dict(
            hex=string("Mean sRGB colour in #RRGGBB notation.", pattern="^#[0-9A-F]{6}$"),
            family=choice("Broad search category derived from the swatch.", COLOUR_FAMILIES),
            share_pct=numeric("Percentage of sampled foreground pixels. Shares total 100.",
                              minimum=.01, maximum=100),
        )), required=True), maxItems=MAX_COLOURS),
    "other_images": array("Additional images linked by the museum. May include details or sets.", record({
        "image_url": link("Museum image link, external to this distribution."),
        "image_credit": string("Credit for this particular photograph."),
        "image_rights": link("Link to reuse terms or to the collection for individual photo credit checks."),
        "source": choice("Museum and source record field.",
                         ["MET · primaryImageSmall", "MET · additionalImages", "CMA · images", "CMA · alternate_images",
                          "FI · imagesExtended", "VA · images", "CH · online_media", "NMAH · online_media",
                          "NMAAHC · online_media", "NM · images", "MKG · resourceSet", "WAM · media.csv",
                          "MV · media", "WM · figure"]),
        "sha256": checksum("SHA-256 of the linked image at verification time."),
        "pixel_sha256": checksum("SHA-256 of little-endian dimensions and EXIF-oriented RGB pixels."),
        "phash": string("64-bit perceptual hash for repeat detection.", pattern="^[a-f0-9]{16}$"),
        "width_px": numeric("Width after EXIF orientation.", integer=True, minimum=125),
        "height_px": numeric("Height after EXIF orientation.", integer=True, minimum=125),
    })),
    "photo_group_id": string("Lowest ID in the visual similarity component. This is a heuristic grouping.",
                             pattern=IDENTIFIER),
    "photo_group_size": numeric("Number of released objects in the similarity group.", integer=True, minimum=1),
    "museum_model_url": link("Official museum model if the collection provides one.", optional=True),
    "museum_model_sha256": checksum("Verified digest of the separate museum model.", optional=True),
    "model_path": string("Relative path of the uncompressed, standalone GLB within the distribution.",
                         pattern=r"^models/[A-Z]+/[A-Za-z0-9_.-]+\.glb$"),
    "model_method": choice("Single-view AI model used for the initial reconstruction.", ["Hunyuan3D-2", "TripoSR"]),
    "reconstruction_threshold": numeric("Density threshold for the TripoSR surface, if applicable.",
                                        integer=True, minimum=1, maximum=100, optional=True),
    "reconstruction_note": string("Reason for using a reviewed replacement reconstruction.", optional=True),
    "geometry_note": string("Reason for a reviewed repair, cleanup or orientation adjustment to the mesh.", optional=True),
    "frame_repairs": dict(array(
        "Estimated sections added to close visible gaps in the reconstructed frame. "
        "Anchor coordinates are in fitted millimetres relative to the centre of the footprint at ground level. "
        "Divide by 1,000 for GLB coordinates. An empty list means no such sections were added.",
        record({
            "kind": choice("Location of the added section.", FRAME_REPAIRS.values()),
            **{f"{axis}{n}_mm": numeric(
                f"{axis.upper()} coordinate of anchor {n} inside the existing frame, in mm.",
                minimum=0 if axis == "y" else None)
               for n in (1, 2) for axis in "xyz"},
            "radius_mm": numeric("Estimated radius of the inserted section in mm.", minimum=3, maximum=23),
            **{f"arc_{axis}_mm": numeric(
                f"Signed {axis.upper()} offset in mm at the midpoint of a bowed back rail. "
                "Zero on straight sections. Add 4t(1−t) times this value to the straight interpolation "
                "at fraction t of the span.", minimum=-45, maximum=45) for axis in "yz"},
        })), maxItems=4, uniqueItems=True),
    "foot_fit": choice(
        "How we levelled the four feet after fitting the model. Separate legs are adjusted individually. "
        "On linked frames the adjustment varies continuously across the lower rails. "
        "Unchanged means this step was omitted, regardless of other geometry edits.",
        ["unchanged", "separate_legs", "linked_frame"]),
    "foot_adjustments": dict(array(
        "Four model measurements before levelling the feet, or an empty list if this step was omitted. "
        "These describe the reconstruction in the exported orientation, in millimetres.",
        record({
            "corner": choice("Signs of the foot's X and Z coordinates in the GLB.", FOOT_CORNERS),
            "gap_mm": numeric("Distance from this foot to the floor before adjustment.", maximum=50),
            "fixed_above_mm": numeric("Height above which the geometry was left unchanged.", minimum=1),
        })), maxItems=4, uniqueItems=True),
    "model_units": choice("Unit of mesh coordinates.", ["metres"]),
    "model_up": choice("Up axis of the fitted GLB.", ["+Y"]),
    "model_sha256": checksum("SHA-256 of the distributed full-resolution model."),
    "model_bytes": numeric("Size of the full GLB in bytes.", integer=True, minimum=1),
    "source_mesh_sha256": checksum("Digest of the raw AI reconstruction before cleanup."),
    "source_mesh_url": link("Pinned STOLAR v1 model only when used as the mesh input.", optional=True),
    "shape_sha256": checksum("Fingerprint of sorted, rounded vertices in normalized bounds."),
    "shape_neighbors": dict(array(
        "Nearest released 3D forms in increasing distance order, one per other photo group. "
        "Computed from mesh geometry and dimensions. No historical relationship is implied.",
        record({
            "target_id": string("Another STOLAR ID in this release.", pattern=IDENTIFIER),
            "distance": numeric("Euclidean distance between shape descriptors, rounded to six decimals."),
        })), maxItems=6),
    "vertices": numeric("Full mesh vertex count.", integer=True, minimum=1),
    "triangles": numeric("Full mesh triangle count.", integer=True, minimum=1000),
    "vertex_colors": flag("Whether RGB values are present. Other models use a neutral display material."),
    "components": numeric("Number of vertex-connected surfaces in the delivered model, including internal shells.",
                          integer=True, minimum=1),
    "largest_component_fraction": numeric("Fraction of delivered mesh surface area in its largest component.",
                                          maximum=1),
    "separate_parts_reviewed": flag("Distinct components were individually accepted during review."),
    "component_note": string("Description of separate parts in the full GLB and any visible gaps. "
                             "Absent for models with one connected surface.", optional=True),
    "scale_ratio": numeric("Largest divided by smallest per-axis fit factor, before export.",
                           minimum=1, maximum=1.75),
    "surface_area_m2": numeric("Surface area of the reconstruction in square metres. Model-derived."),
    "solid_fraction": numeric("Model volume divided by bounding box volume. Model-derived.", maximum=1),
    **MORPHOLOGY,
    "projection_pixel_mm": numeric(
        "Millimetres per pixel in the full model silhouettes. The longest dimension covers "
        "316 pixels in a 320 px square. The three squares share this scale within one record."),
    **{f"{name}_projection_cm2": numeric(
        f"Estimated {name} projected area of the full mesh in cm², viewed from {axis}. "
        "Count each occupied pixel once. Openings remain empty if there is no surface behind them.")
       for name, axis in (("front", "+Z"), ("side", "+X"), ("top", "+Y"))},
    "preview_path": string("Relative path of the 384 px transparent WebP render.",
                           pattern=r"^preview/[A-Z]+/[A-Za-z0-9_.-]+\.webp$"),
    "preview_sha256": checksum("SHA-256 of the preview."),
    "preview_bytes": numeric("Size of the preview in bytes.", integer=True, minimum=1),
    "earlier_catalogue": string("Earlier museum extract matched by object ID and inventory number.", optional=True),
    "earlier_catalogue_url": link("Source of the earlier catalogue or its constituent extracts.", optional=True),
    "catalogue_differences": array(
        "Transcription differences between matched records. Formatting alone can differ. Empty if no differences "
        "or no earlier catalogue. Dates compare source fields and ignore editorial corrections.",
        record(dict(field=choice("Compared field.", ("title", "object_type", "medium", "dating", "year_from",
                                                     "year_to", "culture", "credit_line", "measurement_text")),
                    previous_value=string("Earlier value as text, if supplied.", optional=True),
                    current_value=string("Newer value as text, if supplied.", optional=True)))),
    "met_history_dating": string("Earlier Met dating for an object matched by ID and accession.", optional=True),
    "met_history_changes": array("Fields differing from the historical Met record, when compared."),
})


def json_schema():
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://raw.githubusercontent.com/lukketsvane/stolar-db/{TAG}/STOLAR/v2/schema.json",
        "title": "STOLAR " + VERSION,
        "description": "One accessioned seating object with its source, measurements, AI reconstruction and preview.",
        **record(COLUMNS),
        "anyOf": [{"properties": {key: {"type": "integer"}}} for key in ("year_from", "year_to")],
    }


def types(column):
    kind = column["type"]
    return [kind] if isinstance(kind, str) else kind


def arrow_schema():
    import pyarrow as pa

    def convert(c):
        kind = types(c)[0]
        if kind == "array":
            return pa.list_(pa.field("item", convert(c["items"]), nullable=False))
        if kind == "object":
            return pa.struct([field(k, v) for k, v in c["properties"].items()])
        return {"integer": pa.int32(), "number": pa.float64(), "string": pa.string(), "boolean": pa.bool_()}[kind]

    def field(key, column):
        return pa.field(key, convert(column), nullable="null" in types(column),
                        metadata={"description": column["description"]})

    return pa.schema([field(key, c) for key, c in COLUMNS.items()],
                     metadata={"dataset": DATASET, "version": VERSION})
