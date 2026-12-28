"""Generate a source-by-source download guide from the completed GitHub release."""

from collections import Counter, defaultdict
import re

from .common import MUSEUMS, hashfile
from .notebooks import COLAB, EXPLORE, PUBLISH
from .schema import DOWNLOAD, GALLERY, RELEASE, TAG, VERSION

RAW = f"https://raw.githubusercontent.com/lukketsvane/stolar-db/{TAG}/STOLAR/v2/"


def amount(n):
    return f"{n:,}".replace(",", "\u202f")


def size(n):
    value, units = (n / (1 << 30), "GiB") if n >= 1 << 30 else (n / (1 << 20), "MiB")
    return f"{value:.1f} {units}".replace(".", ",") if value >= .1 else f"{amount((n + 1023) // 1024)} KiB"


def partition_table(index):
    """Fail if archive counts or part numbers disagree with the museum list."""
    parts = defaultdict(dict)
    for name, meta in index["files"].items():
        if meta["kind"] != "models":
            continue
        match = re.fullmatch(r"models-([A-Z]{2,8})-([0-9]{2,})\.zip", name)
        if not match or name != f"models-{match[1]}-{int(match[2]):02}.zip":
            raise ValueError("Unrecognised archive name: " + name)
        code, part = match[1], int(match[2])
        parts[code][part] = (name, meta["entries"], meta["bytes"])
    if set(parts) != set(index["sources"]) or sum(index["sources"].values()) != index["entries"]:
        raise ValueError("Inconsistent set of museums")
    lines = ["| Kjelde | Stolar | Samla storleik | Last ned GLB-filer etter delnummer |", "|---|---:|---:|---|"]
    for code, count in sorted(index["sources"].items(), key=lambda item: (-item[1], item[0])):
        files = parts[code]
        if sorted(files) != list(range(1, len(files) + 1)) or sum(v[1] for v in files.values()) != count:
            raise ValueError("Incomplete model archives for " + code)
        links = " · ".join(f"[{i:02}]({DOWNLOAD}{files[i][0]})" for i in sorted(files))
        total = size(sum(v[2] for v in files.values()))
        lines.append(f"| {MUSEUMS[code]} (`{code}`) | {amount(count)} | {total} | {links} |")
    return "\n".join(lines)


