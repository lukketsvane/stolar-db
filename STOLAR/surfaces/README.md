# Setehøgd i museumsdata og 3D-modellar

[Last ned måleverktøyet](https://raw.githubusercontent.com/lukketsvane/stolar-db/codex/expand-stolar/STOLAR/surfaces/stolar-surfaces.zip) og opne `stolar-surfaces.html` i ein ny nettlesar. Du kan sjå profil og høgdekart, lese av høgda i kvart punkt, undersøkje kjeldene og hente utvalet som CSV. Fila verkar utan nett. Vel NN eller EN for språk.

Denne samanlikninga gjeld dei 4 241 modellane i [STOLAR 2.0.0](../v2/). Kvar stol er skalert etter høgd, breidd og djupn frå katalogen. Setehøgda er eit eige mål frå museet. Vi samanliknar dette med medianen av dei øvste flatene i midten av modellen. Ein rygg, ei pute eller eit hol i setet kan påverke resultatet.

| Grunnlag | Merkte setehøgder | Målepar | Median av absolutt skilnad | Innanfor 5 cm |
|---|---:|---:|---:|---:|
| Utgåve 2.0.0 | 598 | 596 | 2,1 cm | 85,6 % |
| Etter kjeldekontroll | 604 | 600 | 2,1 cm | 85,7 % |

Vi fann seks ekstra setehøgder i måleteksten frå Vantaa. For to av stolane gjeld måla som vart nytta til skalering, berre delar av stolen. Vi viser måleteksten, men held desse to modellane utanfor den reviderte samanlikninga. Dei 600 målepara omfattar 443 grupper når ein tek omsyn til like fotografi og katalogsamband. Resultatet seier noko om dette utvalet. Ein kan ikkje overføre det til alle stolane eller fylle tomme museumsfelt med modellmål.

* [Protokollen](PROTOCOL.md) fastset målefelt og samanlikningar. [Resultat i JSON](summary.json) omfattar òg fordelinga på kjelder, stoltypar og metodar.
* [Alle målingane i CSV](surfaces.csv) og [Parquet](surfaces.parquet) har éi rad per objekt. `difference_cm` er modell minus museum. Felta med `reviewed_` gjeld kjeldekontrollen. `review_flags` viser kva som er verdt å sjå nærare på.
* [Delmål i CSV](part-measurements.csv) gir 1 498 mål frå 751 gjenstandar. Bruk `id` til å kople kvar rad til katalogen. Hald setehøgd, høgd på sarg og andre målepunkt frå kvarandre.
* [Tre modellar frå Cleveland](cleveland/) gir eit eige samanlikningsgrunnlag med 3D-data frå museet.

## Bygg lokalt

Følg [byggjerettleiinga](../../katalog/) for Python, Node og biblioteket for rasterisering. Køyr frå rota av prosjektet med `W` som arbeidsmappe utanfor kjeldekoden.

```sh
python -m katalog.download "$W/v2" --index STOLAR/v2/stolar-archives.json
c++ -std=c++17 -O3 -fPIC -shared katalog/raster.cpp -o "$W/raster.so"
python -m katalog.surfaces "$W/v2" "$W/maal" --raster "$W/raster.so"
python -m katalog.surface_viewer "$W/v2" "$W/maal" "$W/stolar-surfaces.html"
```

I `stolar-surfaces.sqlite` ligg dei opphavlege tabellane saman med `model_surfaces`, `part_measurements` og visinga `seat_comparison`. Høgdekartet har 96 × 96 punkt i radrekkjefølgje. Pakk ut med gzip og les som little-endian heiltal utan forteikn på 16 bit. Verdiane er millimeter over golvet, med 65 535 for punkt utan treff.

Sjå [vilkår og kreditering](../v2/TERMS.md). Modellane er rekonstruerte. Bruk dei til samanlikning, aldri som arbeidsteikningar.
