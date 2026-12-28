# Rights, credits and appropriate use

STOLAR combines research code, collection facts, object links and digital reconstructions. Permissions depend on the material being used. The project [MIT licence](https://github.com/lukketsvane/stolar-db/blob/main/LICENSE) covers project software. It does not give permission to use third-party photographs, protected designs or other institutions’ material.

## Additional object records in 2.1.0

Some objects appear only in the object register. These rows contain catalogue facts, credits and source links. No museum photographs, thumbnails, design files or descriptive essays accompany them. The rights in each depicted object, the museum photography and the factual metadata are separate.

* **MOMA** · The Museum of Modern Art, New York. Selected and normalized from the [MoMA collection](https://github.com/MuseumofModernArt/collection/tree/6aa8da0a95e87ca67ed248577bf102a5c33afb40), [DOI 10.5281/zenodo.25529495](https://doi.org/10.5281/zenodo.25529495), under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). STOLAR joined artists by constituent identifier, standardized dimensions and classified seating types. MoMA has not endorsed these changes.
* **MET** · The Metropolitan Museum of Art, New York. The [Met Open Access metadata](https://github.com/metmuseum/openaccess/tree/45c700be6bf38a0af7974a5edf14e86bb0df6480) are available under CC0. STOLAR compared each additional record with the Met Collection API and retained the catalogue credit. The object's copyright status and any image rights are independent.
* **MIA** · Minneapolis Institute of Art. The [collection metadata](https://github.com/artsmia/collection/tree/790eb625934680f2eeccb262391618d2ca948486) are available under CC0. STOLAR matched the archived accession, title, author field, date, material and dimensions to the museum catalogue. Image rights are separate.
* **CMA** · The Cleveland Museum of Art. The [Open Access metadata](https://github.com/ClevelandMuseumArt/openaccess/tree/b71b24926e00e43beaca17744fe430a7b7897237) are CC0, including factual records for works under copyright. The register adds catalogue entries verified against the API. A metadata entry does not confer any right to an image or design.
* **CH** · Cooper Hewitt, Smithsonian Design Museum. The [historical catalogue of 13 November 2015](https://github.com/cooperhewitt/collection/tree/4272b8fa73697845507ff40cafeb19310218c896) is CC0. The archived JSON files support the entries labelled `cooper_2015`. STOLAR extracted measurements, removed repeated title words, selected creator roles and linked to museum pages by TMS number. Current records may differ.
* **NMAH and NMAAHC** · National Museum of American History and National Museum of African American History and Culture. The [Smithsonian Open Access export](https://registry.opendata.aws/smithsonian-open-access/) of 21 December 2026 marks the selected metadata CC0. STOLAR chose overall dimensions and, where explicitly marked, the expanded position for folding chairs.
* **AIC** · Art Institute of Chicago. The [API export](https://github.com/art-institute-of-chicago/api-data) of 27 December 2026 carries CC0 for the selected fields under the [museum terms](https://www.artic.edu/terms). STOLAR checked the named axes, paired units and artist identifiers. The import excludes the separately licensed `description` field. Membership in this table implies no public-domain status for the artwork or image.
* **FI** · Finna.fi and the individual providing institutions in `institution`. [Finna API terms](https://www.kiwi.fi/spaces/Finna/pages/53839699/Finna+API+Terms+of+Use) dedicate API metadata to the public domain under CC0. STOLAR selected object measurements, normalized names and preserved short material terms. Linked resources have their own conditions. No new Finnish images were used.
* **Earlier museum register** · Catalogue facts from the original STOLAR sources follow the individual notices below. Objects added from that register were checked separately from any previous decision about a photograph or a 3D reconstruction.

If citing this edition, give the STOLAR version, object ID, institution, accession, museum link and the dataset revision. The [processing code and review records](https://github.com/lukketsvane/stolar-db/tree/c0f45dde055b08f88b9ac77ad0dd22ac4a620578/katalog/hub) show how the selection was made.

## Source material

Every entry in the 3D table identifies the holding institution, object page, inventory number, image credit and source rights reference. The records retain factual observations and short catalogue terms. The original photographs and the external Cleveland model files are not packaged here. A link to a museum service does not transfer rights or guarantee continuing access.

Use `object_rights` and `object_rights_holders` for the museum's notices about the work. Use `image_credit` and `image_rights` for the source photograph. An empty field means no notice was recorded for that field. It gives no assurance that rights have expired. A named artist, design, model or trademark can have separate protections.

Each item in `other_images` carries its own credit, original link and reuse terms. Keep those details with the particular image you use. Some museum photographs show an entire set or a close-up. Several objects can therefore refer to the same photograph. The model and preview use the single reference recorded at the top level.

| Code | Collection | Source information |
|---|---|---|
| NM | Nasjonalmuseet | Check the [object page](https://www.nasjonalmuseet.no/samlingen/) and the [museum’s reuse policy](https://www.nasjonalmuseet.no/en/collection/about-the-collection/about-copyright/). The [historical catalogue data](https://github.com/nasjonalmuseet/collection/tree/f5851cfbad75d2a4f4b41ed628e14beac7514bd1) are CC0. For photographs, see the per-image terms below. |
| VA | Victoria and Albert Museum | [Museum website and collection terms](https://www.vam.ac.uk/info/va-websites-terms-conditions). Additional views link to the museum's own image service. Check the credit on each image. Some uses, including commercial image use, may require separate permission. |
| RM | Rijksmuseum | The [collection data service](https://data.rijksmuseum.nl/) and Dutch object pages supply catalogue facts, including acquisition and work rights. See each photograph’s CC0 or Public Domain Mark link. |
| MET | The Metropolitan Museum of Art | Objects used for 3D in the [Open Access data](https://github.com/metmuseum/openaccess) were checked for public domain eligibility. |
| CMA | Cleveland Museum of Art | [Open access catalogue](https://www.clevelandart.org/open-access). The images used for 3D carry CC0. |
| JPGM | J. Paul Getty Museum | [Getty Collection](https://data.getty.edu/museum/collection/). Both the object metadata and the linked photo records carry CC0. The media records in `other_numbers` also confirm download clearance. |
| AIC | Art Institute of Chicago | The [open data](https://api.artic.edu/docs/) identify both artworks used for 3D models as public domain. The selected catalogue fields are CC0 under the [museum terms](https://www.artic.edu/terms). Photo licences on Wikimedia Commons apply separately. See the individual credits below. |
| WM | Wien Museum | The [collection policy](https://sammlung.wienmuseum.at/en/about-us/) covers the museum's individual image captions. The selected images carry [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Include the named photographer and Wien Museum, a link to the record and licence, and a note that STOLAR converted the image and generated a 3D interpretation. |
| WAM | Walters Art Museum | The museum publishes its [data and photographs under CC0](https://api.thewalters.org/). The [data export](https://github.com/WaltersArtMuseum/api-thewalters-org/tree/90459e68ea079ec6e95d0bbf120475ee55151eeb) matches each photo by object ID, accession number and file name. |
| MV | Museums Victoria | The selected [collection records](https://collections.museumsvictoria.com.au/developers) and their linked photographs carry [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Museums Victoria and the creators in each image credit. STOLAR transcribes facts, converts measurements and generates digital interpretations from the images. |
| MKG | Museum für Kunst und Gewerbe Hamburg | [MKG open LIDO records](https://github.com/MKGHamburg/MKGCollectionOnlineLIDO_XML/tree/1343646f3e4209960cce5770b2574ab7483fdff0) are CC0. Photos have separate terms. The export credits Luther & Fellenberg under [CC BY 3.0 DE](https://creativecommons.org/licenses/by/3.0/de/) for 1992.271 and 1982.015. Keep that credit and licence with each reconstruction. For 1982.015 the reference was cropped to exclude the adjacent desk. |
| MIA | Minneapolis Institute of Art | The [collection data](https://github.com/artsmia/collection) is CC0. Only photographs of objects marked Public Domain with full public image access were used. See [Mia's image policy](https://new.artsmia.org/copyright-and-image-access). |
| MNF | Mobilier national | Only individually credited photographs identified for public reuse under [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/) were selected. Keep the source, photographer, update year when given, and links to the object and [collection terms](https://collection.mobilier-national.fr/info). Other views of the same object may be restricted to personal use. |
| CH, NMAH, NMAAHC | Smithsonian Institution | [Smithsonian Open Access](https://www.si.edu/openaccess). Selected reference images are marked CC0. |
| FI | Collections published through Finna | Rights and credit are specific to the record. Retain the named rights holder, the institution, the source link, a description of the changes and the applicable licence. |

For [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and Licence Ouverte records, keep the supplied credits and licence link with the material. This distribution changed the presentation of the metadata, isolated the photographed furniture, reconstructed its approximate shape, simplified and fitted the mesh, and rendered a preview. A suggested individual credit follows.

> {title}, {institution}, {accession}. Source image credited to {image_credit}, {museum_url}, {image_url}. Source terms at {image_rights}. Approximate AI reconstruction, mesh processing and render by STOLAR.

[CC0](https://creativecommons.org/publicdomain/zero/1.0/) is a public domain dedication. The [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) describes a work believed to be free of known copyright restrictions. Neither addresses every possible third-party right. Check applicable rights in the underlying design, trademarks, culturally sensitive heritage and local restrictions. The museums have not certified or endorsed the reconstructions.

## Chicago image credits

* [Side Chair, 1958.199](https://www.artic.edu/artworks/7716). Sailko, [Philadelphia, sedia, 1746-60 ca.jpg](https://commons.wikimedia.org/wiki/File:Philadelphia,_sedia,_1746-60_ca.jpg), Wikimedia Commons, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). STOLAR isolated and reframed the chair, reconstructed its geometry from the photograph and rendered previews.
* [Chair (Kiti Cha Enzi), 2004.476](https://www.artic.edu/artworks/183077). Art Institute of Chicago, [Chair (Kiti Cha Enzi) (ARTIC 2004.476).jpg](https://commons.wikimedia.org/wiki/File:Chair_%28Kiti_Cha_Enzi%29_%28ARTIC_2004.476%29.jpg), Wikimedia Commons, [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

## Finnish authority data

Linked Finnish maker profiles use [KANTO](https://finto.fi/finaf/en/) from the National Library of Finland (CC0). The Finnish occupation labels come from [MTS](https://finto.fi/mts/en/), also published by the National Library of Finland. MTS uses CC0 except for data from the [RDA Registry](https://www.rdaregistry.info/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). STOLAR selects terms, orders display names, separates years from names and links the profiles to individual credits. The `STOLAR:KANTO:` prefix marks editorial matches. The museum's original names and roles remain in `makers`.

### Nasjonalmuseet photographs

The museum permits reuse under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for photographs of works without a copyright label. For the new Norwegian accessions, we checked the museum page, historical rights notices and individual photo credit. Keep the credited artist or designer, the work title, the photographer and **The National Museum** together. Include the source, licence link and a description of changes. For example, a model credit can describe a single-photo AI reconstruction, simplified and scaled to the catalogue dimensions.

Older STOLAR records retain the source collection link and any recorded notices. Check the rights on each object page before reuse, particularly where the work is protected. The CC BY references apply to the specified photographs. Any separate rights in the works remain with their holders.

## Models and attribution

* Historical geometry comes from [STOLAR v1](https://github.com/lukketsvane/stolar-db/tree/a21e4b2f4844f026f80ba475bd8d24c788970d27/STOLAR), which identifies [Hunyuan3D-2](https://github.com/Tencent/Hunyuan3D-2) as its reconstruction method. This release processes the existing geometry. The upstream [model terms](https://github.com/Tencent/Hunyuan3D-2/blob/main/LICENSE) distinguish generated outputs from model derivatives.
* Additional geometry uses [TripoSR](https://github.com/VAST-AI-Research/TripoSR) with the [published weights](https://huggingface.co/stabilityai/TripoSR), after foreground extraction with [IS-Net](https://github.com/xuebinqin/DIS). The processing code and links to the pinned inputs are in the STOLAR repository.
* The dataset downloads exclude model weights, executable models, original museum photos and high-resolution textures. To reproduce the reconstructions, the source repository preserves the three CC0 Walters photographs under `katalog/data/walters/` and three CC BY 4.0 photographs with credits under `katalog/data/museums-victoria/`. GLB asset metadata retains the object link, credit, rights reference and reconstruction method.

## Limitations

The reconstructions are approximations for discovery, comparison, visualisation and research. Hidden surfaces are inferred. Thin spindles, upholstery, missing parts, colour, joints and decorative carving can differ from the original object. Mesh bounds are fitted to the published height, width and depth. This fit is not independent evidence that a museum measurement is correct. Mesh area and volume are reconstruction diagnostics. Do not use these models as manufacturing drawings, load-bearing specifications or as a source of missing measurements.

If you identify an incorrect attribution, a faulty model or a rights concern, please [open an issue](https://github.com/lukketsvane/stolar-db/issues) with the STOLAR ID, accession number and source link.
