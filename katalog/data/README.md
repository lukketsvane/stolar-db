# Kjelder for stolregisteret

Her ligg kompakte kjeldeutdrag for kontroll av STOLAR. Utdraga er ikkje ei eiga utgåve av katalogen. Ein post blir berre med i den publiserte utgåva når både metadata og 3D-modellen er kontrollerte.

Ved nokre få rekonstruksjonar fangar modellen opp fleire spiler når vi spegelvender fotoet. Feltet `mirror` i `foreground_review.json` styrer dette. Etter skalering og reparasjon spegelvender vi modellen tilbake. Koordinatane i `geometry_review.json` gjeld før dette siste steget. `frame_repairs` i den ferdige katalogen viser plasseringa i den publiserte GLB-fila.

## Art Institute of Chicago

[chicago.json](chicago.json) inneheld eit utval av fakta frå [det opne arkivet](https://api.artic.edu/docs/) og kjeldeopplysningar for to foto frå Wikimedia Commons. SHA-256 for `artic-api-data.tar.bz2` var `c876ff3284fe8921740f54744a4643a0c4425d3402e276b03928090c84d949e9`. Vi kontrollerte namna, typane og dei 22 lokale kodane i `category-terms`. Utdraget utelèt feltet `description` som har eigne vilkår. Vi skil mellom kulturen «Swahili» og ein namngjeven kunstnar. Åra 1958 og 2004 kjem frå dei to overdragingane til museet i `provenance_text`.

Fotoa har både inventarnummer og lenkje til rett museumspost. Sjå dei kontrollerte filsidene for [Sailko sitt foto av sidestolen](https://commons.wikimedia.org/wiki/Special:PermanentLink/1293855984) og [museumsfotoet av Kiti Cha Enzi](https://commons.wikimedia.org/wiki/Special:PermanentLink/1197678847). Kvar post har eiga kreditering, lisens og sjekksum for JPEG-fila i 960 pikslars breidd. Sjå [vilkåra](../TERMS.md) for gjenbruk.

Vi kontrollerte rekkjefølgja på måla mot `dimensions_detail`. Der står berre heile centimeter. Modellane følgjer desimaltala i `dimensions`. For sidestolen står det både 49 cm og 19 5/8 tommar i djupna. Vi tek vare på begge verdiane og merkar avviket med `unit_conflict`.

## Wien Museum

Koden `WM` viser til [Wien Museum](https://sammlung.wienmuseum.at/en/). Vi las dei engelske objektsidene og tok vare på dei tyske titlane og måleorda. Utvalet omfattar enkeltstolar med eigen post og eige inventarnummer. To postar har «sitting room suite» som samlingskategori og «Sessel» som tittel. Måla og fotoa gjeld éin stol i kvart tilfelle.

* Årstala i søkjefelta er inklusive. Når museet skriv «after 1875», er 1876 det første moglege året. Vi tek vare på ordlyden og lèt sluttåret stå ope.
* `wien.py` krev anten «Höhe×Breite×Tiefe» eller eit eige namn på kvar akse. «Sitzhöhe» er setehøgd. Vi utelèt umerkte talrekkjer og mål for fleire stillingar.
* Eit år etter «after» gjev berre ei nedre grense. «around» står att i `dating` og blir merkt som omtrentleg datering. «presumably» følgjer namnet i `makers.qualifier`.
* Tidlegare eigarar står i `associated_entities`. Til dømes knyter museet Egon Schiele til fire armstolar som tidlegare eigar. Eit namn utan ei presis rolle står med feltnamnet «Artists/Producer».
* Fotografen og [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) kjem frå biletteksten til kvart foto. Objekt-ID-en i fotolenkja må stemme med nettsida. Vi lagar ein JPEG-kopi av WebP-fila til modellbygginga. Ved behov held vi fargekortet utanfor utsnittet av stolen med ei maske i `foreground_review.json`.

## Museums Victoria

Koden `MV` viser til [Museums Victoria](https://collections.museumsvictoria.com.au/developers). Både objektposten og kvart foto i dette utvalet har lisensen [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `victoria.py` kontrollerer registreringsnummer, biletnummer, fotograf og rettar kvar for seg. Opphavspersonane står slik museet skriv dei i objektposten. Fotokrediteringa beheld skrivemåten frå biletposten, også når namna er stava ulikt.

For HT 15584 og SH 931249 svarar «Length» til djupna. Vi held på ordlyden og merker tolkinga i `measurement_source`. For HT 11964 oppgir museet «Depth». Året 1973 for Tessa T4 er designåret. Vi held det skilt frå produksjonsår. Den samanleggbare fluktstolen HT 21057 har same oppgitte lengd i begge stillingane og er utelaten.

Den same JPEG-fila kan få ulik koding ved ei ny nedlasting. [Fotokreditering og dei tre kjeldefilene](museums-victoria/) gjer det mogleg å kontrollere sjekksummane og byggje modellane frå nøyaktig dei same filene.

## Walters Art Museum

Vi brukar den [faste utgåva av dei opne tabellane](https://github.com/WaltersArtMuseum/api-thewalters-org/tree/90459e68ea079ec6e95d0bbf120475ee55151eeb) frå Baltimore. Museet gjev ut både foto og data under [CC0](https://api.thewalters.org/). Kvar rad viser til objektet gjennom den permanente lenkja i `ResourceURL`.

* `art.csv` gjev oss inventarnummer, tittel, datering, mål, materiale, stil og kreditering. Høgd, breidd og djupn i centimeter må stemme med dei tre måla i tommar.
* `media.csv` må ha same objekt-ID og inventarnummer, og filnamna må vere dei som står i kunstverkposten. Vi valde eit foto på skrå for stolen 65.13, der vi kan sjå både fronten og sida. Detaljfotoa har eigne kontrollsummar.
* `collections.csv` gjev namna på samlingane. For desse tre stolane viser `creators.csv` til kulturar, så vi tek vare på ordlyden i `attribution` og lèt lista over namngjevne skaparar stå tom.

Nett-tenesta kan komprimere det same fotoet ulikt ved neste nedlasting. I [walters/](walters/) ligg dei tre originale JPEG-filene som vart brukte til rekonstruksjonane. `katalog.fetch` sjekkar dei mot `image_sha256` før kopiering. Museet, krediteringa, lenkja til originalen og CC0-vilkåra står på kvar post. Desse kjeldefilene følgjer berre med koden.

## Slik les du filene

| Fil | Innhald |
|---|---|
| `observations.jsonl.gz` | Éi kjeldeobservasjon per linje, før normalisering og utval. Tek med kandidatar som seinare vart utelatne. |
| `nm_history.jsonl.gz` | Historiske opplysningar frå Nasjonalmuseet med inventarnummer, datering, materiale og mål. |
| `nm_dimensions.jsonl.gz` | Einskildmål frå museumssidene og katalogen frå 2020, med opphavleg nemning og måleining. |
| `originals.jsonl.gz` | Filstorleik, SHA-256 og permanent lenkje til den historiske modellen i Git LFS. |
| `maker_profiles.jsonl.gz` | Identifikatorar, namn, namneformer og kjeldelenkjer for personar og verksemder som musea har knytt til gjenstandane. |
| `mark_evidence.jsonl.gz` | Korte merkeopplysningar og tidlegare nummer, med inventarnummer, post-ID, kjeldefelt og plass i kjelda. |
| `seating_groups.json` | Par, sett og møblement der vi har kontrollert titlar, inventarnummer og foto frå same museum. |
| `maker_matches.json` | Kontrollerte koplingar mellom samlingar. Kvar kreditering har ei liste over gjenstandane ho gjeld. |
| `finna_materials.json` | Kontrollerte materialuttrykk frå Finna med inventarnummer, kjelde-ID og namnet på LIDO-feltet. |
| `kanto.json` | Utvalde autoritetspostar frå Nasjonalbiblioteket i Finland og dei einskilde krediteringane vi har kontrollert mot dei. |
| `photos.jsonl.gz` | SHA-256, biletstorleik og biletfingeravtrykk for kandidatane. Filene inneheld ingen museumsfoto. |
| `photo_palettes.jsonl.gz` | Fargeprøver, tal på biletpunkt og kontrollsummar for foto, innstillingar og maske. |
| `palette_review.json` | Kontrollerte utsnitt av eldre foto der fleire møblar står saman. |
| `other_images.jsonl.gz` | Fleire museumsfoto med lenkje, kreditering, rettar, biletstorleik og kontrollsummar for kvart foto. |
| `feature_evidence.jsonl.gz` | Korte uttrykk frå museumsskildringane med post-ID, inventarnummer og kjeldefelt. Sjå ordlista for form og konstruksjon nedanfor. |
| `photo_pairs.jsonl.gz` | Par av foto som liknar kvarandre. Vi brukar lista til å velje ut motiv for nærare samanlikning. |
| `source_review.json` | Grunnar til å utelate utvalde kandidatar, til dømes fleire møblar i same bilete. I tillegg kjem dei maskinelle krava til mål, datering, materiale og kjelde. |
| `image_review.json` | Inventarnummer med same fotografi, òg når utsnitt, storleik eller lysstyrke varierer. Berre den første godkjende modellen i kvar gruppe blir med. |
| `foreground_review.json` | Kontrollerte justeringar av bakgrunnsfjerninga før rekonstruksjon. `include` og `exclude` er polygon i pikselkoordinatane til det kontrollerte kjeldefotoet. `fill` er relative punkt inne i lukka felt, til dømes eit lyst ryggtrekk. `panel` tek vare på flater som fall ut av maska. `shadow` fjernar skugge på golvet mellom beina. `silhouette` avgrensar maska til omrisset av stolen når til dømes tekst på veggen har kome med. For desse tre kontrollerer vi òg biletmåla og det nøyaktige talet på pikslar i området. |
| `reconstruction_review.json` | Godkjende nye rekonstruksjonar når den første modellen var skadd eller ufullstendig. Her står grunngjeving, terskelverdi og SHA-256 for både fotografiet og råmodellen. |
| `rotations.json` | Første dreiing i grader rundt x-, y- og z-aksen for høgt fotograferte stolar. Deretter brukar vi kontaktpunkta på stolbeina til å finne golvplanet. Grunnen står i `geometry_review.json`. |
| `geometry_review.json` | Endringar i orientering, detaljnivå og utval av delar. `feet_mm` inneheld grensehøgda for tilpassinga og avstanden frå kvart bein til golvet før endringa. Rekkefølgja er `−X −Z`, `−X +Z`, `+X −Z`, `+X +Z` i den ferdige modellen. Kvar endring har ei grunngjeving. |
| `component_review.json` | Merknader om skilde delar som vi har samanlikna med museumsfotoet. Kontrollsummen bind kvar vurdering til éi utgåve av modellen. |
| `model_review.json` | Objekt vi held utanfor etter visuell kontroll av form, mål og samsvar med kjelda. |

Køyr `python -m katalog.inputs arbeidsmappe` frå rota av prosjektet for å lese kjeldene utan nett. Programmet skriv kandidatane til `working.jsonl` og grunnane til å utelate andre postar til `current_exclusions.json`. I `model_inputs.jsonl` har vi òg teke ut modellar som ikkje kom gjennom den visuelle kontrollen. Køyr `python -m katalog.photo_audit arbeidsmappe --restore` for å kontrollere og hente fram biletsamanlikninga. Den endelege kontrollen av bilete og modellar skjer i `katalog.selection`.

## Merke og innskrifter

I `marks` ligg korte opplysningar om skrift, signaturar, stempel, etikettar og eldre inventarnummer. Nokre museum skriv av teksten, andre skildrar merket. Vi held museumsteksten, plasseringa og teknikken saman. Vi brukar aldri desse opplysningane til å setje namn på ein opphavsperson. Lik ordlyd kan gjelde heilt ulike gjenstandar.

| Samling | Kjelde | Kva tel `source_position` frå null? |
|---|---|---|
| V&A | `marksAndInscriptions` | Oppføring i lista. Vi les `content` med eventuelle korte tilleggsfelt frå same oppføring. |
| Finna | LIDO `inscriptionDescription` | Elementet `inscriptions` i kjelderekkjefølgja. Vi les mellom anna `merkintä`, `merkinnän sijainti` og `merkintätekniikka`. |
| Mobilier national | `legacy_inventory_number` | Linje i feltet, òg når ei tidlegare linje er tom. Nokre linjer inneheld fleire nummer. |
| Cleveland | `inscriptions.inscription` | Oppføring i lista til museet. |
| Cooper Hewitt | `notes.Inscribed` eller `notes.Markings` | Plass i heile notatlista, også når andre emne står først. |
| Minneapolis | `inscription`, `markings`, `signed` | Enkeltfelt med plass null. Ei kort overskrift som «Stamp» kan følgje den tilhøyrande teksten som type. |

Dette er eit utval. Vi knyter utdraget til post, samling, kjelde-ID, inventarnummer og registrert endringsdato når han finst. Vi gjer mellomrom einsarta og tek vekk punktmerke fremst på franske nummerlinjer. Vi hoppar over nettadresser, felt med HTML og lange oppføringar i staden for å kutte teksten. Grensa er 112 teikn for V&A, Finna og Mobilier national og 180 for dei andre kjeldene. Tom liste kan òg tyde at eit museum har meir informasjon på eigne sider. Sjå [merkeuttrekket](../marks.py) for feltval og kontroll.

## Par, sett og møblement

`katalog.groups` tek med minst to godkjende postar frå same museum og institusjon. Ved V&A følgjer vi lenkjer merkte «Pair», «Set» og «Ensemble». Ved Rijksmuseum følgjer vi «pendant». Lenkja kan gå berre éin veg. Vi følgjer lenkjer av same slag vidare i utvalet. Eit par må ha nøyaktig to medlemmer. For oppføringane i `seating_groups.json` kontrollerer vi at inventarnummeret framleis stemmer og at museet framleis omtalar paret, settet eller møblementet i tittelen. Vi tek vare på tittelen til kvar gjenstand som belegg.

Rijksmuseum opplyser òg om gjenstandar som er del av ein felles hovudpost. Då får gruppa typen `parent`, og `reference` viser til nummeret på hovudposten. Gruppetypen `inventory` byggjer berre på inventarnummer. Etter siste felles siffer skil vi ut éin stor bokstav ved Nasjonalmuseet, bindestrek og éin stor bokstav ved Rijksmuseum, skråstrek og tre siffer ved Mobilier national eller kolon og siffer ved Finna. I serien `KM245` frå Kerava skil vi ut den siste gruppa med tre siffer etter understrek. Til dømes høyrer `KM245_201708_002_001` og `KM245_201708_002_003` til `KM245_201708_002`. Ein slik serie kan romme ulike typar og design. Vi slår aldri saman sjølve gjenstandane på dette grunnlaget.

## Fargar i museumsfotoa

For kvart objekt brukar vi fotografiet med kontrollsummen `image_sha256`. Når eit arkivfoto finst, gjeld kontrollsummen den fila. Vi skil ut stolen med IS-Net og dei kontrollerte utsnitta i `foreground_review.json` og `palette_review.json`. Vi tek berre med biletpunkt med ein maskeverdi på minst 230 av 255 og fjernar eitt biletpunkt langs kanten.

[Programmet](../colours.py) grupperer biletpunkta i fargerommet OKLab. Det slår saman små eller nærståande grupper og reknar ut ein gjennomsnittsfarge i sRGB for kvar av dei. `family` er ei grov inndeling ut frå lysleik, kulør og fargestyrke. Kvar prosentdel gjeld utvalet av biletpunkt. Lyssetjing, skugge, falming og restar av bakgrunnen kan påverke målinga. Bruk kjelda når du skal vurdere den opphavlege overflatebehandlinga.

Køyr `python -m katalog.colours arbeidsmappe --verify` med kjeldebileta og modellvektene i arbeidsmappa for å kontrollere fargeprøvene. Med `--ids` kan du avgrense kontrollen til enkelte objekt. Med `--reuse` kan du bruke masker frå ein kontrollert byggjeprosess.

## Fleire foto av ein gjenstand

`katalog.views` knyter foto til gjenstanden med både post-ID og inventarnummer. Met gjev oss `primaryImageSmall` og `additionalImages`, Cleveland `images` og `alternate_images` og Finna `imagesExtended`. For Finna sjekkar vi biletnummer og rettar for kvart einskilt foto. Vi har utelate teksturkarta frå Partage Plus med filnamn som `NBA99050_108_4.jpg`. Vi tek med detaljfoto som viser stempel og undersider. Ved Met brukar vi storleiken `web-large`. Vi har kontrollert at bileta kan lesast, og lagra storleiken og SHA-256 for den versjonen vi fekk. Musea kan seinare byte ut filene.

For Nasjonalmuseet samanliknar vi nettadressa til gjenstanden og inventarnummeret med museumsposten. Vi følgjer `images` når filnamnet stemmer med IIIF-manifestet, og lagrar krediteringa frå kvart foto. Vi tek ikkje med panorama, gigapikselbilete eller 360-gradarsvisingar. Lenkja i `image_rights` viser til samlinga. Sjekk alltid vilkåra for kvart foto hos museet.

Ved Smithsonian les vi `online_media.media` i Open Access-posten. Cooper Hewitt brukar `CHNDM` som museumskode og `CHSDM` i biletnummeret. National Museum of American History og National Museum of African American History and Culture brukar høvesvis `NMAH` og `NMAAHC` begge stader. Vi krev `type = Images` og `usage.access = CC0` for kvart einaste bilete. Nummeret i `media.id` må svare til lenkja frå museet. Vi kontrollerer versjonen med høgst 950 pikslar på lengste side.

Ved V&A må biletnummeret stå både i `record.images` og i `_images_meta`. Vi krev eiga kreditering for kvart bilete og at museet har sett `sensitiveImage` til `false`. Vi brukar den offentlege IIIF-tenesta med inntil 800 pikslar på lengste side. Museet sine [vilkår for bilete](https://www.vam.ac.uk/info/va-websites-terms-conditions) gjeld òg når du finn biletet gjennom STOLAR.

Innanfor kvar post tek vi bort gjentekne lenkjer, identiske filer og like pikseldata. Vi tek òg bort bilete som skil seg frå eit tidlegare bilete med høgst fem bit i det visuelle fingeravtrykket. Denne regelen kan òg fjerne svært like motiv. Kjeldebiletet til modellen kjem alltid først i samanlikninga. Bruk `archived_image_url` der det finst, elles `image_url`. Dei andre bileta kan vise detaljar og heile møbelsett. Vi tel dei aldri som eigne stolar.

```sql
SELECT c.id, c.title, i.image_url, i.image_credit, i.image_rights, i.width_px, i.height_px
FROM chairs AS c JOIN other_images AS i ON i.chair_id = c.id
WHERE c.museum = 'FI'
ORDER BY c.id, i.position;
```

Eit objekt som fekk ny modell, har same museums-ID og inventarnummer som før. Dersom det fanst ein eldre modell, ligg LFS-referansen framleis i `originals.jsonl.gz`. Når ein post i den eldre CSV-fila fekk sin første modell, har vi kontrollert og registrert museumsfotoet og råmodellen i `reconstruction_review.json`. `source_mesh_url` er berre fylt ut dersom den historiske modellen faktisk vart brukt. Dersom vi valde eit anna foto frå museet, viser `image_url` til det valde fotoet og `archived_image_url` er tomt. På den måten kan ein skilje kjeldebiletet frå ein annan visingsvinkel av same gjenstand.

Nokre arkivmodellar syner to møblar i same fotografi. Der vi kan kjenne att den katalogførte gjenstanden, vel `keep_object` den eine av to skilde former. Vi kontrollerer SHA-256 for råmodellen og at det er eit tomrom mellom formene. Den valde forma får måla til gjenstanden. Når museet har registrert eit par med mål for éin stol, viser vi éin representant og opplyser om dette i `geometry_note`. Paret tel som éin post.

På lagerfoto kan inventarlappar, trådar og underlag følgje med inn i modellen. Når vi kan skilje dei frå møbelet, registrerer vi området vi skjer bort i `remove_box_m` eller fleire slike område i `remove_boxes_m`. Koordinatane er i meter og gjeld modellen før første snitt. For `O1153451` har vi mellom anna fjerna dei kvite platene under føtene. Kvart snitt må fjerne noko, og til saman må snitta ta bort mindre enn seks prosent av volumet. Etter siste snitt tilpassar vi modellen til måla frå museet på nytt.

Nokre fotografi av krakkar med flatt sete gir ei skeiv sitjeflate i modellen. Vi brukar berre `level_top` etter å ha kontrollert krakken frå fleire vinklar. Vi reknar ut eit plan frå den flate delen av setet og justerer høgda over golvet. Området som støttar planet, må utgjere minst 45 prosent av rektangelet rundt krakken sett ovanfrå. Yttermåla og talet på trekantar er uendra.

Dei første krakkane har kvadratisk sete. For desse brukar vi `seat` for å rette opp setet og `seat_and_legs` når fire bein òg har ei felles helling. Med `rectangular_seat` og `rectangular_seat_and_legs` kan vi handsame krakkar med ulik breidd og djupn. Vi fjernar då eventuelle avskilde skal inne i modellen før vi finn planet, og vurderer kvart bein mot breidda og djupna kvar for seg. Til dømes fekk `MET-4551` retta opp setet og justert avstanden frå føtene til golvet. I `geometry_note` kan du lese kva som er gjort med kvar krakk.

Vi fyller berre eit brot i ein modell når fotografiet og delane som står att, viser kvar stykket høyrer heime. I `geometry_review.json` gjeld `stretchers_mm` sprosser mellom beina og `back_rails_mm` korte brot i tverrsprosser i ryggen. Ein boge eller ein utskoren detalj kan bli enklare enn på fotografiet. Kvar reparasjon har to endepunkt og ein radius i millimeter. Tala er anslag i koordinatsystemet til den ferdige modellen. Dei er ikkje mål frå museet.

På sfinksstolen `MET-744251` viser to fotografi korleis ei tverrsprosse bind saman dei to kryssa under setet. I modellen er den dreia sprossa ein rett sylinder. For slike lange sprosser frå side til side krev vi at begge endane ligg minst éin radius inne i ramma. Sprossa må gå om lag vassrett gjennom midten av understellet. Ho kan berre krysse eitt ope mellomrom, og dette kan vere høgst 80 prosent av breidda til stolen.

For bøygde ryggsprosser har `back_rails_mm` to ekstra tal etter radiusen. Dei viser kor langt midtpunktet er flytta langs Y- og Z-aksen frå den rette linja mellom festepunkta. Vi anslår bogen ut frå fotografiet og tilsvarande sprosser i same rygg. For å finne eit punkt på bogen startar du med eit punkt på den rette linja, ein brøkdel `t` av vegen frå start til slutt. Legg til `4t(1−t)` gonger forskyvinga langs kvar av aksane. I `frame_repairs` heiter desse forskyvingane `arc_y_mm` og `arc_z_mm`.

Feltet `armrests_mm` gjeld korte brot i eit armlene. Dei to endane må liggje på same side av setet. Ei rett linje mellom dei skal følgje djupneretninga til stolen og krysse eitt ope gap på høgst 65 mm. Vi skil desse delane frå sprossene i ryggen slik at du kan finne dei att med `kind = 'armrest'` i tabellen `frame_repairs`.

Feltet `uprights_mm` gjeld loddrette brot på høgst 55 mm, til dømes i ei ryggspile, eit stolbein eller festet til eit ornament. Kontrollen krev at begge endepunkta ligg inne i den opphavlege forma, at det er eit gap mellom dei, og at kvar ny del gir nøyaktig éi ny kopling. Kjem ei ny sprosse til å gå tvers gjennom ein tredje del av stolen, stoppar bygginga. Yttermåla skal vere uendra.

For `RM-20063052` ser ein til dømes ei tynn tverrsprosse mellom sidene. Modellen mangla ein del av henne. Dei to endepunkta for reparasjonen må liggje inni dei opphavlege delane. Vi kontrollerer at sprossa kryssar eit ope gap, at modellen heng saman etterpå, og at yttergrensene er uendra. Du finn forklaringa i `geometry_note` i katalogen og i sjølve GLB-fila.

## Slik les du måla

Høgd, breidd og djupn gjeld heile møbelet. Mål av setet, framkanten, bakkanten og sargen har eigne felt. I `measurement_text` finn du måla slik museet skreiv dei, eller ei avskrift av verdiane med einingar og merknader. `measurement_source` viser kva kjeldefelt vi har brukt.

Når museet oppgir dei same måla i både tommar og metriske einingar, samanliknar vi tala i `dimension_checks`. Vi tek vare på brøkane i tommemåla og rekkjefølgja i kjelda. Vi godtek eit avrundingsavvik på inntil 0,37 cm. `unit_conflict` viser at dei to einingane gir ulike mål. `overall_differs` viser at teksten og dei eigne målfelta hos museet er usamde. `axis_order` viser at breidda står før høgda. Med `axis_inferred` merker vi eit tolka målepunkt. For `CH-1938-58-1092` les vi lengda som høgda på stolen. På krakken `NMAAHC-2010.19.2` har museet oppgitt tre mål, men berre merkt dei to første. Vi les det tredje som djupna.

For `MET-42746` står det både 29 15/16 tommar og 53,2 cm. Modellen følgjer djupna i det eigne målfeltet hos museet, 53,2 cm.

V&A oppgir enkelte mål i fot og tommar. Til dømes svarar 1 fot og 11½ tommar til 59,69 cm. Når museet gir alle tre måla i metriske einingar i tillegg til eldre mål i tommar, brukar vi det samla metriske settet. Du kan samanlikne begge seriane i avskrifta. Eit omrekna mål kan ha fleire desimalar enn presisjonen i kjelda tilseier.

Vi vel ei komplett, datert måling av sjølve gjenstanden når denne kan skiljast frå eldre katalogmål. For `O70723` viser `measurement_source` til målinga 5. april 2017. `O70726` har berre fått kontrollmålt høgda, så modellen følgjer dei samla måla frå inventarboka. Merknader om felles mål og mål som museet ikkje har kontrollert, står i same felt.

Eit særskilt mål i `dimensionsNote` frå V&A må ha både målepunkt og eining. For `O80448` er setehøgda 46 cm, medan toppen av sargen er 39,5 cm over golvet. Dersom det finst fleire høgder utan opplysning om målepunktet, brukar vi den største for heile gjenstanden. Feltet `weight_label` viser kva tal, eining og eventuelle atterhald som høyrer til vekta i `weight_kg`.

## J. Paul Getty Museum

Vi henta sitjemøblar frå [den opne samlinga til Getty](https://data.getty.edu/museum/collection/). For kvar post med kjeldekoden `JPGM` er `source_id` koden i nettadressa til museet. `record_url` peikar på den maskinlesbare posten. `other_numbers` inneheld lenkja til den eigne biletposten.

Vi kontrollerte CC0 for både data og foto og såg etter nedlastingsløyve på biletposten. Fotoet må vise til same gjenstand, biletnummer og IIIF-teneste som hovudbiletet på gjenstandsposten. To foto av tomme rammer er haldne utanfor.

Vi samanlikna høgd, breidd og djupn med målteksten frå museet, avrunda til éin desimal i centimeter. Vi tok vare på atterhald om opphav, til dømes «Attributed to» og «possibly London». Opplysningar om personar er knytte til identifikatoren i produksjonshendinga. Eldre attribusjonar står i kjeldeposten.

## Museum für Kunst und Gewerbe Hamburg

Dei fem stolane frå Hamburg har kjeldekode `MKG`. [LIDO-utdraget frå museet](https://github.com/MKGHamburg/MKGCollectionOnlineLIDO_XML/tree/1343646f3e4209960cce5770b2574ab7483fdff0) gir både inventarnummer og lokal ID. Vi har kontrollert begge mot kvar gjenstandsside. Søk etter `source_id` i XML-fila som `record_url` peikar på. `katalog.hamburg.chair` les eitt LIDO-element og skil mellom lisensane for opplysningane og for bileta.

`Entwurf` er utforming. `Ausführung` og `Herstellung` gjeld framstilling. For stol 1992.271 har vi difor teke vare på både året Otto Wagner forma stolen (1904) og året Gebrüder Thonet laga han (1906). Årstalet i søk er 1906. Dei andre postane med berre år for utforminga er merkte med `design_date_only`. Personar og verksemder er knytte til GND-nummera i LIDO. For Carlo Bugatti sin stol 1982.015 brukar modellen berre venstre del av biletet. Skrivebordet til høgre ligg utanfor utsnittet.

## Mobilier national

For kvar stol frå Mobilier national (`MNF`) har vi kontrollert at inventarnummeret på gjenstandssida og i filnamnet til fotografiet stemmer overeins. Vi brukar berre foto som samlinga merker med `pub` (Licence Ouverte 2.0). Andre foto av same stol kan ha andre vilkår. I `other_numbers` finn du både ID-en til gjenstanden og ID-en til fotografiet. Namn på fotografen og oppdateringsår der det finst, står i `image_credit`.

Museet oppgir tre mål i centimeter i rekkjefølgja *h × l × L*. For sitjemøblar les vi dei som høgd, breidd og djupn. Vi kontrollerer at tala stemmer med dei tre måla i meter i samlingsregisteret. Den siste aksen er tolka som djupn. Sjå `measurement_text` for ordlyden i kjelda.

Tidsrommet for ein stilperiode kan vere lengre enn perioden som er registrert på gjenstanden. Vi tek vare på namnet på perioden og brukar årstala frå gjenstandsposten. Årstal for utforming står i `date_events` med rolla `conception`. Namngjevne verkstader i `production_origin` står under opphav, med eigne identifikatorar. Kvar av dei franske termlistene for materiale, stil og møbeltype har si eiga nummerrekkje.

## Ulike dateringar hos V&A

For nokre gjenstandar oppgir kortomtalen ei anna datering enn produksjonsfeltet hos V&A. For krakken [W.7-1952](https://collections.vam.ac.uk/item/O372124/) står det «ca.1850» i kortomtalen og «ca. 1750» i produksjonsfeltet. Vi tek vare på begge lesemåtane. Vi brukar produksjonsfeltet i søk og sortering.

`date_note` får verdien `structured_date_preferred` i desse tilfella. Den korte teksten i `date_events` med rolle `V&A · briefDescription` er eit kontrollert utdrag frå kortomtalen. Vi reknar ikkje ut noko årsspenn for utdraget. Årstal som gjeld utforming, erverv eller konservering er haldne utanfor samanlikninga.

## Bruk og utstillingar

`date_events` gjeld formgjeving, produksjon og merkte utdrag frå kortomtalar. I `history_events` finn du tidsrom for bruk og utstillingar som musea har knytt til stolen. Opplysningane der påverkar ikkje dateringa av møbelet. Finna brukar `käyttö` for bruk og `näyttely` for utstilling. Vi tek vare på usikre bruksperiodar som tekst. Datoar i utstillingstitlar og opningsdatoar utan sluttdato gir ingen sluttdato i registeret.

I SQLite kan du finne stolane museet oppgir var i bruk i 1958. Spørjinga avgrensar seg til tidsrom med to kjende grenser.

```sql
SELECT c.id, c.institution, c.title, c.dating, h.date_label
FROM chairs AS c JOIN history_events AS h ON c.id = h.chair_id
WHERE h.kind = 'use' AND 1958 BETWEEN h.year_from AND h.year_to
ORDER BY c.institution, c.id;
```

## Kven har laga stolen?

Feltet `makers` gjeld sjølve gjenstanden. Her finn du til dømes skiljet mellom designar, produsent og møbeltapetserar. `qualifier` tek vare på atterhald ved ei tilskriving. Den opphavlege teksten står i `attribution`. Manglar det opplysningar om opphav, viser `maker_status` korleis museet har registrert dette.

Vi har knytt postane frå Nasjonalmuseet, Victoria and Albert Museum, Rijksmuseum, The Met, Cleveland Museum of Art og Mobilier national til namna i samlingsregistra. Nøkkelen er kombinasjonen av museum og lokal identifikator (`authority`). Vi slår aldri to personar saman berre fordi dei har same namn. Nokre museum viser òg til Wikidata eller Gettys Union List of Artist Names. Ein slik referanse kan hjelpe deg å finne den same formgjevaren i fleire samlingar.

`maker_profiles` inneheld berre profilar som er knytte til stolen. I SQLite ligg namneformene i `maker_aliases`. Visninga `credits` koplar profilane til rollene og tek òg med dei som manglar profil. Årstal i ein profil gjeld personen eller verksemda. Sjå `dating` for alderen på stolen. For nokre V&A-gjenstandar har vi henta modellnamn og søkjeord frå museumsomtalen.

Nasjonalmuseet kan endre namnet på ei verksemd og dermed òg slutten på nettadressa. Vi tek vare på adressa frå gjenstandsposten i `authority`. Vi brukar den nye adressa i `url` når begge lenkjene viser til same produsentnummer. Døme er dei to namneformene for Steen & Strøms Møbelfabrikk AS med nummer 35528.

### Same opphavsperson i fleire samlingar

I `maker_matches` viser `credit_position` til plassen i `makers`. Den første krediteringa har nummer 0. `group_id` knyter saman ulike namneformer. Kvar kopling gjeld ei bestemt kjelde, ein gjenstand, eit namn, ei rolle og eventuelle atterhald og identifikatorar. Ei tilskriving er framleis usikker sjølv om identiteten til personen er kjend.

Feltet `basis` viser kva vi bygde vurderinga på.

| Verdi | Grunnlag |
|---|---|
| `identifier` | Felles identifikator i Wikidata eller Getty ULAN. |
| `name_dates` | Namnet og årstala for liv eller verksemd samsvarar. |
| `name_context` | Namn, rolle og opplysningar om gjenstandane peikar på den same personen eller verksemda. |
| `date_variants` | Kjeldene oppgir ulike årstal. Vi held på årstala frå kvart museum. |

Verksemda Gebrüder Thonet og personen Michael Thonet har kvar si gruppe. Den uspesifiserte namneforma «Thonet» gir inga automatisk kopling. I SQLite viser `shared_makers` berre grupper med minst to kjelder i utgåva. Du kan til dømes samanlikne kva musea skriv om stolane til Verner Panton.

```sql
SELECT c.id, c.institution, c.title, c.dating, m.name, m.role, m.qualifier, m.match_basis
FROM credits AS m JOIN chairs AS c ON c.id = m.chair_id
WHERE m.group_id = 'verner-panton'
ORDER BY c.year_from, c.id;
```

### Materiale og datering i Finna

For 48 gjenstandar utan indeksert materialliste har vi samanlikna korte uttrykk i `rawData.description` med `objectDescriptionSet/descriptiveNoteValue` i LIDO. Vi tek vare på bøyingsformer og atterhald i `medium`. «Pyökki- tai koivurunkoinen» seier at ramma er av bøk eller bjørk. Vi vel ikkje mellom dei. «nahkalla (verhoilu ei alkuperäinen)» gjeld eit seinare trekk. «Höylätystä laudasta» viser til høvla bord, medan namnet «Bergamoidnahkainen» åleine ikkje avgjer kva trekket inneheld.

For gyngestolen Matleena (ASKAHE424) og stolen Marski (ASKAHE2004065) stadfestar `eventMaterialsTech` dei indekserte materiala. Årstalet 1961 står ved hendinga `suunnittelu` og gjeld formgjevinga. Produksjonsåret er ukjent. I begge tilfella kontrollerer vi òg inventarnummer, institusjon og mål før vi tek opplysningane inn i registeret.

### Finske designarar og verksemder

[KANTO](https://finto.fi/finaf/fi/) er registeret til Nasjonalbiblioteket i Finland. I `kanto.json` viser `credits` nøyaktig kva for gjenstand, namn og rolle ei kopling gjeld. Nye gjenstandar får inga automatisk kopling. Kvar oppføring har ein nisifra nøkkel som svarar til siste del av nettadressa i `maker_profiles.url`.

* Når Finna har ein KANTO-identifikator eller ein samsvarande ISNI, står han uendra i `makers.authority`. Til dømes viser Finna direkte til [Eero Aarnio](https://finto.fi/finaf/fi/page/000113906).
* Når `makers.authority` byrjar med `STOLAR:KANTO:`, har vi gjort koplinga i STOLAR. Vi har kontrollert namn, tidsrom, rolle og kjeldene i registeret. Til dømes er dei fem møblane frå Lahti med namnet «Borg Olli» daterte til 1956–1969. Kjelda til [Olli Borg (1921–1979)](https://finto.fi/finaf/fi/page/000237953) omtalar han som interiørarkitekt. Ein namnebror i registeret er fødd i 1970.

Vi tek vare på namnet og rolla slik museet har skrive dei. Profilen har eigne felt for namneformer, årstal og yrke. Dei finske yrkesnemningane kjem frå [MTS](https://finto.fi/mts/fi/) gjennom KANTO. Dei viser kva registeret opplyser om personen, medan `makers.role` gjeld arbeidet med denne gjenstanden. Sjå [vilkår og kreditering](../TERMS.md).

## Museumsord og omgrep

I `term_links` finn du ord slik dei står hos museet, med ein post for kvar språkform av eit omgrep. Kvar rad har eit bruksområde i `kind`. Eit emneord kan vise til noko stolen er dekorert med, og fortel ikkje nødvendigvis kva han er laga av.

* Finna gir emneord frå dei finske omgrepsbasane KOKO, MAO og YSO. Til dømes er *tuolit*, *chairs*, *stolar* og *stuolut* kopla til same omgrep i KOKO. Språkkodane er `fi` (finsk), `en` (engelsk), `sv` (svensk) og `se` (nordsamisk).
* Når produksjonshendinga i Finna har ein eintydig KOKO-kode for eit materiale, kontrollerer vi kvar språkform mot materiallista i same post. For [stolen frå Museovirasto](https://www.finna.fi/Record/museovirasto.49F00908EF6496EC0C07C28DFF43BF69) har *sinkki (metallit)*, *zinc* og *zink* den same [koden for sink](https://www.yso.fi/onto/koko/p36770). Du finn språk og rolle i `term_links` og koplinga til materialnamna i `material_authorities`.
* Rijksmuseum gir mellom anna nederlandske og engelske namn på materiale og gjenstandstypar. Vi har teke med dei oppgjevne koplingane til Getty AAT og Wikidata. Det same gjeld emne hos The Met.
* V&A har eigne kodar for materiale, teknikkar, stilartar og kategoriar. Vi held desse åtskilde frå Getty-ID-ar, sjølv når museumskoden byrjar med `AAT`.

Bruk `COUNT(DISTINCT chair_id)` når du tel stolar i SQLite-tabellen `term_links`. Eitt objekt kan ha fleire språklege variantar og fleire emne.

## Søkjeord på nynorsk og engelsk

STOLAR har laga eit eige søkjeregister på nynorsk og engelsk. Søk etter *bjørk* eller *birch* for å finne att både *koivu*, *bjørk* og *birch*. I `search_terms` er `matched_text` eit ordrett døme frå feltet som står i `source_field`. Vi vel éi tilvising per stol og søkjeord og prioriterer eigne material- og teknikkfelt. Heile ord og uttrykk gir treff. Til dømes får *tulip poplar* oppslaget tulipantre.

Sjå alltid på samanhengen. Det nemnde treverket kan høyre til ein liten del av stolen, og trekket kan ha kome til seinare. Eit museum kan òg oppgje fleire moglege materiale. Når kjelda berre oppgjev «tre», får stolen plass i materialgruppa for tre utan at vi vel eit treslag. [Ordlista og reglane](../index_terms.py) viser kva nemningar vi kjenner att.

I «Treslag» finn du òg samleord som *lauvtre* (finsk *lehtipuu*) og handelsnamn som *huali*. Vi held på skiljet mellom *huali* og *huanghuali*. *Or* får berre oppslag som treslag når det står åleine i materiallista til Nasjonalmuseet. I «Teknikk» finn du både *dreid*, *sorvaus* og *turned* under *dreiing*.

To materialskildringar frå V&A inneheld kursivmerking midt i eit ord. I `medium` står det *huanghuali* for O368899 og *Huali wood* for O498891. I kjeldefila `observations.jsonl.gz` ligg framleis originalteksten med merkinga.

I «Materialnamn» kan du velje til dømes *messing*, *fløyel* eller *kryssfiner*. Kombiner med «Treslag» for å finne stolar med både bjørk og kryssfiner. Ei kjelde kan nemne desse kvar for seg. Når du vil finne nettopp kryssfiner av bjørk, kan du sjå etter eit uttrykk som *koivuvaneri* i `matched_text`.

```sql
SELECT c.id, c.institution, c.medium, s.matched_text, s.source_field
FROM chairs AS c JOIN search_terms AS s ON s.chair_id = c.id
WHERE s.kind = 'substance' AND s.label_en = 'plywood'
  AND EXISTS (
    SELECT 1 FROM search_terms AS w
    WHERE w.chair_id = c.id AND w.kind = 'wood' AND w.label_en = 'birch'
  )
ORDER BY c.institution, c.id;
```

Ord som *fløyel* seier ikkje kva fibrar stoffet er vove av. Vi tek med silke eller bomull når kjelda nemner det. Samansetjinga *silkefløyel* gir difor to oppslag med same kjeldeord. Hald òg auge med skilnader mellom emneord og skildring. For [O122351](https://collections.vam.ac.uk/item/O122351/) står det «leather» i materiallista og «Faux leather» i skildringa. Begge uttrykka er søkbare, med kvar si tilvising.

[Stil- og stadnamna](../names.py) kjem frå `styles` og `places`. Vi samlar til dømes *rokokoo*, *Rokokko* og *Rococo* under rokokko. Stilperioden i det gamle STOLAR-registeret står for seg i `legacy_style`. Registeret brukar ikkje alder, nasjonalitet eller utsjånad til å fastsetje ein stil.

Søk på *Wien* gir òg treff på *Vienna*. Ein post med «Wien, Itävalta» gir treff på både Wien og Austerrike. Når berre byen er oppgjeven, legg vi ikkje til land. England, Storbritannia og Det sameinte kongeriket har kvart sitt oppslag. Sjå `place_relations` for å skilje staden der ein stol vart teikna frå staden han vart laga. Hald på atterhalda når du brukar slike opplysningar vidare.

## Byggjemåte og detaljar

Kva har eit nederlandsk «H-vormig kruis» og ei finsk «H-tuki» sams? Begge viser til stag som dannar ein H mellom stolbeina. I galleriet kan du velje «Byggjemåte og detaljar» og søkje etter eit av uttrykka. I SQLite finn du dei slik.

```sql
SELECT c.id, c.title, t.matched_text, t.source_field, c.museum_url
FROM search_terms AS t JOIN chairs AS c ON c.id = t.chair_id
WHERE t.kind = 'feature' AND t.label_en = 'H-stretcher'
ORDER BY c.museum, c.id;
```

[Ordlista](../features.py) brukar korte uttrykk i `object_type`, `title`, `part_types`, `alternative_titles` og `medium`. Vi har òg henta nemningar frå skildringane i tabellen nedanfor. For desse felta inneheld [kjeldeutdraga](feature_evidence.jsonl.gz) museums-ID, inventarnummer, feltnamn og dei korte uttrykka i originalform. Finna-postane er òg kontrollerte mot institusjonen. Vi har utelate resten av museumsteksten.

| Kjelde | Felt i museumsposten |
|---|---|
| V&A | `physicalDescription` |
| Rijksmuseum | `referred_to_by` med klassane 300404670 og 300435452 |
| Finna | `objectDescriptionSet` med «fyysinen kuvaus» i LIDO-posten |
| Cooper Hewitt og National Museum of African American History and Culture | `notes` merkt «Description» |

Du kan kontrollere eit treff med `katalog.descriptions.evidence(rad, svar)`. Bruk rada frå `working.jsonl` og JSON-posten frå museet. For Finna treng du éin post i `records` frå eit svar med LIDO-feltet `fullRecord`. Funksjonen avviser svar for andre gjenstandar. Han returnerer det korte utdraget eller `None` dersom skildringa ikkje har treff. Samanlikn resultatet med `katalog.features.index().get(rad["id"])`. Museumsdata kan ha endra seg sidan vi laga utgåva.

Treffa gjeld ord i museumsposten. Stolen kan ha vore bygd om, trekt om eller reparert. Fleire opplysningar kan gjelde delar av eit sett. Eit manglande treff seier ikkje om ein detalj finst på stolen. Ingen av desse oppslaga byggjer på ei tolking av 3D-modellen.

## Brukshistorie og litteratur

I `associated_entities` finn du namn og stader som museet knyter til stolen. Sjå alltid på `role`. Ein stol i stil med Duncan Phyfe er til dømes registrert med «Style of». Då kjem ikkje Phyfe inn som opphavsperson på grunnlag av denne tilknytinga. Ein tidlegare eigar får rolla «Owned by». Ordet «käyttö» i finske postar viser til bruk. Frå slike hendingar har vi valt ut kommune, by eller land. Vi tek ikkje med gateadresser eller namna på private brukarar frå desse felta.

* [Smithsonian Open Access](https://www.si.edu/openaccess) gir mellom anna opplysningar om eigarar, brukarar, innsamling og motiv. «Indexed culture» er eit søkjeord hos museet. Staden der ein stol vart brukt, kan vere ein annan enn produksjonsstaden. Datoen i `record_modified` kjem frå `lastTimeUpdated` i samlingsuttrekket og er rekna om til UTC.
* Hos National Museum of American History brukar vi «ID Number» til å identifisere den enkelte gjenstanden. Andre katalognummer og innkomstnummer står med dei opphavlege feltnamna i `other_numbers`. Tidlegare inventarnummer hos Cleveland Museum of Art ligg i same felt.
* [V&A](https://developers.vam.ac.uk/) skil mellom tilknyting og motiv. «Associated with» viser kven eller kva museet knyter til stolen. «Subject» tyder at personen, staden eller hendinga er eit motiv. For [W.25-2016](https://collections.vam.ac.uk/item/O1359610/) er Tendo Mokko registrert som produsent, medan Kenzo Tange står i det første av desse felta.
* `bibliography` inneheld korte litteraturtilvisingar frå museumskatalogane. `locator` kan vise til ei side, ein figur eller eit nummer i ein auksjonskatalog. Same kjelde kan omtale fleire objekt. Vi tek vare på oppgjevne lenkjer til mellom anna Internet Archive og JSTOR. Tilgang til sjølve publikasjonen kan krevje innlogging.
* Finna har litteratur under `relatedWorkSet`. Vi brukar berre oppføringar med rolla `julkaisu` eller `kirjallisuus`. Sidetal og utgåveopplysningar står i den opphavlege tilvisinga. Samlingsnamn og bruksstader blir haldne utanfor litteraturlista.
* V&A kan føre fleire publikasjonar i same innførsel. Vi held ei lenkt bok med lokal katalogkode skild frå ei anna tilvising i friteksten. For lengre oppføringar tek vi med den korte tilvisinga der vi kan skilje henne frå omtalen. På museumssida finn du den fullstendige posten.
* Rijksmuseum koplar somme gjenstandar til bøker og artiklar i biblioteket sitt. Vi følgjer tilvisinga i `assigned_by` og kontrollerer identifikatoren for kvar utgåve mot bibliotekposten. Til dømes er [RM-200318392](https://id.rijksmuseum.nl/200318392) ført som nummer 466 i [Catalogus van meubelen en betimmeringen](https://id.rijksmuseum.nl/30125657). I galleriet kan du gå vidare til andre stolar som museet knyter til den same utgåva.

I SQLite kan du til dømes finne dokumenterte bruksstader og gå vidare til museumsposten.

```sql
SELECT c.id, c.title, e.name AS bruksstad, c.museum_url
FROM chairs AS c
JOIN associated_entities AS e ON e.chair_id = c.id
WHERE e.kind = 'place' AND lower(e.role) IN ('place used', 'käyttö')
ORDER BY e.name, c.id;
```

## Korleis museet fekk stolen

`credit_line` tek vare på krediteringa til museet. Når ho seier korleis museet fekk gjenstanden, gjer `acquisition_method` det mogleg å finne til dømes gåver, kjøp og lån på tvers av språka. Eit namn eller ei tilvising til eit fond er ikkje nok. Vi skil òg mellom å få sjølve stolen og å få pengar til å kjøpe han.

For Rijksmuseum kontrollerer vi at nettsida har same objekt-ID i den kanoniske lenkja, same permanente lenkje og same inventarnummer som i Linked Art. Vi tek vare på heile feltet «Verwerving» i `acquisition_statement`. Oppgjeven månad og dag blir ståande der. Året går inn i `accession_year`, åtskilt frå dateringa av stolen. Dersom «Verwerving» og krediteringa seier ulike ting, viser vi begge og lèt metoden stå open. Det gjeld til dømes [RM-20056804](https://id.rijksmuseum.nl/20056804).

## Rijksmuseum

«Fysieke kenmerken» gir ei kort materialskildring på nederlandsk i `medium` der den finst. Dei einskilde materiala og lenkjene til fagorda frå Linked Art står framleis i `materials` og `material_authorities`. «Copyright» på objektsida gir merknaden i `object_rights`.

I Linked Art kan feltet `technique` vise både til eit arbeid og til rolla til den som gjorde det. Vi skil dei ved hjelp av omgreps-ID-ane frå museet. For [RM-200318392](https://id.rijksmuseum.nl/200318392) finn du til dømes *vergulden* (forgylling) under `technique` og *meubelmaker* (møbelsnikkar) under `maker_role` i `term_links`. Rolla kan vere kjend sjølv når ingen har namnsett snikkaren. Feltet `techniques` samlar éi nemning per teknikk frå produksjonen og delhendingane.

Utgangspunktet er [Linked Art-tenesta til Rijksmuseum](https://data.rijksmuseum.nl/). Vi følgde lenkjer frå kvar objektpost til stadnamn, opphavspersonar, samlingar og andre gjenstandar. For å kople inn nye opplysningar må både museums-ID og inventarnummer stemme. `related_objects` tek vare på tilhøvet slik museet omtalar det. Eit anna eksemplar av same modell kan ha sitt eige inventarnummer.

Vi skil den som laga gjenstanden frå den som kan ha inspirert utforminga. Namn på moglege opphavspersonar og stader får ein merknad i `qualifier`. Til dømes er Jan Ermans knytt til `RM-200391151` med atterhald. Samlingstilhøyrsle i «Entire Public Domain Set» står i `collections`. Vilkåra for akkurat det biletet vi brukte, står i `image_rights`.

## Minneapolis Institute of Art

Vi fann objekt gjennom [det opne samlingsuttrekket](https://github.com/artsmia/collection/tree/790eb625934680f2eeccb262391618d2ca948486) og kontrollerte ID og inventarnummer mot [den levande katalogen](https://collections.artsmia.org/). Det finst fleire kopiar av mange postar i uttrekket. Vi brukte berre éin post per museums-ID. Datering, namngjeven opphavsperson, avdeling, stil og mål kjem frå posten i `record_url`.

Berre objekt merkte `Public Domain` med full offentleg biletvising og utan særskilt biletmerknad vart vurderte. Sjå [vilkåra til museet](https://new.artsmia.org/copyright-and-image-access). Når museet gav opp både tommar og centimeter, kontrollerte vi at dei tre måla stemde overeins. Eit enkelt mål eller ein diameter kan ikkje erstatte manglande breidd eller djupn. Eit landsnamn i kunstnarfeltet er ikkje eit personnamn. Vi tek vare på den opphavlege tilskrivinga i `attribution`.

## Datering av stolrammer og tekstilar hos The Met

Når museet daterer fleire delar av same stol, deler vi opp `objectDate` i kjeldefrasar i `date_events`. I posten MET-231929 er tekstilmønsteret datert til kring 1786. Stoffet vart vove i 1790–1791 og ramma laga i andre halvdel av 1800-talet. Eit årssøk på stolen brukar 1851–1900. Den fulle ordlyden og dei opphavlege talfelta frå museet står i `source_dating`, `source_year_from` og `source_year_to`.

Vi brukar berre frasar der alle delane er gjennomgått. Eit hundreår gir ytre grenser, til dømes 1501–1600 for «16th century». Vi tek vare på «early» og «late» utan å velje eit vilkårleg start- eller sluttår. Ei tidlegare sluttgrense frå museet gjeld framleis når den nyaste delen er datert til tidleg på 1900-talet. Når teksten berre daterer tekstilar og ei pute, eller nemner seinare delar utan dato, brukar søket heile intervallet frå museet. Sjå [dei gjennomgåtte uttrykka](../met_dates.py).

```sql
SELECT c.id, d.role, d.label, d.year_from, d.year_to
FROM dating_events AS d JOIN chairs AS c ON d.chair_id = c.id
WHERE c.museum = 'MET'
ORDER BY c.id, d.position;
```

## Opphav og roller hos The Met

Vi samanliknar bidragsytarane i objekt-API-et med [den opne tabellen](https://github.com/metmuseum/openaccess). Namna kan stå i ulik rekkjefølgje. Vi krev samsvar mellom objekt-ID og inventarnummer, den fulle namneforma med tilskriving, rolla og referansane til Wikidata og Getty ULAN. Tomme felt i tabellen beheld plassen sin. Slik blir levetida til ein designar verande knytt til designaren når museet òg nemner til dømes ein vevar eller ein oppdragsgjevar.

`name` inneheld namnet. `qualifier` viser korleis museet avgrensar bidraget, til dømes «Attributed to», «Frame by» eller «Workshop of». `role` skil mellom anna oppdragsgjevar (`Patron`), produsent og designar. `attribution` tek vare på heile krediteringa. Ei tilskriving til ein verkstad skal ikkje lesast som ei sikker tilskriving til ein person.

## Katalogane til Nasjonalmuseet

Vi les den [opne katalogen frå 4. desember 2020](https://github.com/nasjonalmuseet/collection/tree/f5851cfbad75d2a4f4b41ed628e14beac7514bd1) og samanliknar kvar gjenstand med den norske museumsposten på nett. Det eldre uttrekket er publisert under CC0. For koplinga må `NmId`, `ObjectNumber` og inventarnummeret på nettsida vere like. Vi kontrollerer òg adressa til museumsposten.

For dei nye stolane er mål med bokstavane H, B og D knytte til høgd, breidd og djupn. Rekkjefølgja varierer. Når ein bokstav manglar, krev vi at alle tre tala svarar til kvar sitt merkte `Hovedmål` i 2020-utgåva. Vi held delmål, vekt og høgd på setet utanfor denne samanlikninga. Vi bruker korkje lengd eller diameter som erstatning for eit manglande mål.

I `date_events` finn du datoar som er merkte med til dømes «design», «produksjon» og «dette eksemplar». Søk etter år følgjer produksjonen når kjelda skil mellom utforming og produksjon. Den opphavlege teksten står i `source_dating`. For opphavspersonar er både namnet og lenkja til produsentregisteret kontrollerte før vi legg til rolle og eventuell uvisse.

Vi brukar berre nye foto med fotografnamn og samsvar mellom filnamnet og IIIF-manifestet. Vi utelèt nye postar med merknad om opphavsrett eller ein gjeldande klausul i det eldre uttrekket. Sjå [vilkåra for bruk](../TERMS.md#nasjonalmuseet-photographs).

Du kan byggje samanlikningsfila frå eit lokalt eksemplar av kjelda. Kommandoen kontrollerer SHA-256 for kvar av dei fem delane før han les dataa.

```sh
python -m katalog.nasjonal collection-f5851cf.tar.gz katalog/data/observations.jsonl.gz nm_history.jsonl.gz
```

### Når ei høgd kan gjelde fleire delar

På museumssida for [OK-10862A](https://www.nasjonalmuseet.no/samlingen/objekt/OK-10862A) står det 115 cm i hovudmåla og 65 cm under «Høyde». I 2020-katalogen står det òg 50,5 cm. Berre 115 cm er merkt som hovudmål. Dei to andre tala har inga opplysning om kva del av stolen dei gjeld.

I den første utgåva av STOLAR vart 65 cm tolka som setehøgd. Kontrollen med `sete_ok=1` sjekka mellom anna at verdien var lågare enn totalhøgda. Han kunne ikkje stadfeste kva del museet hadde målt. Vi tek vare på verdien frå det opphavlege API-et i `legacy_seat_height_cm`. I `seat_height_cm` krev vi at kjelda knyter målet til setet.

I `dimension_readings` kan du samanlikne oppføringane. `object_page` viser underfelta i «Mål» på museumssida. `catalogue_2020` viser lengdemål frå det eldre uttrekket, i kjelderekkjefølgje. Vi tek vare på gjentekne tal. For `OK-1978-0219` manglar måleininga på eitt av tala. Du finn «43» i `text`, og `value_cm` står tomt. Måla som er brukte til å skalere modellen, står i `height_cm`, `width_cm` og `depth_cm`.

```sql
SELECT source, scope, label, text, value_cm
FROM dimension_readings
WHERE chair_id = 'OK-10862A' AND axis = 'height'
ORDER BY position;
```

Har du òg dei lagra museumspostane i `$W/harvest/NM-<id>.json` og `working.jsonl` frå `katalog.inputs`, kan du byggje målfila på nytt. Utdraget som ligg i prosjektet, er nok for å byggje databasen.

```sh
python -m katalog.readings "$W" collection-f5851cf.tar.gz nm_dimensions.jsonl.gz
```

## Kva samanliknar vi?

Feltet `earlier_catalogue` fortel om vi har funne ein eldre post for den same stolen. `earlier_catalogue_url` peikar til kjelda eller til uttrekka vi har sett saman. `catalogue_differences` viser avvik i nemning, datering, materialskildring og måltekst. Hos Nasjonalmuseet ser vi bort frå særskild vekt etter målteksten. Hos The Met samanliknar vi òg tittel, første og siste år, kultur og kreditering. Årstala er henta før eventuelle redaksjonelle rettingar. Eit tomt felt i ei kjelde er markert med `null`. Ulik skrivemåte eller teiknsetjing kan gje utslag sjølv når innhaldet er likt.

## Historisk kryssjekk av The Met

[met-history.jsonl](met-history.jsonl) inneheld 949 postar med opplysningar frå The Metropolitan Museum of Art. Vi har samanstilt to eldre uttrekk av opne museumsdata.

* [Tabell frå 2. mars 2021](https://github.com/rjkassing/Project-3-Group-2/blob/1980434936f90bd340e2171d4899b59466f8026b/Resources/MetObjectsCleaned.csv) med medium, opphav, roller og mål. Vi har brukt eit utval av radene som omtalar stolar og krakkar med tre oppgjevne mål i centimeter.
* [API-uttrekk frå 23. juni 2022](https://github.com/automateyournetwork/GET_the_MET/tree/e66768c8e8295e3a99cc9bfe0387978b6af110f6/MindMaps) med datering, originalt inventarnummer og lenkjer til bilete som museet merkte som offentleg eigedom. Feltet `snapshot_path` er stien i dette uttrekket.

Vi samanlikna objekt-ID, tittel, avdeling, ervervingsår og inventarnummer. I 19 tilfelle hadde tabellen mista nullar i starten eller slutten av inventarnummeret. Vi tok vare på teksten frå API-et etter å ha kontrollert måla. Fire kandidatar utan sikker kopling er utelatne. Gamle årstal og mål kan avvike frå seinare katalogisering. Oppdaterte museumsdata har prioritet i hovudkatalogen.

Kvar rad peikar til museumsobjektet. Verdiar med loddrett strek kjem frå felt med fleire verdiar i kjelda. `maker` kan innehalde fleire namn og roller. `api_record_date` er datoen då museet sist oppdaterte den gamle posten. Han seier ikkje når stolen vart laga.

Dette er faktadata frå [The Met Open Access](https://github.com/metmuseum/openaccess), publiserte under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Utdraget inneheld ingen biletfiler. Vilkåra for eit bilete må sjekkast på objektsida før bruk.
