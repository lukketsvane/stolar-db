# Kjeldene til STOLAR 2.3.0

[Register og 3D-modellar](../../../STOLAR/hub/) · [Bygg og kontroll](../../hub/) · [Vilkår](../../../STOLAR/hub/TERMS.md)

Kvar linje i `*.jsonl.gz` er eit JSON-objekt. Dei tolv museumsfilene gjev **2 383 nye katalogpostar**. Vi har henta ut korte katalogopplysningar frå opne metadata. Vi har halde foto, biletadresser, biografiar og lengre omtalar utanfor desse filene. Den opphavlege [kjeldefila](../observations.jsonl.gz) er uendra.

| Fil | Postar | Kva vi kontrollerte |
|---|---:|---|
| [joconde](joconde.jsonl.gz) | 481 | [Ministère de la Culture, Joconde](https://www.data.gouv.fr/datasets/collections-des-musees-de-france-base-joconde), 23. desember 2026. Vi sjekka 30 franske museum mot dei offentlege POP-postane. Alle tre måla må ha namn og eining. [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). |
| [moma](moma.jsonl.gz) | 350 | [The Museum of Modern Art, New York](https://github.com/MuseumofModernArt/collection/tree/6aa8da0a95e87ca67ed248577bf102a5c33afb40) · [DOI](https://doi.org/10.5281/zenodo.25529495). Kopling til personregisteret med `ConstituentID` og kontroll av tre namngjevne mål mot tommar og centimeter. For fire stolar med fleire stillingar bruker vi den opne eller oppreiste stillinga. 59 postar har eiga setehøgd. For `MOMA-1981` gjev både tommemålet og centimeterverdien 96,2 cm etter avrunding. |
| [met](met.jsonl.gz) | 317 | [The Metropolitan Museum of Art](https://github.com/metmuseum/openaccess/tree/45c700be6bf38a0af7974a5edf14e86bb0df6480). CSV og museums-API må stemme overeins. Eitt sett med namngjevne `Overall`-mål må stemme med biletteksten. 12 postar har eiga setehøgd. `MET-484197` har eit namngjeve høgdemål i API-et som stadfestar 36,8 cm for `Other (seat)`. |
| [chicago](chicago.jsonl.gz) | 284 | [Art Institute of Chicago](https://github.com/art-institute-of-chicago/api-data), 27. desember 2026. Berre utvalde CC0-felt. Objekt og opphavspersonar kjem frå same uttrekk. Vi tok vare på uvisse i tilskrivinga og utelét `description`. To postar fanst frå før. |
| [smithsonian](smithsonian.jsonl.gz) | 216 | [Smithsonian Open Access](https://registry.opendata.aws/smithsonian-open-access/), 21. desember 2026. 186 frå National Museum of American History og 30 frå National Museum of African American History and Culture. Vi valde heilskapsmål og skilde opne stolar frå samanslåtte. |
| [finna](finna.jsonl.gz) | 199 | [Finna.fi](https://www.kiwi.fi/spaces/Finna/pages/53839699/Finna+API+Terms+of+Use) og institusjonane i `institution`. Vi sjekka både dei indekserte opplysningane og LIDO-posten. For inventarnummer `tk_45814` heldt vi på `FI-werstas.we-1546063` med utfyllande opplysningar. `FI-werstas.we-1469986` ville ha talt same nummer to gonger. |
| [minneapolis](minneapolis.jsonl.gz) | 172 | [Minneapolis Institute of Art](https://github.com/artsmia/collection/tree/790eb625934680f2eeccb262391618d2ca948486). Vi samla kopiar etter museums-ID og kravde samsvar med museet for inventarnummer, tittel, opphav, datering, materiale og mål. 161 har begge måleiningane. 11 har tre uttrykkelege aksemerke i tommar. |
| [cooper](cooper.jsonl.gz) | 134 | [Cooper Hewitt, Smithsonian Design Museum](https://github.com/cooperhewitt/collection/tree/4272b8fa73697845507ff40cafeb19310218c896), 13. november 2015. `record_url` er den arkiverte JSON-posten. `museum_url` bruker TMS-nummeret til museet. Nyare opplysningar kan avvike. |
| [swedish](swedish.jsonl.gz) | 124 | [Statens historiska museer](https://samlingar.shm.se/), 28. desember 2026. Vi samanlikna dei svenske katalogpostane med [den eldre LSH-katalogen](https://github.com/lshSWE/collection/tree/94dda6b3977ac740c7b46ddf90d7140daa06c84a). Metadata er CC0. |
| [mplus](mplus.jsonl.gz) | 59 | [M+, Hongkong](https://github.com/mplusmuseum/collection-data/tree/e6c7792335589b5507c3dee202a65a8348b6f8c0). Vi jamførte CSV, JSON og objektsida, med mål, namn, roller og engelske og kinesiske titlar der begge finst. 86 krediteringar viser til 54 ulike opphavspersonar eller verksemder. |
| [cleveland](cleveland.jsonl.gz) | 24 | [Cleveland Museum of Art](https://github.com/ClevelandMuseumArt/openaccess/tree/b71b24926e00e43beaca17744fe430a7b7897237). Vi samanlikna API og kataloguttrekk, også roller og person-ID-ar. Namngjevne mål i meter og tommar må stemme med begge einingane i målteksten. |
| [science](science.jsonl.gz) | 23 | [Science Museum Group](https://coimages.sciencemuseumgroup.org.uk/datasets/index.html), 9. april 2025. Høgd, breidd og djupn i millimeter stemmer med dei offentlege sidene og brøkane i tommar. © The Board of Trustees of the Science Museum, [museumssamlinga](https://collection.sciencemuseumgroup.org.uk). |

[joconde-selection.json](joconde-selection.json) knyter kvar fransk referanse til rett museum og inventarnummer. Vi sjekka at hovudnummeret berre finst éin gong i det aktuelle museet i heile uttrekket. To postar med same nummer, fire med motstridande årstal for opphavspersonen og seks låge krakkar med uviss bruk er haldne utanfor. Vi har skilt mellom `l.` for breidd og `L.` for lengd. For materiale har vi retta mellomrom og fjerna éi direkte gjentaking av `laine`. Eit namngjeve kvart hundreår får 25 år som grenser. Eit halvt hundreår får 50.

[mplus-links.json](mplus-links.json) inneheld kontrollerte objektlenkjer frå M+. [science-selection.json](science-selection.json) tek vare på museums-ID, inventarnummer, gjenstandsnamn og engelsk type for dei britiske postane. Vi utelét mellom anna skinnefeste, delmål og `co8356520`, der to målfelt i same arkiv har ulike tal. Vi sjekka alle 424 565 postane for gjentekne inventarnummer. `printed_cm` for SMG er millimetermålet delt på ti.

[finna-selection.jsonl.gz](finna-selection.jsonl.gz) inneheld inventarnummer og dei materialorda som trong manuell kontroll. [smithsonian-files.jsonl.gz](smithsonian-files.jsonl.gz) inneheld linjetal og SHA-256 for kvar av 512 delar. Kontrollsummane gjeld ukomprimert innhald. Den lokale kopien kan vere pakka med gzip.

## Svenske katalogpostar i 2.3.0

[Kontrolltabellen](swedish-review.csv) viser alle dei 242 kandidatane med institusjon, inventarnummer, eldre ID, direkte lenkje, oppgjeven mengd og grunnen til at vi tok med eller utelét posten. Av dei 124 postane vi tok med, kjem 119 frå Skoklosters slott og fem frå Hallwylska museet. Desse postane har katalogdata utan foto og 3D-modellar.

Vi las 646 postar i [Sittmöbler](https://samlingar.shm.se/download/csv?type=object&category=Sittm%C3%B6bler) og 33 i [Fåtöljer](https://samlingar.shm.se/download/csv?type=object&category=F%C3%A5t%C3%B6ljer). Vi valde stol- og krakktypar med materiale og eigne felt for `Höjd`, `Bredd` og `Djup`. Vi kopla kvar akse til talet og eininga i eksporten. Vi kontrollerte desse opplysningane mot museumssida og `ObjMass` i den eldre katalogen. Rekkefølgja på måla varierer. `VI:K.III:B.a.01._HWY` har djupn 57 cm, breidd 63,5 cm og høgd 140 cm.

* Vi utelét 101 grupper som manglar mål for ein einskild stol, tolv postar utan datering og to der årstala har endra seg mellom kjeldene.
* `11760_SKO` har inga talfesta breidd. `1389_SKO` har ti stolar i tittelen og éin i mengdefeltet. Høgda på 215 cm i `10335_SKO` er over grensa på 210 cm. Desse tre er òg utelatne.
* For Skokloster krev vi at begge kjeldene oppgir éin gjenstand. Hallwyl har ikkje mengdetal for dei fem postane. Kvar av dei har ein tittel i eintal, eit eige inventarnummer og eigne mål. Vi fyller ikkje inn eit mengdetal.
* Vi tek vare på dateringsteksten og dei talfesta grensene som kjeldene har felles. `1650 cirka` har inga øvre grense i LSH. Vi tek vare på svenske materialord og rolla `Tillverkare` med lenkje til namneposten.

For å gjenta kontrollen legg du dei to CSV-filene som `Sittmöbler.csv` og `Fåtöljer.csv` i `$E/lsh`, saman med [LSH-arkivet](https://codeload.github.com/lshSWE/collection/tar.gz/94dda6b3977ac740c7b46ddf90d7140daa06c84a) som `source.tar.gz`. `$E/lsh/live` inneheld offentlege museumssider som `<UUID>.html`. Bruk gjeldande sider ved å utelate `--cached`. Dersom museet har endra ein post, skal han kontrollerast på nytt.

## Kva har endra seg sidan 2.0.0?

* **4 239** av 4 241 opphavlege postar har framleis same modell og førehandsvising. Vi utelét `FI-vantaa.esine-979-1` og `FI-vantaa.esine-979-2`. Kjelda måler ryggen og setet. Å bruke desse måla for heile stolen ville ha gjeve feil målestokk.
* **Fire** Vantaa-postar, `FI-vantaa.esine-705-49` til `FI-vantaa.esine-705-52`, har fått dokumentert setehøgd. Måla kjem frå den finske målteksten. [V&A W.115-1937](https://api.vam.ac.uk/v2/museumobject/O133263) har òg ei uttrykkeleg setehøgd på 45 cm i `dimensionsNote`.
* **548** postar kjem frå kjelderegisteret til 2.0.0. Ein ubrukeleg modell eller eit ufullstendig bilete utelukkar ikkje i seg sjølv katalogopplysningane. Vi krev framleis mål for heile møbelet, materiale, datering og eintydig identitet. Eit par i denne gruppa må ha tre kontrollerte mål merkte `each`. [Utvalsreglane](../../hub/catalogue.py) viser kva som fall utanfor.
* **Tolv** av dei 548 har fått ein ny 3D-modell. [reconstructions.jsonl.gz](reconstructions.jsonl.gz) inneheld kjeldeval, biletkontrollsum, terskel, grunngjeving, eventuelle rettingar, fargegrunnlag og modellkontroll. `position=0` viser til hovudfotoet. Høgare tal viser til [alternative foto](../README.md#fleire-foto-av-ein-gjenstand) frå og med 1. Sjå [framgangsmåten](../../hub/README.md).

Tre finske postar har fått modell sidan 2.1.0. Det er to ulike eksemplar med inventarnummer `H99050:106` og `H99050:107` og ein armstol med kryssande bein, `TKM12309`. Bileta er krediterte i modelltabellen. Setehøgda på 44 cm og heile den finske målteksten er førte vidare for begge eksemplara.

## Tolking av mål

`title_scope` byggjer på ordlyden i tittelen. `measurement_scope` byggjer på merkinga av måla. I `MET-192384` og `MET-200544` bruker vi framleis måla for det første nummeret i teksten. Kvar av dei andre stolane har eigne mål i `measurement_text`. I `MIA-3347` er det første målet for sjølve setedelen 4,1 cm. Det er eit delmål og kan ikkje seie kor høgt setet er over golvet.

Vi samanliknar trykte tal i tommar med centimeter når einingane kan lesast saman. 18 mål på 13 postar treng særskild merksemd. Den namngjevne samla djupna til [MET-1732](https://www.metmuseum.org/art/collection/search/1732) er 36,2 cm. Målteksten seier 40 cm. Begge tala er søkbare i `axis_checks`. For [MET-822455](https://www.metmuseum.org/art/collection/search/822455) kjem breidda før høgda i teksten. Vi bruker dei namngjevne aksane frå museet. Tomme felt er ukjende storleikar.

## Kontroller uttrekka

Byggjekoden ligg i [katalog/hub](../../hub/). `REVISION` og SHA-256 i kvar importør viser til den kontrollerte utgåva. Skripta les arkiva utan å pakke ut innhaldet i arbeidsmappa. Dei samanliknar mot ei eksisterande utfil og stoppar ved avvik. Gje ei ny utfil ved eit medvite kjeldeskifte.

Køyr frå prosjektrota med eigne lokale kopiar. `E` peikar til kjeldearkiva, og `H` til desse katalogfilene. For `met`, `minneapolis` og `cleveland` inneheld undermappene dei fullstendige API-svara som `<id>.json`. For `mplus`, `joconde` og `science` bruker vi `<id>.html` med høvesvis museums-ID, referanse og SMG-ID. Utelat `--cached` for å spørje musea på nytt. Nettsvar kan endre seg også når arkivet er identisk.

```sh
E=../sources
H=katalog/data/hub
python -m katalog.hub.swedish "$E/lsh" "$H/swedish.jsonl.gz" "$H/swedish-review.csv" --cached "$E/lsh/live"
python -m katalog.hub.joconde "$E/joconde/joconde.csv" "$H/joconde.jsonl.gz" --cached "$E/joconde/live"
python -m katalog.hub.mplus "$E/mplus/src.tar.gz" "$H/mplus.jsonl.gz" --cached "$E/mplus/live"
python -m katalog.hub.science "$E/science/smg_object_records_all_09_04_2025.json.zip" "$H/science.jsonl.gz" --cached "$E/science/live"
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

[Joconde-eksporten](https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/joconde.csv) kan bli oppdatert. Bruk ein kopi som svarar til kontrollsummen i [importøren](../../hub/joconde.py). For M+ bruker vi [det fastsette arkivet](https://codeload.github.com/mplusmuseum/collection-data/tar.gz/e6c7792335589b5507c3dee202a65a8348b6f8c0). For Science Museum Group bruker vi [objektarkivet frå april 2025](https://coimages.sciencemuseumgroup.org.uk/datasets/smg_object_records_all_09_04_2025.json.zip).
