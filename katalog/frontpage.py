"""Write the project README to stdout from a checked, published v2 web tree."""

from collections import Counter

from .card import FEATURED, gallery
from .common import DATA, V1, hashfile, read_rows
from .guide import DOWNLOAD, RAW, amount, partition_table, size
from .inputs import read_json
from .notebooks import COLAB, EXPLORE
from .publish import MINIMUM
from .schema import GALLERY, RELEASE, REPOSITORY, TAG, VERSION


def render(rows, index, stats, hub=None, *, extension=None):
    n = len(rows)
    if (index["pilot"] or n < MINIMUM or index["tag"] != TAG or index["version"] != VERSION
            or stats["entries"] != n or index["entries"] != n
            or stats["sources"] != index["sources"] or index["sources"] != dict(Counter(r["museum"] for r in rows))):
        raise ValueError("Project overview requires matching final records and download counts")
    partition_table(index)
    featured = [r for r in rows if r["id"] in FEATURED]
    if not featured:
        raise ValueError("No surviving example for the front page")
    example = next(key for key in FEATURED if any(r["id"] == key for r in featured))
    image_table = gallery(featured, prefix="STOLAR/v2/", note=(
        "Trykk på eit bilete for å opne museumsposten. Namna under bileta viser til vilkåra for kjeldefotoa."))
    compact_size = size(index["files"]["stolar-compact.zip"]["bytes"])
    db_size = size(index["files"]["stolar.sqlite"]["bytes"])
    extra = f" · [Hugging Face]({hub})" if hub else ""
    newer = ""
    if extension:
        if (extension["model_schema"] != VERSION or extension["models"] + extension["catalogue_only"]
                != extension["objects"] or sum(extension["institutions"].values()) != extension["objects"]):
            raise ValueError("Inconsistent extension and gallery editions")
        newer = f"""**[STOLAR {extension['version']}](STOLAR/hub/README.md) · {amount(extension['objects'])} katalogpostar frå {len(extension['institutions'])} institusjonar.** {amount(extension['models'])} postar har ein 3D-modell, og {amount(extension['seat_heights'])} har dokumentert setehøgd.

[Last ned tabellane og SQLite](STOLAR/hub/stolar-data.zip) · [Opne CSV](STOLAR/hub/objects.csv) · [Kontroller mål og kjelder utan nett](STOLAR/review/) · [Undersøk i Python](STOLAR/hub/Explore.ipynb) · [Kjelder og kontrollar](katalog/data/hub/)

## Galleri og modellar i {VERSION}

"""
    counted = stats["populated"]
    retained = counted["legacy_page_url"]
    return f"""# STOLAR

{newer}**{amount(n)} sitjemøblar frå {len(stats['institutions'])} institusjonar.** Kvar post har ein eigen 3D-modell, ei førehandsvising, mål, datering, materiale, inventarnummer og lenkjer til kjeldene.

[Katalogen i éi fil · {compact_size}]({DOWNLOAD}stolar-compact.zip) · [Galleri med alle modellane]({GALLERY}) · [Vel filer og museum](STOLAR/v2/README.md) · [Utgåve {VERSION}]({RELEASE}){extra}

[English download guide](katalog/CLIENT.md) · [Field definitions and coverage](STOLAR/v2/FIELDS.md) · [Rights and credits](STOLAR/v2/TERMS.md)
{image_table}
## Bla i samlinga

Pakk ut `stolar.html` og opne fila i ein nyare nettlesar. Søk etter namn eller inventarnummer og filtrer på materiale, mål og fargar i museumsfotoet. Samanlikn silhuettane av opptil fire stolar i same målestokk. Vel «Hent 3D» for å snu ein modell. Då hentar nettlesaren modellen frå GitHub.

Vil du bruke alle 3D-modellane utan nettilgang, kan du pakke ut heile galleriet og opne `index.html`. Under «Næraste 3D-former» finn du stolar med liknande form og mål i begge utgåvene. [Sjå eit døme med fire stolar](katalog/gallery/README.md).

## Bruk dataa

| Eg vil | Fil eller rettleiing |
|---|---|
| Undersøkje setehøgd og overflata til modellane | [Målerutenett, delmål og samanlikning med museumsmåla](STOLAR/surfaces/README.md) |
| Undersøkje ein stol i Python | [Opne i Colab]({COLAB}{EXPLORE}) · [Last ned for Jupyter](STOLAR/v2/{EXPLORE}) |
| Søkje og analysere lokalt | [SQLite med fritekstsøk · {db_size}]({DOWNLOAD}stolar.sqlite) |
| Opne tabellen i eit rekneark | [CSV og dei andre tabellformata]({DOWNLOAD}catalogue.zip) |
| Leggje silhuettar i same målestokk over kvarandre | [Framside, profil og ovanfrå · PNG og CSV]({DOWNLOAD}silhouettes.zip) |
| Samanlikne oppriss av stolane | [Tre vinklar per modell](katalog/CLIENT.md#compare-models-from-three-angles) · [Vis i Colab]({COLAB}{EXPLORE}) |
| Lese heile postar i kode | [Parquet]({RAW}catalogue.parquet) · [JSONL]({RAW}catalogue.jsonl) · [JSON Schema](STOLAR/v2/schema.json) |
| Byggje ei nettvising | [JSON-indeks med lenkjer til komprimerte modellar]({RAW}api.json) |
| Hente dei fullstendige 3D-modellane | [GLB-filer etter museum](STOLAR/v2/README.md#fullstendige-3d-modellar-etter-kjelde) · [Vel etter ID](katalog/CLIENT.md) |
| Finne forklaringar og dekning | [Alle {stats['fields']} felt](STOLAR/v2/FIELDS.md) · [Tal for samlinga](STOLAR/v2/stats.json) |

Bruk `id` til å kople saman tabellane. Les inventarnummer som tekst. Slik finn du dei seks modellane som liknar mest på `{example}` i SQLite.

```sql
SELECT c.id, c.title, c.institution, c.height_cm, c.width_cm, c.depth_cm,
       s.distance, c.museum_url
FROM shape_neighbors AS s JOIN chairs AS c ON c.id = s.target_id
WHERE s.chair_id = '{example}'
ORDER BY s.position;
```

Høgd, breidd og djupn gjeld heile møbelet og står i centimeter. {amount(counted['seat_height_cm'])} postar har eit eige mål for setehøgd. Høgda til sargen står i eit anna felt. Ukjende mål står tomme. [Feltoversikta](STOLAR/v2/FIELDS.md#coverage-by-source) viser kva kvar kjelde dekkjer.

## Samanlikn museum

Musea namngjev opphavspersonar eller verksemder for {amount(counted['makers'])} stolar. Feltet `maker_status` skil mellom anonyme, uidentifiserte og uoppgjevne opphavspersonar når namnet manglar.

For {amount(counted['maker_matches'])} postar har vi [kopla opphavspersonar og verksemder på tvers av samlingane](katalog/data/README.md#same-opphavsperson-i-fleire-samlingar). Vel eit namn i galleriet for å finne fleire stolar. I SQLite viser `shared_makers` kor mange kjelder og stolar som høyrer til kvar gruppe. I `credits` finn du namnet, rolla og eventuelle atterhald frå museet.

## Om modellane

Modellane er laga med KI frå fotografi og tilpassa dei tre hovudmåla. GLB-filene brukar meter med Y-aksen opp. Fargar, ornament og delar som ligg i skjul på fotografiet, kan avvike frå originalen. Bruk kjeldemåla til samanlikning. Modellane er ikkje arbeidsteikningar.

Sjå [metode og kontrollar](katalog/README.md), [kjeldegrunnlag](katalog/data/README.md) og [vilkår for bruk](STOLAR/v2/TERMS.md). [MIT-lisensen](LICENSE) gjeld programkoden. Hald på kjeldelenkjer og kreditering når du brukar materiale vidare.

## Første utgåve

Vi har ført vidare {amount(retained)} av dei 2 048 opphavlege postane og lagt til {amount(n - retained)} nye. [Koplingstabellen](STOLAR/v2/v1-crosswalk.csv) viser kva som skjedde med kvar post. Der ein stol fell utanfor den nye utgåva, står grunnen i `reasons`. Du kan framleis opne [den første utgåva]({REPOSITORY}/tree/{V1}) med dei opphavlege filene.

I den første CSV-fila står det 300 setehøgder. I [det korrigerte API-et for første utgåve](STOLAR/api.json) har vi teke ut 66 avviste mål og halde på dei 234 som er godkjende i [den reinsa tabellen](analyse/data/stolar_reinsa.csv). I den nye utgåva ligg {amount(counted['legacy_seat_height_cm'])} av desse måla i `legacy_seat_height_cm`. Vi brukar berre `seat_height_cm` når kjelda seier at målet gjeld setet. [Kontrollskriptet](STOLAR/setehogd.py) og [analysane](analyse/) høyrer til den første utgåva.
"""


def main():
    rows = list(read_rows(DATA / "catalogue.jsonl"))
    index = read_json(DATA / "stolar-archives.json")
    info = read_json(DATA / "web.json")
    if (index["catalogue_sha256"] != hashfile(DATA / "catalogue.jsonl")
            or index["catalogue_sha256"] != info["catalogue_sha256"]):
        raise ValueError("The web catalogue and download index disagree")
    for row in rows:
        if row["id"] in FEATURED and hashfile(DATA / row["preview_path"]) != row["preview_sha256"]:
            raise ValueError("Preview mismatch for " + row["id"])
    extension = DATA.parent / "hub" / "release.json"
    print(render(rows, index, read_json(DATA / "stats.json"), info.get("hub"),
                 extension=read_json(extension) if extension.exists() else None), end="")


if __name__ == "__main__":
    main()
