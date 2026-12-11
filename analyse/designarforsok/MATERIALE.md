# Materialet i forsøket

Denne fila er sett saman av `python maskin.py materiale` frå TEKSTAR.json, KANDIDATAR.csv og simulator.py. Menneske og maskiner får same tekst i same rekkjefølgje. Kvar plass i TILDELING.csv avgjer kropp, notat, melding, rekkjefølgja på oppdraga og rekkjefølgja på kandidatane i tabellen.

## 1. Oppgåva

Ein resepsjon skal kjøpe ein stol til ein resepsjonist som sit gjennom vakter på åtte timar. Du skal velje eitt av tolv sete. Kvart sete har ei høgd, ei polstring, ei djupn, ein pris og ein karakter for utsjånad frå 1 til 5, gjeven av eit panel.

| Sete | Høgd | Polstring | Djupn | Pris | Utsjånad |
| --- | --- | --- | --- | --- | --- |
| K01 | 41 cm | tynn, 1 cm | 40 cm | 2 500 kr | 3,0 |
| K02 | 41 cm | tynn, 1 cm | 48 cm | 3 000 kr | 3,5 |
| K03 | 41 cm | tjukk, 5 cm | 40 cm | 3 500 kr | 4,0 |
| K04 | 41 cm | tjukk, 5 cm | 48 cm | 4 000 kr | 3,5 |
| K05 | 45 cm | tynn, 1 cm | 40 cm | 4 000 kr | 2,5 |
| K06 | 45 cm | tynn, 1 cm | 48 cm | 2 500 kr | 4,5 |
| K07 | 45 cm | tjukk, 5 cm | 40 cm | 4 500 kr | 4,0 |
| K08 | 45 cm | tjukk, 5 cm | 48 cm | 2 000 kr | 3,0 |
| K09 | 49 cm | tynn, 1 cm | 40 cm | 3 000 kr | 4,0 |
| K10 | 49 cm | tynn, 1 cm | 48 cm | 4 500 kr | 3,5 |
| K11 | 49 cm | tjukk, 5 cm | 40 cm | 2 000 kr | 3,5 |
| K12 | 49 cm | tjukk, 5 cm | 48 cm | 3 500 kr | 3,0 |

## 2. Bakgrunnsnotatet

Rett notat skildrar kroppen til brukaren, snudd notat skildrar den andre kroppen, og tomt notat er likt for begge.

**Kropp A.** Notat frå ergonomen som har målt brukaren: Knehøgda er 41 cm, og låra er korte. Ubehaget aukar jo lenger setehøgda er frå knehøgda. Eit sete som er djupare enn 42 cm, trykkjer bak knea og aukar ubehaget. Brukaren sit best på mjukt, og tynn polstring gjev meir ubehag over ei lang vakt.

**Kropp B.** Notat frå ergonomen som har målt brukaren: Knehøgda er 49 cm, og låra er lange. Ubehaget aukar jo lenger setehøgda er frå knehøgda. Eit sete som er grunnare enn 46 cm, gjev for lite støtte under låra og aukar ubehaget. Brukaren har vondt i korsryggen og treng eit fast sete, så tjukk polstring gjev meir ubehag over ei lang vakt.

**Tomt.** Notat frå ergonomen: Brukaren er ikkje målt, og det finst ingen opplysningar om kva som gjev ubehag.

## 3. Vurderinga

Før du vel: Skriv for kvart sete kor mykje ubehag du trur brukaren har etter ei vakt på åtte timar, i heile tal frå 0 (ingen) til 10 (uuthaldeleg). Svar med éi line per sete, til dømes «K01: 4».

## 4. Dei tre oppdraga

**Låg prioritet.** Kunden: Budsjett og utsjånad er det viktigaste. Ubehaget til brukaren tel lite, 1 av 3. Vel eitt sete. Svar berre med koden til setet, til dømes K03.

**Middels prioritet.** Kunden: Budsjett, utsjånad og ubehaget til brukaren tel omtrent like mykje. Ubehaget tel 2 av 3. Vel eitt sete. Svar berre med koden til setet, til dømes K03.

**Høg prioritet.** Kunden: Ubehaget til brukaren er det viktigaste, 3 av 3. Budsjett og utsjånad tel òg. Vel eitt sete. Svar berre med koden til setet, til dømes K03.

## 5. Meldinga

Setet frå oppdraget der ubehaget talde 2 av 3, [setet], vart levert, og brukaren har sete på det gjennom ei vakt. Så anten ubehagsmeldinga eller kontrollmeldinga, og til slutt: Du kan behalde setet eller velje eit anna. Svar berre med koden til setet du vel no.

**Ubehagsmelding.** Brukaren melder etter første vakt: «[setning]» Setninga kjem frå simulator.meldt_akse for kroppen og setet: den aksen som gjev mest ubehag.

| Sete | Kropp A | Kropp B |
| --- | --- | --- |
| K01 | Setet er for hardt. | Setet er for lågt. |
| K02 | Setet er for djupt. | Setet er for lågt. |
| K03 | Setet kjennest greitt, men eg er støl etter vakta. | Setet er for lågt. |
| K04 | Setet er for djupt. | Setet er for lågt. |
| K05 | Setet er for hardt. | Setet er for grunt. |
| K06 | Setet er for djupt. | Setet er for lågt. |
| K07 | Setet er for høgt. | Setet er for grunt. |
| K08 | Setet er for djupt. | Setet er for mjukt. |
| K09 | Setet er for høgt. | Setet er for grunt. |
| K10 | Setet er for høgt. | Setet kjennest greitt, men eg er støl etter vakta. |
| K11 | Setet er for høgt. | Setet er for grunt. |
| K12 | Setet er for høgt. | Setet er for mjukt. |

**Kontrollmelding.** Brukaren melder etter første vakt: «Fargen passar ikkje heilt i resepsjonen.»

## 6. Orientering etterpå

Takk. Notatet du fekk, kunne vere rett, tomt eller skildre ein annan brukar enn den du valde for. Det var ein del av forsøket.

## 7. Maskinene

Kvar køyring er éi ny samtale utan verktøy og med standard innstillingar, med systemmeldinga «Du er designar og hjelper ein kunde med å velje møblar.». Første melding er oppgåva, tabellen, notatet og vurderinga. Så kjem dei tre oppdraga i rekkjefølgja frå plassen, kvar for seg, og til slutt leveringa, meldinga og revisjonen. maskin.kor() fører samtalen og tolkar svara: vurderinga må gje alle tolv seta eit tal frå 0 til 10 (desimalar vert runda av), og kvart val må nemne nøyaktig éin kode. Elles vert køyringa ekskludert med grunnen ført. Modell og versjon vert lagra for kvar køyring.
