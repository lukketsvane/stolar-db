# Slik byggjer vi STOLAR

[Det utvida STOLAR-registeret](../STOLAR/hub/README.md) samlar fleire museum og skil katalogpostar frå modellane. Sjå [bygging og kontroll for Hugging Face](hub/README.md), [dei nye kjeldeuttrekka](data/hub/README.md) og [endringar per post](../STOLAR/hub/review/changes.csv). Rettleiinga nedanfor gjeld 2.0.0.

Vil du bruke samlinga? [Nedlastingsrettleiinga](CLIENT.md) viser korleis du kan hente til dømes éin stol, alle modellane frå eit museum eller heile databasen. Du treng berre Python for å hente og kontrollere filene. Les [vilkår og kreditering](TERMS.md) før du brukar materiale vidare.

Resten av denne sida er for deg som vil etterprøve utvalet eller byggje ei ny utgåve. Alle kommandoane tek utgangspunkt i rota av Git-prosjektet. Hald arbeidsmappa utanfor prosjektet. Ta vare på den gamle utgåva medan du byggjer ei ny.

## Kontroller kjeldene utan å hente modellane

Til vanleg bruk treng du ikkje klone prosjektet. Vil du arbeide med koden og kjeldene, kan du avgrense klonen til den valde utgåva og hoppe over LFS-innhaldet.

```sh
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 --single-branch --branch stolar-v2.0.0 https://github.com/lukketsvane/stolar-db.git
cd stolar-db
```

Vi har testa med Linux, Python 3.12 og SQLite med FTS5. Set opp eit virtuelt miljø og vel ei eiga arbeidsmappe. Du kan hoppe over nedlastinga av dei store LFS-filene når du klonar Git-prosjektet med `GIT_LFS_SKIP_SMUDGE=1`.

```sh
W="$HOME/stolar-arbeid"
python3.12 -m venv "$W/venv"
. "$W/venv/bin/activate"
python -m pip install -r katalog/requirements.txt
python -m katalog.inputs "$W"
python -m katalog.photo_audit "$W" --restore
```

[Oversikta over kjeldefilene](data/README.md) forklarer opphavet til dataa. I arbeidsmappa kan du no undersøkje utvalet.

| Fil i arbeidsmappa | Kva du kan kontrollere |
|---|---|
| `working.jsonl` | Alle stolane som oppfyller kjeldekrava, med mål, datering, materiale, opphav og kreditering. |
| `current_exclusions.json` | Grunnar til at andre observasjonar fall bort. |
| `model_inputs.jsonl` | Kandidatane som står att etter at vi har teke ut tidlegare underkjende modellar. |
| `legacy-manifest.json` | Lenkjer og kontrollsummar for historiske 3D-modellar. |
| `photos.jsonl` og `photo_pairs.jsonl` | Kjenneteikna til museumsfotoa og lista over like motiv. |

Inventarnummer er tekst. Hald på innleiande nullar, skiljeteikn og bokstavendingar. Vi brukar `id` som nøkkel i STOLAR. Ved samanstilling med eit museum kontrollerer vi òg `source_id` og `accession`. `museum` er kjeldekoden. Fleire institusjonar deler koden `FI` gjennom Finna.

## Finn att ein stol frå den første utgåva

[Koplingstabellen](../STOLAR/v2/v1-crosswalk.csv) har éi rad for kvar av dei 2 048 opphavlege ID-ane. Søk etter `Objekt-ID` frå den gamle CSV-fila i kolonnen `id`. Opne `legacy_page_url` for å sjå originalposten slik han stod i den første utgåva. Den same lenkja ligg under «Kjelder og rettar» i galleriet for stolane som er med vidare.

| `status` | Kva skjedde med posten? |
|---|---|
| `included` | Stolen har same ID i den nye utgåva. `model_path` viser til den nye fila, og `model_method` fortel kva modell som ligg til grunn. |
| `source_exclusion` | Kjelda oppfylte ikkje alle krava. Til dømes kan det mangle mål eller eit eigna bilete av éin stol. |
| `model_or_photo_exclusion` | Modellen eller fotografiet fall bort i kontrollen. Det kan mellom anna skje når fleire inventarnummer deler fotografi. |

