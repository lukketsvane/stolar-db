# STOLAR 2.0.0

Her finn du 4 241 sitjemøblar. Kvar post har høgd, breidd og djupn i centimeter, datering, materiale, museum, inventarnummer, kjeldelenkjer, førehandsvising og ein eigen 3D-modell.

[Alle filer i utgåva](https://github.com/lukketsvane/stolar-db/releases/tag/stolar-v2.0.0) · [Feltforklaringar og dekning](FIELDS.md) · [JSON Schema](schema.json) · [Tal](stats.json) · [Vilkår](TERMS.md)

## Bla i samlinga

[Last ned katalogen i éi fil](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar-compact.zip) (33,0 MiB). Pakk ut `stolar.html` og opne fila i ein nyare nettlesar. Du kan søkje, sjå små bilete, samanlikne silhuettar og eksportere postar utan nettilgang. Vel «Hent 3D» for å hente lette modellar frå GitHub etter behov.

[Last ned galleriet](https://github.com/lukketsvane/stolar-db/archive/refs/tags/stolar-v2.0.0-gallery.zip). Pakk ut heile mappa og opne `index.html`. Du kan søkje, samanlikne opptil fire stolar og snu modellane utan nettilgang. Vel «Fargar i fotoet» for å finne til dømes blå stolar. På kvar objektside ser du fargeprøver frå museumsfotoet og kor stor del av dei utvalde biletpunkta kvar farge dekkjer. Lys og skugge påverkar resultata. Lenkjene til musea krev nett.

GitHub pakkar galleriet ved nedlasting. [Kontrollsummane for innhaldet](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/gallery.sha256) gjeld filene i mappa med `index.html`.

## Vel dataformat

| Fil | Innhald |
|---|---|
| [SQLite](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar.sqlite) (66,5 MiB) | Heile databasen med fritekstsøk og eigne tabellar for mellom anna materiale, opphavspersonar, kjelder, foto og formtreff. |
| [CSV og datakatalog](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/catalogue.zip) (79,3 MiB) | Inneheld `STOLAR.csv`, dei andre tabellformata, feltforklaringar, kontrollsummar og valideringsrapport. Les inventarnummer som tekst. Lister i CSV er JSON. |
| [Parquet](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.parquet) | Typar, lister og strukturerte felt for analyse. |
| [JSONL](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.jsonl) · [gzip](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.jsonl.gz) | Éin fullstendig post per linje. |
| [JSON-API](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/api.json) | Kompakt indeks med direkte lenkjer til små 3D-modellar og førehandsvisingar. |
| [Alle førehandsvisingar](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/previews.zip) | Eitt WebP-bilete av kvar modell. |
| [Silhuettar](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/silhouettes.zip) (10,9 MiB) | PNG av kvar modell framfrå, frå sida og ovanfrå. CSV med målestokk, areal og kjelder. |
| [Kopling til første utgåve](v1-crosswalk.csv) | Alle dei 2 048 eldre ID-ane med status og grunngjeving for eventuelle utelatingar. |

I `catalogue.zip` ligg òg `views/train-00000-of-00001.parquet`. Kvar rad har eit bilete med tre oppriss av éin modell, frå framsida, sida og baksida. Alle tre brukar same målestokk. Ein eigen kolonne med silhuettar viser stolen ovanfrå i den tredje ruta. [Sjå korleis du hentar ut bileta](../../katalog/CLIENT.md#compare-models-from-three-angles), eller samanlikn dei i [Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Explore.ipynb).

Vi skil mellom totalhøgd, setehøgd og høgd til setesargen. Når eit sete har eit eige mål, kan du lese målepunktet i feltet med endinga `_label`. Uoppgjevne mål står tomme. Dei er aldri rekna ut frå modellen.

Nasjonalmuseet kan oppgi fleire høgder utan å seie kva del dei gjeld. Under «Mål og målepunkt» kan du samanlikne tala på museumssida med katalogen frå 2020. I databasen finn du dei i `dimension_readings`. Den første utgåva av STOLAR tolka nokre av desse måla som setehøgd. Du finn dei opphavlege API-verdiane i `legacy_seat_height_cm`. Søk etter setehøgd brukar berre mål som kjelda knyter til setet.

## Les katalogen med Hugging Face Datasets

Med Python-pakka `datasets` kan du lese alle postane frå GitHub utan å laste ned bilete og modellar. `train` omfattar heile samlinga. Bruk ID-en til å hente 3D-modellen.

```python
from datasets import load_dataset

url = "https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0/STOLAR/v2/catalogue.parquet"
chairs = load_dataset("parquet", data_files=url, split="train")
print(len(chairs), chairs[0]["id"], chairs[0]["title"], chairs[0]["museum_url"])
```

## Hent ein enkelt stol

[Opne dømet i Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Explore.ipynb) eller [last ned notatboka](Explore.ipynb) for å undersøkje ein stol i Jupyter. Du får måla, kjeldene, modellen og ei liste over liknande stolar. Skriv inn ein annan ID for å byte stol.

[Last ned verktøya](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar-tools.zip), pakk ut filene og køyr kommandoen i mappa med `katalog/`. Du treng Python. Byt ut `O120564` med ID-en du er ute etter.

```sh
python3 -m katalog.download stolar --id O120564
```

Du finn modellen i `stolar/models/VA/O120564.glb` og biletet i `stolar/preview/VA/O120564.webp`. Last ned fleire ved å skrive ID-ane etter kvarandre. Sjå [rettleiinga](../../katalog/CLIENT.md) for heile samlinga og kontroll av filene.

Du kan òg velje stolar i galleriet. Trykk på «Last ned» og vel «ZIP med 3D-modellar» for å få lette GLB-filer, metadata og bruksvilkår. I `models.csv` står filstiane og kontrollsummane for dei lette modellane. Vil du ha dei fullstendige modellane, legg du `stolar.jsonl` frå utvalet i same mappe som `katalog/` og køyrer

```sh
python3 -m katalog.download stolar --selection stolar.jsonl
```

Den som forvaltar samlinga, kan òg [overføre utgåva til Hugging Face i Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Publish.ipynb). Notatboka startar med lokal kontroll. Opplasting krev ei eiga handling og skrivetilgang.

## Fullstendige 3D-modellar etter kjelde

Alle delane kan pakkast ut i same mappe som `catalogue.zip`. Tala i siste kolonne er separate filer. Vel alle delane i rada dersom du vil ha alt frå den kjelda. Finna samlar fleire institusjonar under `FI`.

| Kjelde | Stolar | Samla storleik | Last ned GLB-filer etter delnummer |
|---|---:|---:|---|
| Victoria and Albert Museum (`VA`) | 1 157 | 543,2 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-01.zip) · [02](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-02.zip) · [03](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-03.zip) · [04](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-04.zip) · [05](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-05.zip) · [06](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-06.zip) · [07](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-07.zip) · [08](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-VA-08.zip) |
| Finna (`FI`) | 860 | 459,9 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-01.zip) · [02](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-02.zip) · [03](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-03.zip) · [04](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-04.zip) · [05](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-05.zip) · [06](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-06.zip) · [07](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-FI-07.zip) |
| The Metropolitan Museum of Art (`MET`) | 750 | 400,3 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-01.zip) · [02](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-02.zip) · [03](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-03.zip) · [04](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-04.zip) · [05](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-05.zip) · [06](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MET-06.zip) |
| Nasjonalmuseet (`NM`) | 608 | 299,7 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NM-01.zip) · [02](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NM-02.zip) · [03](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NM-03.zip) · [04](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NM-04.zip) · [05](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NM-05.zip) |
| Rijksmuseum (`RM`) | 517 | 276,3 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-RM-01.zip) · [02](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-RM-02.zip) · [03](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-RM-03.zip) · [04](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-RM-04.zip) |
| Cooper Hewitt, Smithsonian Design Museum (`CH`) | 88 | 46,7 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-CH-01.zip) |
| Minneapolis Institute of Art (`MIA`) | 69 | 36,9 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MIA-01.zip) |
| Mobilier national (`MNF`) | 62 | 33,3 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MNF-01.zip) |
| Cleveland Museum of Art (`CMA`) | 54 | 28,8 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-CMA-01.zip) |
| National Museum of African American History and Culture, Smithsonian Institution (`NMAAHC`) | 27 | 14,4 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NMAAHC-01.zip) |
| Wien Museum (`WM`) | 18 | 9,6 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-WM-01.zip) |
| National Museum of American History, Smithsonian Institution (`NMAH`) | 11 | 5,8 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-NMAH-01.zip) |
| J. Paul Getty Museum (`JPGM`) | 9 | 4,9 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-JPGM-01.zip) |
| Museum für Kunst und Gewerbe Hamburg (`MKG`) | 4 | 2,1 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MKG-01.zip) |
| Museums Victoria (`MV`) | 3 | 1,6 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-MV-01.zip) |
| Art Institute of Chicago (`AIC`) | 2 | 1,1 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-AIC-01.zip) |
| Walters Art Museum (`WAM`) | 2 | 1,1 MiB | [01](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/models-WAM-01.zip) |

Feltet `model_path` viser til den fullstendige GLB-fila i modellarkivet. `glb_url` i API-et viser til ein mindre versjon med Draco-komprimering for nett. Begge brukar meter og har Y-aksen opp. Kontrollsummane gjeld kvar sin versjon.

Modellane er laga med KI frå fotografi og tilpassa måla frå musea. Fargar, ornament, skøytar og delar som er skjulte på fotografiet, kan avvike frå originalen. Bruk mål frå kjelda til faglege samanlikningar. Sjå [metode og kontrollar](../../katalog/README.md).

[Kontrollsummar for filene](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/SHA256SUMS) · [Maskinlesbar arkivliste](stolar-archives.json) · [Kjeldeutval](selection.json)
