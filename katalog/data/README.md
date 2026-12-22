# Kjelder for stolregisteret

Her ligg kompakte kjeldeutdrag for kontroll av STOLAR. Utdraga er ikkje ei eiga utgåve av katalogen. Ein post blir berre med i den publiserte utgåva når både metadata og 3D-modellen er kontrollerte.

## Historisk kryssjekk av The Met

[met-history.jsonl](met-history.jsonl) inneheld 949 postar med opplysningar frå The Metropolitan Museum of Art. Vi har samanstilt to eldre uttrekk av opne museumsdata.

* [Tabell frå 2. mars 2021](https://github.com/rjkassing/Project-3-Group-2/blob/1980434936f90bd340e2171d4899b59466f8026b/Resources/MetObjectsCleaned.csv) med medium, opphav, roller og mål. Vi har brukt eit utval av radene som omtalar stolar og krakkar med tre oppgjevne mål i centimeter.
* [API-uttrekk frå 23. juni 2022](https://github.com/automateyournetwork/GET_the_MET/tree/e66768c8e8295e3a99cc9bfe0387978b6af110f6/MindMaps) med datering, originalt inventarnummer og lenkjer til bilete som museet merkte som offentleg eigedom. Feltet `snapshot_path` er stien i dette uttrekket.

Vi samanlikna objekt-ID, tittel, avdeling, ervervingsår og inventarnummer. I 19 tilfelle hadde tabellen mista nullar i starten eller slutten av inventarnummeret. Vi tok vare på teksten frå API-et etter å ha kontrollert måla. Fire kandidatar utan sikker kopling er utelatne. Gamle årstal og mål kan avvike frå seinare katalogisering. Oppdaterte museumsdata har prioritet i hovudkatalogen.

Kvar rad peikar til museumsobjektet. Verdiar med loddrett strek kjem frå felt med fleire verdiar i kjelda. `maker` kan innehalde fleire namn og roller. `api_record_date` er datoen då museet sist oppdaterte den gamle posten. Han seier ikkje når stolen vart laga.

Dette er faktadata frå [The Met Open Access](https://github.com/metmuseum/openaccess), publiserte under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Utdraget inneheld ingen biletfiler. Vilkåra for eit bilete må sjekkast på objektsida før bruk.