Feltet `reasons` skil grunnane med teiknet `|`. Ein kode som `same_photo_variant:O123` viser kva post vi brukte fotografiet til. Det seier ingenting om dei to inventarnummera gjeld same fysiske stol. Der den nye utgåva manglar ein modell, står modellfelta tomme.

Ved bygging treng du `STOLAR/pages/`, `STOLAR/api.json` og `STOLAR/STOLAR.csv`. Vi kontrollerer alle tre mot kvarandre og finn riktig side med objekt-ID og museumslenkje. Fleire stolar kan ha heilt lik tittel.

## Finn stolar med fleire nemningar

Ein samanleggbar armstol kan stå under både «Klappstol» og «Armstol». Vel «Vis alle» i typefilteret og søk på norsk, engelsk eller ei nemning i museumsposten. Du får éin post per gjenstand sjølv om du vel begge typane.

Felta `type` og `type_en` viser hovudtypen. I `type_terms` står kvar særskild nemning saman med kjeldefeltet og den opphavlege ordlyden. Vi ser først etter ord i nemninga og tittelen, deretter i delnemningar, andre titlar og emneord. Utan nærare nemning brukar vi «Stol» og ei tom liste. Desse typane kjem frå teksten. Vi brukar ikkje forma på 3D-modellen til å avgjere kva stolen heiter.

```sql
SELECT c.id, c.title, t.label_nn, t.source_field, t.matched_text
FROM chairs AS c JOIN type_terms AS t ON t.chair_id = c.id
WHERE t.label_en = 'armchair' AND c.type_en = 'folding chair'
ORDER BY c.id
```

## Søk etter personar, firma og byggjemåte

Under «Opphavspersonar og firma» i galleriet kan du søkje på ulike namneformer. Vel til dømes Verner Panton for å sjå stolar frå fleire museum. Talet ved kvart namn viser kor mange stolar du får med dei andre filtra du har valt. Trykk på namnet ein gong til for å ta bort filteret.

