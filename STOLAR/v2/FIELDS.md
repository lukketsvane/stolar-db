# STOLAR 2.0.0 field reference

Each of the 4,241 objects has the same 154 top-level fields. Use `id` to join tables. Keep accession numbers as text. Object measurements use centimetres. GLB coordinates use metres. The anchor positions and radii in `frame_repairs` use millimetres. The `foot_adjustments` array gives model clearances before levelling in the same units. Check `foot_fit` to distinguish separate legs from a frame with low rails.

The three projected areas are measured from the one-bit PNG in `silhouettes` in the elevations table. Multiply the count of white pixels in one square by `(projection_pixel_mm / 10) ** 2`. This gives an estimate of projected area in cm². It includes all visible parts of the model.

Counts show how many objects have a value. An empty list or a null means the catalogue has no value for that field. Zero, false and explicit status labels count as values. A question mark after a type means the field can be null. CSV stores lists as JSON.

[JSON Schema](schema.json) · [Statistics](stats.json) · [Credits and terms](TERMS.md)

## Coverage by source

FI includes multiple collections in Finna. The seat height count excludes measurements of the seat rail and historical interpretations without an explicit seat label. See `legacy_seat_height_cm` for the v1 values. A museum can describe a production place, a cultural attribution or both. The place column counts only objects with a recorded production place.

| Source | Objects | Specific type | Maker | Place | Seat height | Seat width | Seat depth | Paired units | Weight | Extra photos | References | Grouped objects | Marks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AIC | 2 | 1 | 0 | 2 | 0 | 0 | 0 | 2 | 0 | 0 | 2 | 0 | 1 |
| CH | 88 | 68 | 28 | 86 | 0 | 0 | 0 | 88 | 0 | 76 | 0 | 0 | 15 |
| CMA | 54 | 48 | 24 | 0 | 0 | 0 | 0 | 54 | 0 | 53 | 35 | 14 | 5 |
| FI | 860 | 360 | 364 | 306 | 60 | 8 | 8 | 0 | 1 | 325 | 29 | 550 | 361 |
| JPGM | 9 | 9 | 5 | 9 | 0 | 0 | 0 | 9 | 0 | 0 | 7 | 0 | 0 |
| MET | 750 | 702 | 280 | 351 | 16 | 2 | 0 | 711 | 1 | 513 | 0 | 125 | 0 |
| MIA | 69 | 64 | 30 | 68 | 0 | 0 | 0 | 69 | 0 | 0 | 0 | 5 | 7 |
| MKG | 4 | 1 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| MNF | 62 | 30 | 62 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 41 | 33 | 47 |
| MV | 3 | 2 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 |
| NM | 608 | 265 | 341 | 523 | 0 | 0 | 0 | 0 | 18 | 115 | 0 | 175 | 0 |
| NMAAHC | 27 | 15 | 3 | 2 | 0 | 0 | 0 | 27 | 2 | 27 | 0 | 0 | 0 |
| NMAH | 11 | 10 | 0 | 11 | 0 | 0 | 0 | 11 | 0 | 11 | 0 | 0 | 0 |
| RM | 517 | 285 | 155 | 500 | 283 | 137 | 271 | 0 | 299 | 0 | 341 | 280 | 0 |
| VA | 1,157 | 634 | 570 | 1,149 | 235 | 48 | 28 | 5 | 27 | 747 | 420 | 149 | 187 |
| WAM | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1 | 0 | 0 | 0 |
| WM | 18 | 6 | 8 | 0 | 4 | 0 | 0 | 0 | 0 | 18 | 0 | 0 | 0 |
| Total | 4,241 | 2,501 | 1,877 | 3,013 | 598 | 195 | 307 | 978 | 348 | 1,887 | 876 | 1,331 | 624 |

## Find a field

