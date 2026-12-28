# Kjeldene til STOLAR 2.1.0

[Register og 3D-modellar](../../../STOLAR/hub/) · [Bygg og kontroll](../../hub/) · [Vilkår](../../../STOLAR/hub/TERMS.md)

Kvar linje i `*.jsonl.gz` er eit JSON-objekt. Dei åtte museumsfilene gjev **1 696 nye katalogpostar**. Vi har henta ut korte katalogopplysningar frå opne metadata. Vi har halde foto, biletadresser, biografiar og lengre omtalar utanfor desse filene. Den opphavlege [kjeldefila](../observations.jsonl.gz) er uendra.

| Fil | Postar | Kva vi kontrollerte |
|---|---:|---|
| [moma](moma.jsonl.gz) | 350 | [The Museum of Modern Art, New York](https://github.com/MuseumofModernArt/collection/tree/6aa8da0a95e87ca67ed248577bf102a5c33afb40) · [DOI](https://doi.org/10.5281/zenodo.25529495). Kopling til personregisteret med `ConstituentID` og kontroll av tre namngjevne mål mot tommar og centimeter. For fire stolar med fleire stillingar bruker vi den opne eller oppreiste stillinga. 58 postar har eiga setehøgd. |
| [met](met.jsonl.gz) | 317 | [The Metropolitan Museum of Art](https://github.com/metmuseum/openaccess/tree/45c700be6bf38a0af7974a5edf14e86bb0df6480). CSV og museums-API må stemme overeins. Eitt sett med namngjevne `Overall`-mål må stemme med biletteksten. Berre den uttrykkelege merkelappen `Seat H.` kan gje setehøgd her. |
| [chicago](chicago.jsonl.gz) | 284 | [Art Institute of Chicago](https://github.com/art-institute-of-chicago/api-data), 27. desember 2026. Berre utvalde CC0-felt. Objekt og opphavspersonar kjem frå same uttrekk. Vi tok vare på uvisse i tilskrivinga og utelét `description`. To postar fanst frå før. |
| [smithsonian](smithsonian.jsonl.gz) | 216 | [Smithsonian Open Access](https://registry.opendata.aws/smithsonian-open-access/), 21. desember 2026. 186 frå National Museum of American History og 30 frå National Museum of African American History and Culture. Vi valde heilskapsmål og skilde opne stolar frå samanslåtte. |
| [finna](finna.jsonl.gz) | 199 | [Finna.fi](https://www.kiwi.fi/spaces/Finna/pages/53839699/Finna+API+Terms+of+Use) og institusjonane i `institution`. Vi sjekka både dei indekserte opplysningane og LIDO-posten. For inventarnummer `tk_45814` heldt vi på `FI-werstas.we-1546063` med utfyllande opplysningar. `FI-werstas.we-1469986` ville ha talt same nummer to gonger. |
| [minneapolis](minneapolis.jsonl.gz) | 172 | [Minneapolis Institute of Art](https://github.com/artsmia/collection/tree/790eb625934680f2eeccb262391618d2ca948486). Vi samla kopiar etter museums-ID og kravde samsvar med museet for inventarnummer, tittel, opphav, datering, materiale og mål. 161 har begge måleiningane. 11 har tre uttrykkelege aksemerke i tommar. |
| [cooper](cooper.jsonl.gz) | 134 | [Cooper Hewitt, Smithsonian Design Museum](https://github.com/cooperhewitt/collection/tree/4272b8fa73697845507ff40cafeb19310218c896), 13. november 2015. `record_url` er den arkiverte JSON-posten. `museum_url` bruker TMS-nummeret til museet. Nyare opplysningar kan avvike. |
| [cleveland](cleveland.jsonl.gz) | 24 | [Cleveland Museum of Art](https://github.com/ClevelandMuseumArt/openaccess/tree/b71b24926e00e43beaca17744fe430a7b7897237). Vi samanlikna API og kataloguttrekk, også roller og person-ID-ar. Namngjevne mål i meter og tommar må stemme med begge einingane i målteksten. |

[finna-selection.jsonl.gz](finna-selection.jsonl.gz) inneheld inventarnummer og dei materialorda som trong manuell kontroll. [smithsonian-files.jsonl.gz](smithsonian-files.jsonl.gz) inneheld linjetal og SHA-256 for kvar av 512 delar. Kontrollsummane gjeld ukomprimert innhald. Den lokale kopien kan vere pakka med gzip.

## Kva har endra seg sidan 2.0.0?

* **4 239** av 4 241 opphavlege postar har framleis same modell og førehandsvising. Vi utelét `FI-vantaa.esine-979-1` og `FI-vantaa.esine-979-2`. Kjelda måler ryggen og setet. Å bruke desse måla for heile stolen ville ha gjeve feil målestokk.
* **Fire** Vantaa-postar, `FI-vantaa.esine-705-49` til `FI-vantaa.esine-705-52`, har fått dokumentert setehøgd. Måla kjem frå den finske målteksten. [V&A W.115-1937](https://api.vam.ac.uk/v2/museumobject/O133263) har òg ei uttrykkeleg setehøgd på 45 cm i `dimensionsNote`.
* **548** postar kjem frå kjelderegisteret til 2.0.0. Ein ubrukeleg modell eller eit ufullstendig bilete utelukkar ikkje i seg sjølv katalogopplysningane. Vi krev framleis mål for heile møbelet, materiale, datering og eintydig identitet. Eit par i denne gruppa må ha tre kontrollerte mål merkte `each`. [Utvalsreglane](../../hub/catalogue.py) viser kva som fall utanfor.
* **Ni** av dei 548 har fått ein ny 3D-modell. [reconstructions.jsonl.gz](reconstructions.jsonl.gz) inneheld kjeldeval, biletkontrollsum, terskel, grunngjeving, eventuelle rettingar, fargegrunnlag og modellkontroll. `position=0` viser til hovudfotoet. Høgare tal viser til [alternative foto](../README.md#fleire-foto-av-ein-gjenstand) frå og med 1. Sjå [framgangsmåten](../../hub/README.md).

## Tolking av mål

`title_scope` byggjer på ordlyden i tittelen. `measurement_scope` byggjer på merkinga av måla. I `MET-192384` og `MET-200544` bruker vi framleis måla for det første nummeret i teksten. Kvar av dei andre stolane har eigne mål i `measurement_text`. I `MIA-3347` er det første målet for sjølve setedelen 4,1 cm. Det er eit delmål og kan ikkje seie kor høgt setet er over golvet.

Vi samanliknar trykte tal i tommar med centimeter når einingane kan lesast saman. 18 mål på 13 postar treng særskild merksemd. Den namngjevne samla djupna til [MET-1732](https://www.metmuseum.org/art/collection/search/1732) er 36,2 cm. Målteksten seier 40 cm. Begge tala er søkbare i `axis_checks`. For [MET-822455](https://www.metmuseum.org/art/collection/search/822455) kjem breidda før høgda i teksten. Vi bruker dei namngjevne aksane frå museet. Tomme felt er ukjende storleikar.

## Kontroller uttrekka

Byggjekoden ligg i [katalog/hub](../../hub/). `REVISION` og SHA-256 i kvar importør viser til den kontrollerte utgåva. Skripta les arkiva utan å pakke ut innhaldet i arbeidsmappa. Dei samanliknar mot ei eksisterande utfil og stoppar ved avvik. Gje ei ny utfil ved eit medvite kjeldeskifte.

Køyr frå prosjektrota med eigne lokale kopiar. `E` peikar til kjeldearkiva, og `H` til desse katalogfilene. For `met`, `minneapolis` og `cleveland` inneheld undermappene dei fullstendige API-svara som `<id>.json`. Utelat `--cached` for å spørje musea på nytt. Nettsvar kan endre seg også når arkivet er identisk.

```sh
E=../sources
H=katalog/data/hub
python -m katalog.hub.moma "$E/moma/Artworks.json" "$E/moma/Artists.json" "$H/moma.jsonl.gz"
python -m katalog.hub.met "$E/met/MetObjects.csv" "$H/met.jsonl.gz" --cached "$E/met/objects"
python -m katalog.hub.aic "$E/chicago/artic-api-data.tar.bz2" "$H/chicago.jsonl.gz"
python -m katalog.hub.smithsonian "$E/si" "$H/smithsonian.jsonl.gz"
python -m katalog.hub.finna "$H/finna.jsonl.gz" --cached "$E"/finna/*.json
python -m katalog.hub.minneapolis "$E/mia/src.tar.gz" "$H/minneapolis.jsonl.gz" --cached "$E/mia/live"
python -m katalog.hub.cooper "$E/cooper/source.tar.gz" "$H/cooper.jsonl.gz"
python -m katalog.hub.cleveland "$E/cma/data.json" "$H/cleveland.jsonl.gz" --cached "$E/cma/live"
```

Hent Git LFS-filene sjølve for MoMA, Cleveland og The Met. Ein LFS-peikar inneheld berre filstorleik og kontrollsum. For Smithsonian ligg `nmah/00.txt` gjennom `nmah/ff.txt` og tilsvarande for `nmaahc` under `$E/si`. Dei kan hentast frå [den opne lagringstenesta](https://smithsonian-open-access.s3.amazonaws.com/metadata/edan/nmah/00.txt). Kontrollsummane avgjer om filene høyrer til denne utgåva.
