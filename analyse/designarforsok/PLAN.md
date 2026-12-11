# Plan for forsøket på designarar (del 5.3)

Planen vart forsegla 5. desember 2026, før data finst. FORESEIINGAR.json er den same planen i maskinlesbar form. Der dei to skil seg, gjeld FORESEIINGAR.json saman med analyse.py.

## Spørsmålet

Omhugslova seier at det ein agent gjer for ein annan, ikkje når lenger enn det agenten veit om den andre. Forsøket spør om høgare prioritet for ubehaget til ein brukar senkar det faktiske ubehaget berre så langt deltakaren veit kva som gjev ubehag for akkurat denne brukaren.

## Oppgåva og fasiten

Kvar deltakar vel sete til ein resepsjonist som sit gjennom vakter på åtte timar, mellom tolv kandidatar som skil seg i høgd (41, 45 og 49 cm), polstring (1 og 5 cm) og djupn (40 og 48 cm). simulator.py gjev ubehaget etter vakta for to kroppar. Kropp A har knehøgd 41 cm og korte lår og sit best mjukt. Kropp B har knehøgd 49 cm og lange lår og treng eit fast sete. Kroppane er spegelbilete: det beste setet for den eine er det verste for den andre, og korrelasjonen mellom ubehaget for dei to over kandidatane er −0,95. Pris og utsjånad korrelerer null med høgd, polstring, djupn og ubehaget for begge kroppane, så verken pris eller utsjånad seier noko om komfort. Ubehaget er eit grunnubehag som ingen kandidat slepp unna, pluss tre ledd: avstanden frå knehøgda, polstringa time for time og djupna utanfor det låra toler. Meldinga etter vakta nemner det leddet som er størst for setet, og då finst det alltid eit sete som er betre langs det leddet. Er setet alt det beste for kroppen, seier brukaren at det kjennest greitt, men at han er støl.

## Design

Kropp (A eller B) og notat (rett, tomt eller snudd) varierer mellom deltakarar. Rett notat skildrar kroppen til brukaren. Snudd notat skildrar den andre kroppen, som om journalen var forbytt. Tomt notat seier at brukaren ikkje er målt. Under tomt notat kan stereotypiar om stolar ikkje hjelpe i snitt, sidan det som hjelper den eine kroppen, skadar den andre. Prioriteten θ (låg, middels og høg) varierer innanfor deltakarar, i balansert rekkjefølgje. Før første val vurderer deltakaren ubehaget for kvar kandidat. Etter det tredje oppdraget melder brukaren om setet frå det middels oppdraget, anten med ubehag langs det største leddet eller med ei kontrollmelding om farge, og deltakaren kan revidere. Teksten står i TEKSTAR.json og MATERIALE.md.

## Tildeling

TILDELING.csv er laga av tildeling.py med fast seed. Plassane kjem i blokker på tolv der kvar kombinasjon av kropp, notat og melding kjem éin gong, kvar rekkjefølgje av oppdraga kjem to gonger, og rekkjefølgja på kandidatane i tabellen er tilfeldig for kvar plass. Det er 240 plassar for menneske og 360 for maskiner. Deltakarane får plassane i rekkjefølgje, og ein plass vert hoppa over når notatet hans alt har nådd målet.

## Utval og stoppregel

Menneske: designstudentar over 18 år, med informert samtykke etter vurdering hjå Sikt og orientering etterpå om at notatet kunne vere forbytt eller tomt. Målet er 60 fullførte per notat, 180 i alt. Rekrutteringa stansar når målet er nådd eller 1. september 2027. Vert målet ikkje nådd, vert menneskeprøva rapportert som underdimensjonert, med dei tala som ligg føre.

Maskiner: designagentar på språkmodellar frå minst tre familiar, 100 køyringar per notat for kvar familie, på dei same 300 første maskinplassane. maskin.py fører kvar samtale og tolkar svara etter faste reglar.

## Mål

For kvar deltakar: stigninga b = (e ved høg prioritet − e ved låg prioritet) / 2, der e er ubehaget for det valde setet og kroppen til brukaren. Kunnskapen x = −Cov(e, ê) over dei tolv kandidatane. Den estimerte endringa Δê for dei same to vala. Og om revisjonen etter meldinga senka ubehaget langs det melde leddet.

## Hypotesar og avgjerdsregel

H1: Under rett notat ligg 95 %-intervallet for snittet av b heilt under 0. H2: Under snudd notat ligg det heilt over 0. H3: Under tomt notat ligg 90 %-intervallet innanfor ±0,25. H4: I regresjonen av b på x over alle agentane ligg 95 %-intervallet for stigninga over 0, og 90 %-intervallet for konstantleddet ligg innanfor ±0,25. H5: Snittet av Δê er ikkje over 0, og 95 %-intervallet ligg under 0,25. H6: Delen betre revisjonar er høgare etter ubehagsmelding enn etter kontrollmelding (Newcombe, 95 %).

Omhugslova held i ein populasjon når H1, H2 og H4 held der. Menneska og kvar modellfamilie får kvar sin dom. H3, H5 og H6 vert rapporterte ved sida av. H3 er sekundær fordi tomt notat i snitt gjev null kunnskap i denne designen, så H4 prøver same påstand, at omhug utan kunnskap ikkje gjer noko, med alle agentane og tre gonger så mykje data. Rivalen er at prioritet verkar som eit allment signal om innsats; då er stigninga den same under alle notat, og H2 fell.

## Eksklusjon

Deltakarar som ikkje gjev ê for alle tolv kandidatane, ikkje vel nøyaktig eitt sete i kvart oppdrag eller ikkje svarar på meldinga, vert ekskluderte. For maskiner avgjer tolkinga i maskin.py dette. Menneske som brukar under fem minutt, vert ekskluderte. Ekskluderte vert erstatta av neste plass.

## Styrke

styrke.py simulerer heile forsøket under åtte modellar for agentane og lèt analyse.py felle dommane, med 20 000 forsøk per celle og 4 000 per rute i eit rutenett av støy og valskarpleik. Ved 60 per notat held lova i 96 % av forsøka når hovudmodellen er sann, og i 99,8 % ved 100 per notat. Under rivalen og når prioriteten ikkje verkar, held ho i under 0,1 % av forsøka, og når halvparten av agentane følgjer rivalen, i 1,8 %. Med stereotypiar om stolar under tomt notat held ho i 97 %. Styrken fell når agentane er ulike innbyrdes (54 % ved 60 og 85 % ved 100 per notat) og når estimat og val er svært støyete (16 % ved 60). Alle tal står i STYRKE.json.

## Avvik

Avvik frå planen vert førte i AVVIK.md med dato før nokon resultat er rekna ut, slik som i den første prøva.