[Object identity](#object-identity) · [Connections and references](#connections-and-references) · [Sources and object rights](#sources-and-object-rights) · [Dates](#dates) · [Makers and places](#makers-and-places) · [Materials and classification](#materials-and-classification) · [Measurements](#measurements) · [Museum media](#museum-media) · [Reconstruction](#reconstruction) · [Geometry and similarity](#geometry-and-similarity) · [Shape measurements on the full model](#shape-measurements-on-the-full-model) · [Previews](#previews) · [Historical comparison](#historical-comparison) · [Fields inside lists](#fields-inside-lists)


## Object identity

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `id` | string | 4,241 | Stable STOLAR identifier. Historical NM and VA identifiers are unchanged. |
| `museum` | string | 4,241 | Source collection code. FI denotes the Finna aggregator, CH denotes Cooper Hewitt. |
| `institution` | string | 4,241 | Holding institution or the named source museum. |
| `source_id` | string | 4,241 | Identifier used in the source catalogue. |
| `accession` | string | 4,241 | Original inventory number as text, including leading zeroes and punctuation. |
| `title` | string | 4,241 | Museum title or, for untitled objects, the museum object term. |
| `alternative_titles` | list of strings | 640 | Other catalogue titles and language variants from the museum. |
| `object_type` | string | 4,241 | Source object term or object designation. |
| `type` | string | 4,241 | Normalized seating type in Nynorsk. |
| `type_en` | string | 4,241 | English equivalent of the primary type. Defaults to chair without a more specific term. |
| `type_terms` | list of records | 2,501 | Specific types evidenced by the museum record. First entry determines the primary type. Includes secondary types, such as armchair for a folding armchair. Empty for a generic chair. |
| `collections` | list of strings | 4,131 | Names or source codes of departmental or collection affiliations. |
| `production_type` | string? | 141 | Source production category, such as prototype or limited edition. |
| `part_numbers` | list of strings | 245 | Additional part numbers supplied by the museum. Keep punctuation and case. |
| `part_types` | list of strings | 1,157 | Terms for parts of the accession. The order does not correspond to part&#95;numbers. |

## Connections and references

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `other_numbers` | list of records | 112 | Other recorded identifiers, including superseded numbers. Consult kind. |
| `marks` | list of records | 624 | Selected short museum entries for inscriptions, labels, stamps, signatures or former inventory numbers. A museum entry can describe a mark or transcribe it. It does not establish authorship. |
| `related_objects` | list of records | 463 | Other museum objects explicitly linked by the source, including objects outside this release. A relationship need not be reciprocal. |
| `catalogue_groups` | list of records | 1,331 | Groups with at least two objects in this release. A common parent or accession stem alone makes no claim that objects were designed together. |
| `associated_entities` | list of records | 328 | People, institutions, places, events or cultures linked to the object in the catalogue. Read the role separately from production credits. |
| `history_events` | list of records | 367 | Documented periods of use and exhibitions, separate from object dating. |
| `bibliography` | list of records | 876 | Short references supplied by the museum. One entry per recorded citation. |
| `keywords` | list of strings | 4,234 | Topics, classifications and terms from the source. |
| `term_links` | list of records | 2,609 | Controlled terms as supplied by each source. One row per label and language. A shared spelling need not indicate a shared concept. |

## Sources and object rights

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `museum_url` | string | 4,241 | Object page at the holding institution or collection portal. |
| `record_url` | string | 4,241 | Source record, collection API or persistent identifier. |
| `object_authorities` | list of strings | 989 | Other identifiers for the same museum object. |
| `record_created` | string? | 1,161 | Date of catalogue record creation, distinct from making or acquisition. |
| `record_modified` | string? | 2,161 | Last update date supplied by the source, ISO 8601. |
| `accession_year` | integer? | 2,928 | Year of accession or acquisition explicitly recorded by the museum. |
| `acquisition_method` | string? | 2,282 | Method stated in the acquisition field or an explicit museum credit. Unspecified, ambiguous and conflicting accounts are left blank. |
| `acquisition_statement` | string? | 360 | Original Dutch Verwerving field on the Rijksmuseum object page, including date precision. For other institutions consult credit&#95;line. |
| `credit_line` | string? | 3,317 | Acquisition or collection credit from the source. |
| `object_rights` | string? | 1,499 | Rights notice for the catalogued work as reported by the museum. Separate from image terms. Null means no notice recorded here. |
| `object_rights_holders` | list of strings | 220 | Named rights holders for the work, when explicitly indexed by the source. |

## Dates

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `dating` | string | 4,241 | Display dating. See source&#95;dating and date&#95;note for conflicts. |
| `year_from` | integer? | 4,239 | Lower search bound, negative for BCE. May be null for an upper-bound-only date. |
| `year_to` | integer? | 4,231 | Upper search bound, negative for BCE. May be null for a lower-bound-only date. |
| `date_kind` | string | 4,241 | How to read the dating, including uncertainty and open intervals. |
| `date_source` | string | 4,241 | Source field or event used for the displayed chronology. |
| `source_dating` | string | 4,241 | Original museum dating label or era term, preserved even if contradicted. |
| `source_year_from` | integer? | 4,240 | Lower year in the source extract before reconciliation, including v1 for NM. |
| `source_year_to` | integer? | 4,230 | Upper year in the source extract before reconciliation, including v1 for NM. |
| `date_note` | string? | 125 | Explicit rule used to resolve conflicting dates, if any. |
| `date_events` | list of records | 2,671 | Design, production and component dates. Finna's valmistus means production and suunnittelu design. The Met distinguishes chair frames and woodwork from upholstery, textiles and weaving. V&amp;A · briefDescription quotes a differing date without assigning year bounds. |

## Makers and places

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `makers` | list of records | 1,877 | Named contributors only. Names can identify people or organizations. STOLAR:KANTO: identifies editorial links to the National Library of Finland. |
| `maker_matches` | list of records | 637 | Editorial links between selected credits in different source catalogues. A link identifies a contributor. Keep the role and uncertainty of the original credit. |
| `maker_profiles` | list of records | 1,641 | Linked authority records in first-credit order. Join by museum and makers.authority. For roles, scope and attribution qualifiers consult makers. |
| `maker_status` | string | 4,241 | Availability of named contributors. |
| `attribution` | string? | 895 | Source wording for attribution, including possible or former attributions. |
| `culture` | string? | 811 | Cultural attribution, separate from an explicit place. |
| `places` | list of strings | 3,013 | Origin, design, manufacture or source geography, including alternatives. Consult the roles. |
| `location_status` | string | 4,241 | Availability of geographical or cultural attribution. |
| `place_roles` | list of strings | 2,980 | Distinct place relationships in the catalogue. |
| `place_relations` | list of records | 3,013 | Place terms with source associations and identifiers where known. |
| `geographic_terms` | list of strings | 2,728 | Other source index terms, which may include use, acquisition or discovery. |

## Materials and classification

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `medium` | string | 4,241 | Materials and techniques statement, or joined material terms. MV terms are transcribed from physicalDescription. FI rows with materials&#95;source = medium use verified phrases from the museum's LIDO object description. |
| `materials` | list of strings | 4,241 | Source terms or clauses from the medium statement. |
| `materials_source` | string | 4,241 | Origin of the materials list. |
| `material_authorities` | list of records | 1,768 | Source-local material identifiers and their original labels. |
| `material_groups` | list of strings | 4,241 | Search facets derived from source terms. One chair can have several groups. |
| `techniques` | list of strings | 2,439 | Techniques explicitly indexed by the source. |
| `search_terms` | list of records | 4,223 | Bilingual index of wood types and trade names, other materials, techniques, styles, places and furniture features. A mention can describe one part, a repair, a design location or an uncertain attribution. Check the source field. |
| `styles` | list of strings | 1,107 | Style, period or dynasty terms supplied by the source. |
| `legacy_style` | string? | 1,463 | STOLAR v1 classification for continuity. This is a project label. |
| `legacy_type` | string? | 1,466 | STOLAR v1 type retained for cross-reference. |
| `legacy_page_url` | string? | 1,466 | Original STOLAR record at the pinned v1 revision, matched by ID and museum link. |

## Measurements

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `height_cm` | number | 4,241 | Catalogued overall height in centimetres. |
| `width_cm` | number | 4,241 | Catalogued overall width in centimetres. |
| `depth_cm` | number | 4,241 | Catalogued overall depth in centimetres. |
| `measurement_source` | string | 4,241 | Source measurement field and any axis selection rule. |
| `measurement_text` | string | 4,241 | Source measurements or their labelled transcription, including part qualifiers. |
| `dimension_readings` | list of records | 585 | Individual length readings from Nasjonalmuseet. The object page can show just one of several values in the 2020 catalogue. Use the three overall fields above for the scale of the model. |
| `legacy_seat_height_cm` | number? | 217 | Seat height retained in the STOLAR v1 API. For NM this was an interpretation of a height without a named part. Use seat&#95;height&#95;cm for explicitly labelled measurements. |
| `dimension_checks` | list of records | 978 | Paired inches and metric values in source order, only for identifiable overall measurements. The model follows height&#95;cm, width&#95;cm and depth&#95;cm. |
| `weight_kg` | number? | 348 | Recorded weight converted to kilograms. |
| `weight_label` | string? | 348 | Source statement supporting weight&#95;kg, including any approximation or part qualifier. |
| `seat_height_cm` | number? | 598 | Seat height in centimetres, only when explicitly identified. |
| `seat_height_label` | string? | 598 | Evidence for seat height or the checked source field. |
| `seat_rail_height_cm` | number? | 77 | Height of seat rail in centimetres, only when explicitly identified. |
| `seat_rail_height_label` | string? | 77 | Evidence for height of seat rail or the checked source field. |
| `seat_width_cm` | number? | 195 | Seat width in centimetres, only when explicitly identified. |
| `seat_width_label` | string? | 195 | Evidence for seat width or the checked source field. |
| `seat_depth_cm` | number? | 307 | Seat depth in centimetres, only when explicitly identified. |
| `seat_depth_label` | string? | 307 | Evidence for seat depth or the checked source field. |
| `seat_front_width_cm` | number? | 8 | Width at the front of the seat in centimetres, only when explicitly identified. |
| `seat_front_width_label` | string? | 8 | Evidence for width at the front of the seat or the checked source field. |
| `seat_back_width_cm` | number? | 6 | Width at the back of the seat in centimetres, only when explicitly identified. |
| `seat_back_width_label` | string? | 6 | Evidence for width at the back of the seat or the checked source field. |

## Museum media

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `image_url` | string | 4,241 | Source image reference from the collection. External links can change. |
| `archived_image_url` | string? | 1,438 | Pinned STOLAR v1 reference photograph, when available. |
| `image_credit` | string | 4,241 | Image credit or attribution to retain with the source link. |
| `image_rights` | string | 4,241 | Source image licence, rights mark or institution terms. Consult TERMS.md. |
| `image_sha256` | string | 4,241 | SHA-256 of the reference photograph, using the archived file when present. |
| `pixel_sha256` | string | 4,241 | SHA-256 of little-endian width and height followed by EXIF-oriented RGB pixels. |
| `phash` | string | 4,241 | 64-bit perceptual image hash in hexadecimal. |
| `image_width_px` | integer | 4,241 | Reference photograph width after EXIF orientation. |
| `image_height_px` | integer | 4,241 | Reference photograph height after EXIF orientation. |
| `photo_palette` | list of records | 4,241 | Estimated foreground colours in the reference photograph, largest share first. Lighting, ageing, shadows and monochrome reproduction can affect these values. They describe the photo and cannot establish the original finish. |
| `other_images` | list of records | 1,887 | Additional images linked by the museum. May include details or sets. |
| `photo_group_id` | string | 4,241 | Lowest ID in the visual similarity component. This is a heuristic grouping. |
| `photo_group_size` | integer | 4,241 | Number of released objects in the similarity group. |
| `museum_model_url` | string? | 3 | Official museum model if the collection provides one. |
| `museum_model_sha256` | string? | 3 | Verified digest of the separate museum model. |

## Reconstruction

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `model_path` | string | 4,241 | Relative path of the uncompressed, standalone GLB within the distribution. |
| `model_method` | string | 4,241 | Single-view AI model used for the initial reconstruction. |
| `reconstruction_threshold` | integer? | 2,818 | Density threshold for the TripoSR surface, if applicable. |
| `reconstruction_note` | string? | 549 | Reason for using a reviewed replacement reconstruction. |
| `geometry_note` | string? | 647 | Reason for a reviewed repair, cleanup or orientation adjustment to the mesh. |
| `frame_repairs` | list of records | 244 | Estimated sections added to close visible gaps in the reconstructed frame. Anchor coordinates are in fitted millimetres relative to the centre of the footprint at ground level. Divide by 1,000 for GLB coordinates. An empty list means no such sections were added. |
| `foot_fit` | string | 4,241 | How we levelled the four feet after fitting the model. Separate legs are adjusted individually. On linked frames the adjustment varies continuously across the lower rails. Unchanged means this step was omitted, regardless of other geometry edits. |
| `foot_adjustments` | list of records | 122 | Four model measurements before levelling the feet, or an empty list if this step was omitted. These describe the reconstruction in the exported orientation, in millimetres. |
| `model_units` | string | 4,241 | Unit of mesh coordinates. |
| `model_up` | string | 4,241 | Up axis of the fitted GLB. |
| `model_sha256` | string | 4,241 | SHA-256 of the distributed full-resolution model. |
| `model_bytes` | integer | 4,241 | Size of the full GLB in bytes. |
| `source_mesh_sha256` | string | 4,241 | Digest of the raw AI reconstruction before cleanup. |
| `source_mesh_url` | string? | 1,423 | Pinned STOLAR v1 model only when used as the mesh input. |

## Geometry and similarity

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `shape_sha256` | string | 4,241 | Fingerprint of sorted, rounded vertices in normalized bounds. |
| `shape_neighbors` | list of records | 4,241 | Nearest released 3D forms in increasing distance order, one per other photo group. Computed from mesh geometry and dimensions. No historical relationship is implied. |
| `vertices` | integer | 4,241 | Full mesh vertex count. |
| `triangles` | integer | 4,241 | Full mesh triangle count. |
| `vertex_colors` | boolean | 4,241 | Whether RGB values are present. Other models use a neutral display material. |
| `components` | integer | 4,241 | Number of vertex-connected surfaces in the delivered model, including internal shells. |
| `largest_component_fraction` | number | 4,241 | Fraction of delivered mesh surface area in its largest component. |
| `separate_parts_reviewed` | boolean | 4,241 | Distinct components were individually accepted during review. |
| `component_note` | string? | 27 | Description of separate parts in the full GLB and any visible gaps. Absent for models with one connected surface. |
| `scale_ratio` | number | 4,241 | Largest divided by smallest per-axis fit factor, before export. |
| `surface_area_m2` | number | 4,241 | Surface area of the reconstruction in square metres. Model-derived. |
| `solid_fraction` | number | 4,241 | Model volume divided by bounding box volume. Model-derived. |

## Shape measurements on the full model

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `model_volume_m3` | number | 4,241 | Signed volume enclosed by the full GLB in cubic metres. Model-derived. |
| `hull_volume_m3` | number | 4,241 | Volume of the convex hull of all full-resolution GLB vertices in cubic metres. |
| `hull_box_fraction` | number | 4,241 | Convex hull volume divided by axis-aligned bounding box volume. |
| `model_hull_fraction` | number | 4,241 | Enclosed model volume divided by convex hull volume. |
| `sphericity` | number | 4,241 | Surface area of an equal-volume sphere divided by model surface area. |
| `inertia_ratio` | number | 4,241 | Smallest divided by largest centroidal principal moment of inertia, assuming uniform density throughout the model. |
| `model_centroid_x_cm` | number | 4,241 | Volume centroid of the model along X in cm from the centre of the base of its bounding box. The real chair's centre of mass depends on its materials and construction. |
| `model_centroid_y_cm` | number | 4,241 | Volume centroid of the model along Y in cm from the centre of the base of its bounding box. The real chair's centre of mass depends on its materials and construction. |
| `model_centroid_z_cm` | number | 4,241 | Volume centroid of the model along Z in cm from the centre of the base of its bounding box. The real chair's centre of mass depends on its materials and construction. |
| `upward_area_fraction` | number | 4,241 | Share of total model area with outward unit normal Y above 0.8. |
| `downward_area_fraction` | number | 4,241 | Share of total model area with outward unit normal Y below −0.8. |
| `vertical_area_fraction` | number | 4,241 | Near-vertical faces as a fraction of total model surface area. Absolute Y of each outward unit normal is below 0.3. |
| `projection_pixel_mm` | number | 4,241 | Millimetres per pixel in the full model silhouettes. The longest dimension covers 316 pixels in a 320 px square. The three squares share this scale within one record. |
| `front_projection_cm2` | number | 4,241 | Estimated front projected area of the full mesh in cm², viewed from +Z. Count each occupied pixel once. Openings remain empty if there is no surface behind them. |
| `side_projection_cm2` | number | 4,241 | Estimated side projected area of the full mesh in cm², viewed from +X. Count each occupied pixel once. Openings remain empty if there is no surface behind them. |
| `top_projection_cm2` | number | 4,241 | Estimated top projected area of the full mesh in cm², viewed from +Y. Count each occupied pixel once. Openings remain empty if there is no surface behind them. |

## Previews

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `preview_path` | string | 4,241 | Relative path of the 384 px transparent WebP render. |
| `preview_sha256` | string | 4,241 | SHA-256 of the preview. |
| `preview_bytes` | integer | 4,241 | Size of the preview in bytes. |
| `earlier_catalogue` | string? | 1,217 | Earlier museum extract matched by object ID and inventory number. |
| `earlier_catalogue_url` | string? | 1,217 | Source of the earlier catalogue or its constituent extracts. |
| `catalogue_differences` | list of records | 214 | Transcription differences between matched records. Formatting alone can differ. Empty if no differences or no earlier catalogue. Dates compare source fields and ignore editorial corrections. |

## Historical comparison

| Field | Type | Objects | Meaning |
|---|---|---:|---|
| `met_history_dating` | string? | 665 | Earlier Met dating for an object matched by ID and accession. |
| `met_history_changes` | list of strings | 32 | Fields differing from the historical Met record, when compared. |

## Fields inside lists

Counts here refer to individual list entries. A chair can have several entries in one list. For example, one chair can credit both a designer and a manufacturer.

### `type_terms` · 2,606 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `label_en` | string | 2,606 | English seating term. |
| `label_nn` | string | 2,606 | Nynorsk seating term. |
| `source_field` | string | 2,606 | Field containing the source phrase. |
| `matched_text` | string | 2,606 | Exact field value supporting this label, including the original case. |

### `other_numbers` · 194 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `number` | string | 194 | Original identifier. |
| `kind` | string? | 193 | Identifier type. |

### `marks` · 1,034 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `source_field` | string | 1,034 | Source field in the museum record. |
| `source_position` | integer | 1,034 | Zero-based source item, note or line number. Zero for a single field. |
| `text` | string | 1,034 | Short catalogue reading or description. Original language and uncertainty retained. |
| `kind` | string? | 487 | Museum term for the mark. |
| `location` | string? | 606 | Reported position on the object. |
| `method` | string? | 415 | Technique recorded for this mark. |
| `language` | string? | 38 | Language term supplied by the museum. |
| `note` | string? | 607 | Short descriptive detail associated with the same mark. |

### `related_objects` · 1,253 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `source_id` | string | 1,253 | Related object's source ID. |
| `accession` | string? | 1,251 | Accession label at the source of the link. |
| `relation` | string? | 993 | Relationship term, when stated. |
| `url` | string | 1,253 | Related object's museum page. |

### `catalogue_groups` · 1,369 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `group_id` | string | 1,369 | Release-local key made from the kind and the lowest included object ID. |
| `kind` | string | 1,369 | Pair, set or ensemble, shared parent record, or inventory series. |
| `basis` | string | 1,369 | Direct catalogue links, reviewed titles and accessions, a shared Part of target or a literal accession prefix. |
| `members` | integer | 1,369 | Objects represented here. The museum may hold more. |
| `reference` | string | 1,369 | Museum relationship term, member's title, parent source ID or shared number stem. |

### `associated_entities` · 434 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `name` | string | 434 | Source label. |
| `kind` | string | 434 | Kind of association. |
| `role` | string | 434 | Source relationship. Finnish käyttö denotes use. |
| `authority` | string? | 94 | Museum-local authority ID. |

### `history_events` · 440 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `kind` | string | 440 | Use of the object or a public exhibition. |
| `title` | string? | 162 | Exhibition title from the source. |
| `source` | string | 440 | Catalogue event or field. |
| `source_id` | string? | 50 | Exhibition ID scoped to the source. |
| `date_label` | string? | 331 | Original display date or the museum opening date. |
| `date_kind` | string | 440 | The type of date. Text retains an uncertain or complex period without inferring year bounds. |
| `year_from` | integer? | 306 | Stated first year, year of use or year of opening. |
| `year_to` | integer? | 251 | Stated final year or year of use. An opening alone supplies no end. |
| `start_date` | string? | 54 | Exact start or opening day, ISO 8601. |
| `end_date` | string? | 4 | Exact last day, ISO 8601. |

### `bibliography` · 2,041 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `citation` | string | 2,041 | Reference in plain text. |
| `locator` | string? | 1,005 | Page, figure, lot or other source detail. |
| `url` | string? | 852 | Publication link from the catalogue. |
| `authority` | string? | 890 | Museum bibliography identifier. |

### `term_links` · 19,391 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `label` | string | 19,391 | Original term in the indicated language. |
| `language` | string? | 12,667 | Language tag when explicitly provided. |
| `kind` | string | 19,391 | Use of this term on this object. |
| `authority` | string? | 19,143 | Local term ID or source concept URI. V&amp;A IDs are museum-local. |
| `aat_id` | string? | 7,247 | Getty Art &amp; Architecture Thesaurus ID linked by the museum. |
| `wikidata_id` | string? | 2,189 | Wikidata item for the concept. |

### `date_events` · 2,960 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `label` | string | 2,960 | Source date text. |
| `role` | string? | 2,944 | Event or source of the quoted date. |
| `year_from` | integer? | 2,947 | Earliest event year. |
| `year_to` | integer? | 2,930 | Latest event year. |
| `qualifier` | string? | 122 | Source uncertainty. |

### `makers` · 3,235 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `name` | string | 3,235 | Maker name as catalogued. |
| `role` | string? | 2,905 | Relationship stated by the source. |
| `authority` | string? | 2,805 | Source-local authority ID or external identifier. |
| `qualifier` | string? | 471 | Short attribution qualifier when supplied. |

### `maker_matches` · 856 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `credit_position` | integer | 856 | Zero-based index into makers on this row. |
| `group_id` | string | 856 | Stable STOLAR group for a person or firm. |
| `display_name` | string | 856 | Shared name for search. The museum wording stays in makers. |
| `basis` | string | 856 | Evidence used in review. identifier means a shared ULAN or Wikidata ID. name&#95;dates uses matching life or activity dates. name&#95;context uses object details and roles. date&#95;variants flags differing dates for the same contributor. |

### `maker_profiles` · 2,698 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `authority` | string | 2,698 | Join key within the source collection. STOLAR:KANTO: marks an editorial match. |
| `name` | string | 2,698 | Display name from the authority record. |
| `kind` | string | 2,698 | Type of contributor when distinguished by the source. |
| `dates` | string? | 1,809 | Life, activity or company dates, sometimes with place or period qualifiers. An open end means that the corresponding date was not supplied. |
| `nationality` | string? | 1,267 | National or geographic attribution given for the maker. |
| `occupation` | string? | 740 | Profession or trade in the authority record, distinct from the object role. |
| `aliases` | list of strings | 1,311 | Other name forms recorded by the source, including inverted names. |
| `wikidata_id` | string? | 503 | Wikidata identifier linked by the museum. |
| `ulan_id` | string? | 466 | Getty Union List of Artist Names identifier linked by the museum. |
| `url` | string | 2,698 | Source of these details, including KANTO for linked Finnish contributors. |

### `place_relations` · 4,158 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `name` | string | 4,158 | Place as catalogued. |
| `role` | string? | 4,122 | Relationship stated by the source. |
| `authority` | string? | 1,929 | Source-local authority ID or external identifier. |
| `qualifier` | string? | 210 | Short attribution qualifier when supplied. |

### `material_authorities` · 4,468 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `name` | string | 4,468 | Material label. |
| `authority` | string | 4,468 | Identifier. |

### `search_terms` · 24,302 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `kind` | string | 24,302 | Index category. |
| `label_en` | string | 24,302 | English search label. |
| `label_nn` | string | 24,302 | Norwegian Nynorsk search label. |
| `source_field` | string | 24,302 | Catalogue or museum description field containing the match. |
| `matched_text` | string | 24,302 | One exact phrase in that field, preserving case. |

### `dimension_readings` · 4,224 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `axis` | string | 4,224 | Measurement term in English. |
| `label` | string | 4,224 | Measurement term as recorded by the museum. |
| `text` | string | 4,224 | Value as displayed on the page or transcribed from the 2020 number and unit. |
| `value_cm` | number? | 4,223 | Centimetres only when a unit is present. |
| `source` | string | 4,224 | Object page under Mål or the earlier catalogue in earlier&#95;catalogue&#95;url. |
| `scope` | string | 4,224 | Overall only for Hovedmål in the 2020 export. An unspecified height does not identify the seat. |

### `dimension_checks` · 2,932 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `axis` | string | 2,932 | Axis of the overall dimension. |
| `inches_text` | string | 2,932 | Inch reading with the source fraction or decimal, without unit. |
| `converted_cm` | number | 2,932 | Inches multiplied by 2.54 and rounded to three decimal places in cm. |
| `printed_cm` | number | 2,932 | Metric reading in the source, expressed in centimetres. |
| `status` | string | 2,932 | Consistent within 0.37 cm, conflicting printed units, separate overall field differs from the caption, unusual axis order or an interpreted axis label. |

### `photo_palette` · 16,291 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `hex` | string | 16,291 | Mean sRGB colour in #RRGGBB notation. |
| `family` | string | 16,291 | Broad search category derived from the swatch. |
| `share_pct` | number | 16,291 | Percentage of sampled foreground pixels. Shares total 100. |

### `other_images` · 6,152 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `image_url` | string | 6,152 | Museum image link, external to this distribution. |
| `image_credit` | string | 6,152 | Credit for this particular photograph. |
| `image_rights` | string | 6,152 | Link to reuse terms or to the collection for individual photo credit checks. |
| `source` | string | 6,152 | Museum and source record field. |
| `sha256` | string | 6,152 | SHA-256 of the linked image at verification time. |
| `pixel_sha256` | string | 6,152 | SHA-256 of little-endian dimensions and EXIF-oriented RGB pixels. |
| `phash` | string | 6,152 | 64-bit perceptual hash for repeat detection. |
| `width_px` | integer | 6,152 | Width after EXIF orientation. |
| `height_px` | integer | 6,152 | Height after EXIF orientation. |

### `frame_repairs` · 304 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `kind` | string | 304 | Location of the added section. |
| `x1_mm` | number | 304 | X coordinate of anchor 1 inside the existing frame, in mm. |
| `y1_mm` | number | 304 | Y coordinate of anchor 1 inside the existing frame, in mm. |
| `z1_mm` | number | 304 | Z coordinate of anchor 1 inside the existing frame, in mm. |
| `x2_mm` | number | 304 | X coordinate of anchor 2 inside the existing frame, in mm. |
| `y2_mm` | number | 304 | Y coordinate of anchor 2 inside the existing frame, in mm. |
| `z2_mm` | number | 304 | Z coordinate of anchor 2 inside the existing frame, in mm. |
| `radius_mm` | number | 304 | Estimated radius of the inserted section in mm. |
| `arc_y_mm` | number | 304 | Signed Y offset in mm at the midpoint of a bowed back rail. Zero on straight sections. Add 4t(1−t) times this value to the straight interpolation at fraction t of the span. |
| `arc_z_mm` | number | 304 | Signed Z offset in mm at the midpoint of a bowed back rail. Zero on straight sections. Add 4t(1−t) times this value to the straight interpolation at fraction t of the span. |

### `foot_adjustments` · 488 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `corner` | string | 488 | Signs of the foot's X and Z coordinates in the GLB. |
| `gap_mm` | number | 488 | Distance from this foot to the floor before adjustment. |
| `fixed_above_mm` | number | 488 | Height above which the geometry was left unchanged. |

### `shape_neighbors` · 25,446 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `target_id` | string | 25,446 | Another STOLAR ID in this release. |
| `distance` | number | 25,446 | Euclidean distance between shape descriptors, rounded to six decimals. |

### `catalogue_differences` · 307 entries

| Field | Type | Entries | Meaning |
|---|---|---:|---|
| `field` | string | 307 | Compared field. |
| `previous_value` | string? | 301 | Earlier value as text, if supplied. |
| `current_value` | string? | 307 | Newer value as text, if supplied. |