Under «Byggjemåte og detaljar» kan du avgrense utvalet til stolar med til dømes kabriolbein eller svingunderstell. I «Søkjeord frå museumsposten» på kvar stol kan du lese uttrykket museet har brukt. [Kjeldeoversikta](data/README.md#byggjemåte-og-detaljar) viser korleis du kan gjere det same i SQLite.

## Finn stolar etter farge i museumsfotoet

Fargeprøvene ligg i `photo_palette`, med éi til fire prøver per stol. Summen av `share_pct` er 100. Fleire nyansar kan høyre til same fargegruppe. Denne spørringa finn stolar der minst ein firedel av dei utvalde biletpunkta er blå.

```sql
SELECT c.id, c.title, c.museum_url, SUM(p.share_pct) AS blue_pct
FROM chairs AS c JOIN photo_palette AS p ON c.id = p.chair_id
WHERE p.family = 'blue'
GROUP BY c.id, c.title, c.museum_url
HAVING SUM(p.share_pct) >= 25
ORDER BY blue_pct DESC, c.id;
```

Lys, skugge og bakgrunn kan påverke fargane. Sjå [metoden og kjeldene](data/README.md#fargar-i-museumsfotoa) for fleire detaljar.

## Samanlikn eldre og nyare katalogpostar

Vel «Med eldre katalogpost» i galleriet for å finne stolar med historiske kjelder frå Nasjonalmuseet og The Met. Vel «Skilnader mellom katalogane» for å sjå avvik. Opne «Eldre katalogpost» på ein stol for å lese begge verdiane. Ei tom liste i `catalogue_differences` kan tyde at dei samanlikna felta er like, eller at vi manglar ein eldre post. Sjå [felta vi samanliknar](data/README.md#kva-samanliknar-vi).

```sql
SELECT c.id, c.earlier_catalogue, d.previous_value, d.current_value
FROM catalogue_differences AS d JOIN chairs AS c ON c.id = d.chair_id
WHERE d.field = 'medium'
ORDER BY c.id;
```

## Vel modellar etter korleis dei heng saman

I galleriet kan du velje «Éi samanhengande overflate» under «Meir om postane». I SQLite, Parquet eller CSV brukar du `components = 1`. Talet gjeld den fullstendige GLB-fila før komprimering for nettvising.

For modellar med fleire delar forklarer `component_note` kva delar som ligg kvar for seg. Det kan vere ein stolrygg, eit understell, ein utskoren detalj eller einskilde trådar i ein fletta setevev. Ein del kan røre ved ein annan utan at dei deler punkt i modellen. Talet på delar i modellen seier difor lite om korleis stolen er bygd. Ein samanhengande modell kan òg ha feil i skøytar og ornament.

## Sjå kva bein vi har justert mot golvet

I nokre rekonstruksjonar enda eitt eller fleire stolbein litt over golvet. Når fotoet viser fire tydelege føter, kan vi justere høgda på den nedste delen av understellet utan å flytte setet. Breidda, djupna og totalhøgda er dei same. Vi gjer dette berre etter gjennomgang av den einskilde modellen.

Feltet `foot_fit` viser korleis vi gjorde det. Når beina står fritt nedst (`separate_legs`), justerer vi dei kvar for seg. Der låge tverrstag bind beina saman (`linked_frame`), varierer vi justeringa gradvis langs staga. Verdien `unchanged` tyder at vi hoppa over denne tilpassinga. Modellen kan likevel ha andre endringar som er dokumenterte i `geometry_note`.

I galleriet vel du «Modell med justerte stolbein» under «Meir om postane». Opne «Modell og filer» på stolen for å sjå avstanden ved kvart bein.

`foot_adjustments` inneheld fire oppføringar for kvar tilpassa modell. `corner` identifiserer beinet med forteikna til X- og Z-koordinatane. `gap_mm` er avstanden frå beinet til golvet før justeringa. `fixed_above_mm` er høgda der justeringa tek slutt. Desse måla gjeld modellen. Eit tomt felt i form av `[]` tyder at vi ikkje har gjort ei slik tilpassing.

```sql
SELECT chair_id, MAX(gap_mm) AS largest_gap_mm
FROM foot_adjustments
GROUP BY chair_id
ORDER BY largest_gap_mm DESC, chair_id
LIMIT 10;
```

## Sjå kvar vi har fylt ut mellomrom i ein modell

På nokre modellar mangla eit stykke av ei sprosse, ein tverrpinne, eit bein eller eit ornament. Der fotografiet og endane som stod att, viste kvar stykket høyrde heime, har vi fylt ut mellomrommet. Du finn desse modellane ved å velje «Modell med utfylte mellomrom i ramma» under «Meir om postane». Opne ein stol og vel «Vis utfyllingar». Markeringane følgjer modellen når du snur han. Dei er synlege også på baksida.

`geometry_note` forklarer tilpassinga. I `frame_repairs` finn du dei to festepunkta inne i modellen og radiusen vi brukte. Dette er overslag i millimeter. Origo ligg midt i grunnflata ved golvet, med Y-aksen opp. Del på 1 000 for å få koordinatane i meter slik dei står i GLB-fila. Lengda omfattar òg dei delane av stykket som ligg inne i ramma. Opplysningane gjeld arbeidet med 3D-modellen. Dei seier ingenting om restaurering av sjølve stolen.

`arc_y_mm` og `arc_z_mm` fortel kor langt midten av ein bøygd sprosse ligg frå den rette linja mellom festepunkta, langs kvar akse. For eit rett stykke er begge verdiane null.

Spørjinga under viser éi rad per stykke, i den rekkjefølgja vi la dei inn. Bruk `WHERE json_array_length(frame_repairs) = 0` i `chairs` for å velje modellar utan slike utfyllingar.

```sql
SELECT chair_id, position, kind, x1_mm, y1_mm, z1_mm, x2_mm, y2_mm, z2_mm, radius_mm, arc_y_mm, arc_z_mm
FROM frame_repairs
ORDER BY chair_id, position;
```

## Slå opp merke og innskrifter

Vel «Merke og innskrifter» i filteret for å sjå stolar med slike opplysningar. Søk etter til dømes `FINMAR`. Når fleire gjenstandar har same tekst, kan du opne alle treffa frå oppføringa. Postane viser òg plassering og teknikk når museet har registrert det.

```sql
SELECT c.id, c.accession, m.text, m.location, m.method, m.note, c.museum_url
FROM marks AS m JOIN chairs AS c ON c.id = m.chair_id
WHERE m.text LIKE '%FINMAR%'
ORDER BY c.id, m.position;
```

[Les om kjeldeutval og nummerering](data/README.md#merke-og-innskrifter).

## Samanlikn stolar frå same sett

Vel «Del av par, sett eller møblement» under «Meir om postane». I detaljane for ein stol kan du sjå dei andre medlemmene, velje stolar til samanlikning eller opne heile gruppa. Eit par kan òg inngå i eit større sett. Talet viser kor mange som er med i denne utgåva av STOLAR.

I `catalogue_groups` ser du om koplinga kjem frå ei lenkje i katalogen eller frå museumstitlar og inventarnummer vi har kontrollert. Felles hovudpost og felles nummerserie er eigne grupper for oppslag. [Les om kjeldegrunnlaget](data/README.md#par-sett-og-møblement).

```sql
SELECT g.kind, g.basis, g.reference, c.id, c.accession, c.title, c.height_cm
FROM catalogue_groups AS g JOIN chairs AS c ON c.id = g.chair_id
WHERE g.group_id IN (SELECT group_id FROM catalogue_groups WHERE chair_id = 'MET-453233')
ORDER BY g.group_id, c.accession;
```

## Samanlikn forma på 3D-modellane

Vel «Form og volum i 3D» i galleriet. Stolpane viser kor mykje plass modellen tek samanlikna med den minste omsluttande boksen langs koordinataksane og det konvekse hylsteret. Når du vel «Vis omriss og sentrum», får du sjå boksen, omrisset av hylsteret og volumsentrum frå den synsvinkelen du vel.

Omrisset følgjer den forenkla nettmodellen. [Tala](morphology.py) og punktet for volumsentrum er rekna frå trekantane i den fulle GLB-fila. Vi brukar den ferdige modellen etter skalering og eventuelle reparasjonar. Desse måla kan difor avvike frå analysar av eldre punktskyer og modellar med andre mål.

| Felt | Utrekning |
|---|---|
| `solid_fraction` | Modellvolum delt på volumet av boksen. |
| `hull_box_fraction` | Volumet av det konvekse hylsteret delt på volumet av boksen. |
| `model_hull_fraction` | Modellvolum delt på volumet av hylsteret. |
| `sphericity` | Overflatearealet til ei kule med same volum delt på overflatearealet til modellen. |
| `inertia_ratio` | Minste hovudtregleiksmoment delt på det største, målt om volumsentrum. |

Rekninga av volumsentrum og tregleik føreset jamn tettleik. For å undersøkje vekta eller stabiliteten til den verkelege stolen treng du òg kunnskap om materiala og samanføyinga. Tala for flateretning er vekta etter areal. Skrå flater mellom gruppene går ikkje inn i prosentane.

Dette søket finn fem små modellvolum i høve til det konvekse hylsteret. Vi avgrensar utvalet til samanhengande modellar som er mellom 80 og 100 cm høge, utan estimerte stykke i rammeverket.

```sql
SELECT id, title, institution, round(1000 * model_volume_m3, 2) AS liter,
       round(100 * model_hull_fraction, 1) AS prosent
FROM chairs
WHERE height_cm BETWEEN 80 AND 100
  AND components = 1 AND json_array_length(frame_repairs) = 0
ORDER BY model_hull_fraction, id LIMIT 5;
```

## Mål silhuettane

I galleriet kan du velje to til fire stolar, opne samanlikninga og trykkje på «Legg silhuettar over kvarandre». Stolane står på same golv og har same målestokk. Når du ser dei ovanfrå, legg vi midtpunkta i dei ytre boksane over kvarandre. Trykk på ein stol i teiknforklaringa for å skjule eller vise han utan å endre målestokken.

[Silhuettarkivet](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/silhouettes.zip) inneheld éi PNG-fil per stol og mål i `silhouettes.csv`. I Parquet-fila under `views/` ligg dei same PNG-filene i kolonnen `silhouettes`. Lenkja i JSON-API-et heiter `silhouettes_url`.

Kvar PNG-fil har tre ruter på 320 × 320 pikslar. Den første viser modellen frå +Z, den andre frå +X og den tredje frå +Y. Det svarar som oftast til framsida, profilen og stolen ovanfrå. I den tredje ruta går +Z nedover. Midtpunktet i kvar rute svarar til midtpunktet i den ytre boksen rundt modellen. Det lengste målet dekkjer 316 pikslar.

Vi brukar den fullstendige GLB-fila. Ein piksel er kvit dersom ein stråle gjennom sentrum av pikselen treffer minst éin trekant. Kvar piksel tel berre éin gong. For å finne arealet i cm² gonger du talet på kvite pikslar med kvadratet av `projection_pixel_mm / 10`. `projection_pixel_mm` er målestokken i mm per piksel. I tabellane finn du resultata i `front_projection_cm2`, `side_projection_cm2` og `top_projection_cm2`. Kor nøyaktig talet er, kjem an på både modellen og oppløysinga. Arealet sett ovanfrå tek med både rygg, armlene og bein.

## Finn liknande former

Opne «Næraste 3D-former» i galleriet for å samanlikne ein stol med opptil seks andre. Feltet `shape_neighbors` og SQLite-tabellen med same namn brukar dei store GLB-filene. Du kan finne dei næraste formene til ein bestemt stol slik i SQLite.

```sql
SELECT c.id, c.title, c.institution, c.dating, s.distance
FROM shape_neighbors AS s JOIN chairs AS c ON c.id = s.target_id
WHERE s.chair_id = 'O120564'
ORDER BY s.position;
```

Lågare avstand tyder likare form etter denne metoden. Avstanden har inga måleining. Han seier ingenting om slektskap mellom formgjevarar. Sjølv det næraste treffet kan skilje seg mykje frå ein uvanleg stol. For koplingar frå musea kan du slå opp i `related_objects` eller i SQLite-visinga `linked_chairs`.

Vi deler høgda i 16 lag. Tyngdepunktet i kvar trekant avgjer kva lag han høyrer til. Vi fordeler arealet på åtte intervall for kvart av fire mål i laget.

| Mål | Vekt |
|---|---:|
| Avstand frå midtplanet i breidda som del av halve breidda | 0,2 |
| Avstand frå midtplanet i djupna som del av halve djupna | 0,2 |
| Avstand frå den loddrette midtaksen som del av halve diagonalen i grunnflata | 0,4 |
| Absoluttverdi av den loddrette komponenten til einingsnormalen | 0,2 |

Vi deler på samla overflateareal og jamnar ut kvart rutenett i begge retningar med vektene ¼, ½, ¼. Vi tek kvadratrota av dei vekta verdiane. Vi legg til dei naturlege logaritmane av breidd/høgd og djupn/høgd med faktor 0,35 og av høgd i meter med faktor 0,2. Vi måler euklidsk avstand mellom dei 515 tala for kvar stol, rundar av til seks desimalar og sorterer like avstandar etter ID.

Vi hoppar over fotogruppa til sjølve stolen og tek med høgst eitt treff frå kvar anna fotogruppe. To stolar kan ha same innbyrdes avstand utan å kome med på begge trefflistene. Fotogruppene og utvalet kan endre seg mellom utgåver.

Har du henta heile utgåva med alle modellane, kan du rekne ut og kontrollere alle treffa på nytt med `python -m katalog.similarity MAPPE`. Bruk mappa som inneheld `catalogue.jsonl` og `models/`.

## Bygg modellane

Dette er ei stor køyring. Du treng tilgang til kjeldene, plass til fleire titals GB, ein C++17-kompilator, Git og Node.js med npm. `katalog.fetch` kontrollerer SHA-256 for kvar fil. Eit bilete kan vere endra eller fjerna sidan vi henta det. Ved avvik må du undersøkje kjelda før du tek i bruk eit nytt foto. Vil du ha nøyaktig den publiserte geometrien, kan du hente modellarkiva direkte.

```sh
python -m pip install -r katalog/requirements-reconstruct.txt
npm ci --prefix katalog
c++ -O3 -std=c++17 -fPIC -shared katalog/raster.cpp -o "$W/raster.so"
git clone https://github.com/VAST-AI-Research/TripoSR.git "$W/TripoSR"
I="$W/model_inputs.jsonl"
python -m katalog.fetch "$W" --input "$I" --weights --photos --originals --museum-models
```

Du kan kontrollere sjølve kjeldebileta i tillegg til dei lagra fingeravtrykka. Då må du òg hente bilete av kandidatar som fall bort ved modellkontrollen.

```sh
python -m katalog.fetch "$W" --photos --archived-photos
python -m katalog.photo_audit "$W"
python -m katalog.colours "$W" --verify
```

Originalmodellane i Git LFS er knytte til [den historiske utgåva](https://github.com/lukketsvane/stolar-db/tree/a21e4b2f4844f026f80ba475bd8d24c788970d27/STOLAR). For nye rekonstruksjonar skil IS-Net ut stolen frå bakgrunnen. Vi brukar [denne versjonen av TripoSR](https://github.com/VAST-AI-Research/TripoSR/tree/107cefdc244c39106fa830359024f6a2f1c78871) på CPU. Programmet les kjeldekoden frå Git-objektet. Modellvektene er låste med kontrollsummar i [fetch.py](fetch.py).

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m katalog.foreground "$W" --input "$I" --threads 1
python -m katalog.reconstruct "$W" --input "$I" --threads 1
python -m katalog.meshes "$W" --input "$I" --raster "$W/raster.so"
python -m katalog.check_assets "$W" --input "$I"
python -m katalog.selection "$W"
```

* Bruk `--ids` på `fetch`, `foreground`, `reconstruct` og `meshes` for å prøve nokre få objekt. For å sjå eit førebels utval medan arbeidet går, bruk `--allow-pending` på `check_assets` og `selection`. Prøvefilene frå utvalet har prefikset `pilot-`.
* Rekonstruksjonen låser eitt objekt om gongen. Du kan køyre fleire prosessar dersom du har nok minne. Opprett fila `pause` i arbeidsmappa for å stoppe etter pågåande objekt. Flytt fila og køyr kommandoen på nytt for å halde fram. Bruk ei ny arbeidsmappe dersom du endrar kjeldebilete eller innstillingar.
* Ei visuell retting er knytt til ein bestemt stol. Ved ombygging av ein godkjend erstatningsmodell kontrollerer vi både fotoet og råmodellen. Ulike maskiner og bibliotek kan gi ulike flyttalsresultat. Kontroller geometrien på nytt ved avvik.
* `models` inneheld ferdige GLB-filer. Vi legg stolen med Y-aksen opp og skalerer til dei registrerte måla i meter. `preview` og `side` viser to ulike vinklar. Samanlikn med fotoet i `media`, særleg bein, sprosser, armlene, lause bitar og skråstilte objekt. Sjå [kontrollane av geometrien](inspect_glb.py) og [utvalskrava](selection.py).
* To like bilete kan vise ulike eksemplar. To ulike bilete kan vise same stol. Nærskylde motiv får ei gruppe i `photo_group_id`. Gruppa er eit hjelpemiddel for kontroll og for deling av datasett. Det finst ingen garanti for at ulike grupper viser ulike design.

## Kontroller og pakk utgåva

`selection.json` forklarer kva som kom med og kva som vart utelate. Den ordinære utgåva krev minst 3 001 ulike objekt og ingen uavklarte modellkontrollar. `selected.jsonl` gir eitt objekt per linje. Køyr heile kontrollen av dei valde filene på nytt før du pakkar dei.

```sh
python -m katalog.check_assets "$W" --input "$W/selected.jsonl" --force
python -m katalog.selection "$W"
python -m katalog.release "$W" "$W/utgaave"
python -m katalog.publish "$W/utgaave"
python -m katalog.lod "$W" --input "$W/selected.jsonl"
python -m katalog.distribute "$W" "$W/utgaave" "$W/nettdata" "$W/arkiv"
```

`katalog.release` køyrer glTF-kontrollen frå Khronos og samanliknar alle felt i JSONL, CSV, SQLite og Parquet. Frå kvar GLB lagar vi òg eit bilete med tre oppriss i same målestokk. Vi les tilbake kvart bilete frå den ekstra Parquet-fila i `views/` og sjekkar koplinga til modellen. `katalog.publish` utan ekstra val kontrollerer filene lokalt. Sjå [rettleiinga for publisering](CLIENT.md#optional-publication-to-hugging-face) for opplasting til Hugging Face.

`katalog.distribute` lagar nettdata for `STOLAR/v2`, små modellar med Draco-komprimering, ei lokal utgåve av galleriet og nedlastingsarkiv for GitHub. Både nettdata og arkiv skal ha nye, eigne utmapper. Prøv å byggje opp att heile utgåva frå arkiva i ei tom mappe.

Filene i `SHA256SUMS` og sjølve kontrollsumfila ligg på ei eiga grein, `stolar-v2.0.0-files`. Den lokale fila `stolar-offline.zip` er grunnlaget for eit eige Git-merke, `stolar-v2.0.0-gallery`, med dei utpakka filene i rota. GitHub pakkar dei på nytt ved nedlasting. Bruk `gallery.sha256` til å kontrollere innhaldet frå mappa med `index.html`. Bruk nye versjonsnamn ved neste utgåve.

`stolar.html` har den same tabellen i gzip-format, 216 × 216 pikslars førehandsvisingar og dei fullstendige silhuettane. Fila inneheld òg skrift, programkode og lisensar. Du kan søkje og samanlikne silhuettar utan nett. Visaren hentar berre modellane du ber om frå GitHub. I den utpakka utgåva av `stolar-offline.zip` er modellane lokale og førehandsvisingane 384 × 384 pikslar.

Nettmodellen skal ha like mange samanhengande delar som arkivmodellen. Om ei forenkling skil lag på tynne sprosser eller fletter, prøver vi med fleire trekantar og om nødvendig med heile modellen. Etter Draco-komprimering dekodar vi modellen og sjekkar trekantane, kantane, storleiken og talet på delar på nytt. Dersom komprimeringa deler eit punkt i fleire, brukar vi sekvensiell koding. Om ein trekant får null areal, aukar vi presisjonen på koordinatane.

```sh
python -m katalog.download "$W/kopi" --index "$W/arkiv/stolar-archives.json" --from-dir "$W/arkiv"
python -m katalog.publish "$W/kopi"
```

`FIELDS.md` blir laga frå det same skjemaet og dei same postane som tabellane. For kvart felt viser fila kor mange postar som har ein verdi. I tabellane over felt inne i lister tel vi kvar listeoppføring. Difor kan det vere fleire namn eller foto enn stolar.

Når nettdataa er på plass i `STOLAR/v2`, kan du lage ei oppdatert framside med `python -m katalog.frontpage > "$W/README.md"`. Kontroller lenkjene til utgåva og flytt fila til prosjektrota. Legg berre til `--hub` ved pakking dersom datasettet faktisk ligg ute på Hugging Face.

## Test koden

```sh
python -m unittest discover -s tests
python -m unittest discover -s STOLAR -p 'test_*.py'
node tests/catalogue.test.cjs
```

Når du endrar visaren i [viewer-3d.js](viewer-3d.js), køyr `npm run viewer --prefix katalog` og kontroller filene i `nett`. Nettlesartesten i [tests/browser_catalogue.py](../tests/browser_catalogue.py) brukar Chromium og Playwright. Sjå `--help` for val av rotmappe og lokal utgåve.

Køyr `python -m tests.browser_portable "$W/arkiv/stolar.html" --web "$W/nettdata"` for å kontrollere den vesle utgåva i Chromium med nettverket simulert. Testen avviser eksterne førespurnader og leverer GLB-filer frå den lokale kopien når du vel «Hent 3D».