def write(web, index, rows, hub=None):
    """The web tree and the attachments refer to the same, immutable tag."""
    if (index["pilot"] or index["tag"] != TAG or index["version"] != VERSION
            or index["sources"] != dict(Counter(r["museum"] for r in rows))
            or index["catalogue_sha256"] != hashfile(web / "catalogue.jsonl")):
        raise ValueError("Cannot publish a guide for a different dataset")
    files = index["files"]
    example = next((r for r in rows if r["id"] == "O120564"), rows[0])
    key = example["id"]
    line = f" · [Hugging Face]({hub})" if hub else ""
    guide = f"""# STOLAR {VERSION}

Her finn du {amount(len(rows))} sitjemøblar. Kvar post har høgd, breidd og djupn i centimeter, datering, materiale, museum, inventarnummer, kjeldelenkjer, førehandsvising og ein eigen 3D-modell.

[Alle filer i utgåva]({RELEASE}){line} · [Feltforklaringar og dekning](FIELDS.md) · [JSON Schema](schema.json) · [Tal](stats.json) · [Vilkår](TERMS.md)

## Bla i samlinga

[Last ned katalogen i éi fil]({DOWNLOAD}stolar-compact.zip) ({size(files['stolar-compact.zip']['bytes'])}). Pakk ut `stolar.html` og opne fila i ein nyare nettlesar. Du kan søkje, sjå små bilete, samanlikne silhuettar og eksportere postar utan nettilgang. Vel «Hent 3D» for å hente lette modellar frå GitHub etter behov.

[Last ned galleriet]({GALLERY}). Pakk ut heile mappa og opne `index.html`. Du kan søkje, samanlikne opptil fire stolar og snu modellane utan nettilgang. Vel «Fargar i fotoet» for å finne til dømes blå stolar. På kvar objektside ser du fargeprøver frå museumsfotoet og kor stor del av dei utvalde biletpunkta kvar farge dekkjer. Lys og skugge påverkar resultata. Lenkjene til musea krev nett.

GitHub pakkar galleriet ved nedlasting. [Kontrollsummane for innhaldet]({DOWNLOAD}gallery.sha256) gjeld filene i mappa med `index.html`.

## Vel dataformat

| Fil | Innhald |
|---|---|
| [SQLite]({DOWNLOAD}stolar.sqlite) ({size(files['stolar.sqlite']['bytes'])}) | Heile databasen med fritekstsøk og eigne tabellar for mellom anna materiale, opphavspersonar, kjelder, foto og formtreff. |
| [CSV og datakatalog]({DOWNLOAD}catalogue.zip) ({size(files['catalogue.zip']['bytes'])}) | Inneheld `STOLAR.csv`, dei andre tabellformata, feltforklaringar, kontrollsummar og valideringsrapport. Les inventarnummer som tekst. Lister i CSV er JSON. |
| [Parquet]({RAW}catalogue.parquet) | Typar, lister og strukturerte felt for analyse. |
| [JSONL]({RAW}catalogue.jsonl) · [gzip]({RAW}catalogue.jsonl.gz) | Éin fullstendig post per linje. |
| [JSON-API]({RAW}api.json) | Kompakt indeks med direkte lenkjer til små 3D-modellar og førehandsvisingar. |
| [Alle førehandsvisingar]({DOWNLOAD}previews.zip) | Eitt WebP-bilete av kvar modell. |
| [Silhuettar]({DOWNLOAD}silhouettes.zip) ({size(files['silhouettes.zip']['bytes'])}) | PNG av kvar modell framfrå, frå sida og ovanfrå. CSV med målestokk, areal og kjelder. |
| [Kopling til første utgåve](v1-crosswalk.csv) | Alle dei 2 048 eldre ID-ane med status og grunngjeving for eventuelle utelatingar. |

I `catalogue.zip` ligg òg `views/train-00000-of-00001.parquet`. Kvar rad har eit bilete med tre oppriss av éin modell, frå framsida, sida og baksida. Alle tre brukar same målestokk. Ein eigen kolonne med silhuettar viser stolen ovanfrå i den tredje ruta. [Sjå korleis du hentar ut bileta](../../katalog/CLIENT.md#compare-models-from-three-angles), eller samanlikn dei i [Colab]({COLAB}{EXPLORE}).

Vi skil mellom totalhøgd, setehøgd og høgd til setesargen. Når eit sete har eit eige mål, kan du lese målepunktet i feltet med endinga `_label`. Uoppgjevne mål står tomme. Dei er aldri rekna ut frå modellen.

Nasjonalmuseet kan oppgi fleire høgder utan å seie kva del dei gjeld. Under «Mål og målepunkt» kan du samanlikne tala på museumssida med katalogen frå 2020. I databasen finn du dei i `dimension_readings`. Den første utgåva av STOLAR tolka nokre av desse måla som setehøgd. Du finn dei opphavlege API-verdiane i `legacy_seat_height_cm`. Søk etter setehøgd brukar berre mål som kjelda knyter til setet.

## Les katalogen med Hugging Face Datasets

Med Python-pakka `datasets` kan du lese alle postane frå GitHub utan å laste ned bilete og modellar. `train` omfattar heile samlinga. Bruk ID-en til å hente 3D-modellen.

```python
from datasets import load_dataset

url = "{RAW}catalogue.parquet"
chairs = load_dataset("parquet", data_files=url, split="train")
print(len(chairs), chairs[0]["id"], chairs[0]["title"], chairs[0]["museum_url"])
```

## Hent ein enkelt stol

[Opne dømet i Colab]({COLAB}{EXPLORE}) eller [last ned notatboka]({EXPLORE}) for å undersøkje ein stol i Jupyter. Du får måla, kjeldene, modellen og ei liste over liknande stolar. Skriv inn ein annan ID for å byte stol.

[Last ned verktøya]({DOWNLOAD}stolar-tools.zip), pakk ut filene og køyr kommandoen i mappa med `katalog/`. Du treng Python. Byt ut `{key}` med ID-en du er ute etter.

```sh
python3 -m katalog.download stolar --id {key}
```

Du finn modellen i `stolar/{example['model_path']}` og biletet i `stolar/{example['preview_path']}`. Last ned fleire ved å skrive ID-ane etter kvarandre. Sjå [rettleiinga](../../katalog/CLIENT.md) for heile samlinga og kontroll av filene.

Du kan òg velje stolar i galleriet. Trykk på «Last ned» og vel «ZIP med 3D-modellar» for å få lette GLB-filer, metadata og bruksvilkår. I `models.csv` står filstiane og kontrollsummane for dei lette modellane. Vil du ha dei fullstendige modellane, legg du `stolar.jsonl` frå utvalet i same mappe som `katalog/` og køyrer

```sh
python3 -m katalog.download stolar --selection stolar.jsonl
```

Den som forvaltar samlinga, kan òg [overføre utgåva til Hugging Face i Colab]({COLAB}{PUBLISH}). Notatboka startar med lokal kontroll. Opplasting krev ei eiga handling og skrivetilgang.

## Fullstendige 3D-modellar etter kjelde

Alle delane kan pakkast ut i same mappe som `catalogue.zip`. Tala i siste kolonne er separate filer. Vel alle delane i rada dersom du vil ha alt frå den kjelda. Finna samlar fleire institusjonar under `FI`.

{partition_table(index)}

Feltet `model_path` viser til den fullstendige GLB-fila i modellarkivet. `glb_url` i API-et viser til ein mindre versjon med Draco-komprimering for nett. Begge brukar meter og har Y-aksen opp. Kontrollsummane gjeld kvar sin versjon.

Modellane er laga med KI frå fotografi og tilpassa måla frå musea. Fargar, ornament, skøytar og delar som er skjulte på fotografiet, kan avvike frå originalen. Bruk mål frå kjelda til faglege samanlikningar. Sjå [metode og kontrollar](../../katalog/README.md).

[Kontrollsummar for filene]({DOWNLOAD}SHA256SUMS) · [Maskinlesbar arkivliste](stolar-archives.json) · [Kjeldeutval](selection.json)
"""
    with (web / "README.md").open("x", encoding="utf-8") as handle:
        handle.write(guide)
