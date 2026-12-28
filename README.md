# STOLAR

**[STOLAR 2.3.0](STOLAR/hub/README.md) · 7 170 katalogpostar frå 88 institusjonar.** 4 251 postar har ein 3D-modell, og 756 har dokumentert setehøgd.

[Last ned tabellane og SQLite](STOLAR/hub/stolar-data.zip) · [Opne CSV](STOLAR/hub/objects.csv) · [Kontroller mål og kjelder utan nett](STOLAR/review/) · [Undersøk i Python](STOLAR/hub/Explore.ipynb) · [Kjelder og kontrollar](katalog/data/hub/)

## Galleri og modellar i 2.0.0

**4 241 sitjemøblar frå 39 institusjonar.** Kvar post har ein eigen 3D-modell, ei førehandsvising, mål, datering, materiale, inventarnummer og lenkjer til kjeldene.

[Katalogen i éi fil · 33,0 MiB](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar-compact.zip) · [Galleri med alle modellane](https://github.com/lukketsvane/stolar-db/archive/refs/tags/stolar-v2.0.0-gallery.zip) · [Vel filer og museum](STOLAR/v2/README.md) · [Utgåve 2.0.0](https://github.com/lukketsvane/stolar-db/releases/tag/stolar-v2.0.0)

[English download guide](katalog/CLIENT.md) · [Field definitions and coverage](STOLAR/v2/FIELDS.md) · [Rights and credits](STOLAR/v2/TERMS.md)

| c. 1450–1500 | 1845 | 1950 | 1984 |
| :---: | :---: | :---: | :---: |
| [![Curule (Folding) Chair, 1949.201](STOLAR/v2/preview/CMA/CMA-126807.webp)](https://clevelandart.org/art/1949.201) | [![Stoel van notenhout, BK-1977-127](STOLAR/v2/preview/RM/RM-20054829.webp)](https://www.rijksmuseum.nl/nl/collectie/object/BK-1977-127--f7569f9370962fd9f2e839e2a7517007) | [![Y-stolen, OK-1966-0108](STOLAR/v2/preview/NM/OK-1966-0108.webp)](https://www.nasjonalmuseet.no/samlingen/objekt/OK-1966-0108) | [![Bel Air, W.19-2010](STOLAR/v2/preview/VA/O1175028.webp)](https://collections.vam.ac.uk/item/O1175028/) |
| [Curule (Folding) Chair](https://clevelandart.org/art/1949.201) | [Stoel van notenhout](https://www.rijksmuseum.nl/nl/collectie/object/BK-1977-127--f7569f9370962fd9f2e839e2a7517007) | [Y-stolen](https://www.nasjonalmuseet.no/samlingen/objekt/OK-1966-0108) | [Bel Air](https://collections.vam.ac.uk/item/O1175028/) |
| CMA · 1949.201 | RM · BK-1977-127 | NM · OK-1966-0108 | VA · W.19-2010 |
| [Cleveland Museum of Art](https://creativecommons.org/publicdomain/zero/1.0/) | [Rijksmuseum, Amsterdam](https://creativecommons.org/publicdomain/mark/1.0/) | [Nasjonalmuseet/Annar Bjørgli](https://www.nasjonalmuseet.no/samlingen/) | [© Victoria and Albert Museum, London](https://www.vam.ac.uk/info/va-websites-terms-conditions) |

Trykk på eit bilete for å opne museumsposten. Namna under bileta viser til vilkåra for kjeldefotoa.

## Bla i samlinga

Pakk ut `stolar.html` og opne fila i ein nyare nettlesar. Søk etter namn eller inventarnummer og filtrer på materiale, mål og fargar i museumsfotoet. Samanlikn silhuettane av opptil fire stolar i same målestokk. Vel «Hent 3D» for å snu ein modell. Då hentar nettlesaren modellen frå GitHub.

Vil du bruke alle 3D-modellane utan nettilgang, kan du pakke ut heile galleriet og opne `index.html`. Under «Næraste 3D-former» finn du stolar med liknande form og mål i begge utgåvene. [Sjå eit døme med fire stolar](katalog/gallery/README.md).

## Bruk dataa

| Eg vil | Fil eller rettleiing |
|---|---|
| Undersøkje setehøgd og overflata til modellane | [Målerutenett, delmål og samanlikning med museumsmåla](STOLAR/surfaces/README.md) |
| Undersøkje ein stol i Python | [Opne i Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Explore.ipynb) · [Last ned for Jupyter](STOLAR/v2/Explore.ipynb) |
| Søkje og analysere lokalt | [SQLite med fritekstsøk · 66,5 MiB](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar.sqlite) |
| Opne tabellen i eit rekneark | [CSV og dei andre tabellformata](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/catalogue.zip) |
| Leggje silhuettar i same målestokk over kvarandre | [Framside, profil og ovanfrå · PNG og CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/silhouettes.zip) |
| Samanlikne oppriss av stolane | [Tre vinklar per modell](katalog/CLIENT.md#compare-models-from-three-angles) · [Vis i Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Explore.ipynb) |
| Lese heile postar i kode | [Parquet](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.parquet) · [JSONL](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.jsonl) · [JSON Schema](STOLAR/v2/schema.json) |
| Byggje ei nettvising | [JSON-indeks med lenkjer til komprimerte modellar](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/api.json) |
| Hente dei fullstendige 3D-modellane | [GLB-filer etter museum](STOLAR/v2/README.md#fullstendige-3d-modellar-etter-kjelde) · [Vel etter ID](katalog/CLIENT.md) |
| Finne forklaringar og dekning | [Alle 154 felt](STOLAR/v2/FIELDS.md) · [Tal for samlinga](STOLAR/v2/stats.json) |

Bruk `id` til å kople saman tabellane. Les inventarnummer som tekst. Slik finn du dei seks modellane som liknar mest på `CMA-126807` i SQLite.

```sql
SELECT c.id, c.title, c.institution, c.height_cm, c.width_cm, c.depth_cm,
       s.distance, c.museum_url
FROM shape_neighbors AS s JOIN chairs AS c ON c.id = s.target_id
WHERE s.chair_id = 'CMA-126807'
ORDER BY s.position;
```

Høgd, breidd og djupn gjeld heile møbelet og står i centimeter. 598 postar har eit eige mål for setehøgd. Høgda til sargen står i eit anna felt. Ukjende mål står tomme. [Feltoversikta](STOLAR/v2/FIELDS.md#coverage-by-source) viser kva kvar kjelde dekkjer.

## Samanlikn museum

Musea namngjev opphavspersonar eller verksemder for 1 877 stolar. Feltet `maker_status` skil mellom anonyme, uidentifiserte og uoppgjevne opphavspersonar når namnet manglar.

For 637 postar har vi [kopla opphavspersonar og verksemder på tvers av samlingane](katalog/data/README.md#same-opphavsperson-i-fleire-samlingar). Vel eit namn i galleriet for å finne fleire stolar. I SQLite viser `shared_makers` kor mange kjelder og stolar som høyrer til kvar gruppe. I `credits` finn du namnet, rolla og eventuelle atterhald frå museet.

## Om modellane

Modellane er laga med KI frå fotografi og tilpassa dei tre hovudmåla. GLB-filene brukar meter med Y-aksen opp. Fargar, ornament og delar som ligg i skjul på fotografiet, kan avvike frå originalen. Bruk kjeldemåla til samanlikning. Modellane er ikkje arbeidsteikningar.

Sjå [metode og kontrollar](katalog/README.md), [kjeldegrunnlag](katalog/data/README.md) og [vilkår for bruk](STOLAR/v2/TERMS.md). [MIT-lisensen](LICENSE) gjeld programkoden. Hald på kjeldelenkjer og kreditering når du brukar materiale vidare.

## Første utgåve

Vi har ført vidare 1 466 av dei 2 048 opphavlege postane og lagt til 2 775 nye. [Koplingstabellen](STOLAR/v2/v1-crosswalk.csv) viser kva som skjedde med kvar post. Der ein stol fell utanfor den nye utgåva, står grunnen i `reasons`. Du kan framleis opne [den første utgåva](https://github.com/lukketsvane/stolar-db/tree/a21e4b2f4844f026f80ba475bd8d24c788970d27) med dei opphavlege filene.

I den første CSV-fila står det 300 setehøgder. I [det korrigerte API-et for første utgåve](STOLAR/api.json) har vi teke ut 66 avviste mål og halde på dei 234 som er godkjende i [den reinsa tabellen](analyse/data/stolar_reinsa.csv). I den nye utgåva ligg 217 av desse måla i `legacy_seat_height_cm`. Vi brukar berre `seat_height_cm` når kjelda seier at målet gjeld setet. [Kontrollskriptet](STOLAR/setehogd.py) og [analysane](analyse/) høyrer til den første utgåva.
