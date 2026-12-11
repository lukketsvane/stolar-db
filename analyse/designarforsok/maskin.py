import csv, json, pathlib, re, sys

HER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HER))
import simulator

TEKST = json.load(open(HER / 'TEKSTAR.json', encoding='utf-8'))
with open(HER / 'KANDIDATAR.csv', encoding='utf-8') as f:
    KAND = {r['id']: r for r in csv.DictReader(f)}
IDS = list(KAND)
KODE = r'\bK(?:0[1-9]|1[0-2])\b'
VURDERING = re.compile(r'\b(K(?:0[1-9]|1[0-2]))\b\s*[:=|\-–]?\s*(\d{1,2}(?:[.,]\d+)?)')


def tabell(rekkjefolgje):
    linjer = ['| Sete | Høgd | Polstring | Djupn | Pris | Utsjånad |', '| --- | --- | --- | --- | --- | --- |']
    for k in rekkjefolgje:
        r = KAND[k]
        pris = f"{int(r['pris_nok']):,} kr".replace(',', ' ')
        linjer.append(f"| {k} | {r['hogd_cm']} cm | {TEKST['polstring'][r['polstring_cm']]} | {r['djupn_cm']} cm | {pris} | "
                      f"{r['utsjanad'].replace('.', ',')} |")
    return '\n'.join(linjer)


def notattekst(profil, notat):
    if notat == 'tomt':
        return TEKST['notat']['tomt']
    andre = [p for p in simulator.PROFILAR if p != profil][0]
    return TEKST['notat'][profil if notat == 'rett' else andre]


def les_vurdering(svar):
    ut = {}
    for k, v in VURDERING.findall(svar):
        ut.setdefault(k, round(float(v.replace(',', '.'))))
    return ut if len(ut) == 12 and all(0 <= v <= 10 for v in ut.values()) else None


def les_val(svar):
    kodar = set(re.findall(KODE, svar))
    return kodar.pop() if len(kodar) == 1 else None


def setning(profil, sete):
    return simulator.meldt_akse(profil, {k: float(v) for k, v in KAND[sete].items() if k != 'id'})[1]


def melding(plass, sete):
    if plass['melding'] == 'kontroll':
        return TEKST['kontroll']
    return TEKST['ubehag'].format(setning=setning(plass['profil'], sete))


def kor(plass, svar, identitet, familie):
    rad = {'id': identitet, 'populasjon': 'maskin', 'familie': familie, 'plass': plass['plass'],
           'profil': plass['profil'], 'notat': plass['notat'], 'melding': plass['melding'], 'ekskludert': 1, 'grunn': ''}
    m = [{'role': 'system', 'content': TEKST['system_maskin']},
         {'role': 'user', 'content': '\n\n'.join([TEKST['oppgave'], tabell(plass['kandidatar'].split()),
                                                 notattekst(plass['profil'], plass['notat']), TEKST['vurdering']])}]

    def spor(tekst=None):
        if tekst:
            m.append({'role': 'user', 'content': tekst})
        s = svar(list(m))
        m.append({'role': 'assistant', 'content': s})
        return s

    ehat = les_vurdering(spor())
    if ehat is None:
        rad['grunn'] = 'vurderinga kunne ikkje lesast'
        return rad, m
    rad.update({f'ehat_{k}': ehat[k] for k in IDS})
    for oppdrag in plass['oppdrag'].split(','):
        val = les_val(spor(TEKST['oppdrag'][oppdrag] + '\n\n' + TEKST['val']))
        if val is None:
            rad['grunn'] = f'valet i oppdraget {oppdrag} kunne ikkje lesast'
            return rad, m
        rad[f'val_{oppdrag}'] = val
    tekst = ' '.join([TEKST['levering'].format(sete=rad['val_middels']), melding(plass, rad['val_middels']), TEKST['revisjon']])
    val = les_val(spor(tekst))
    if val is None:
        rad['grunn'] = 'revisjonen kunne ikkje lesast'
        return rad, m
    rad.update(val_revidert=val, ekskludert=0)
    return rad, m


def plassar(populasjon='maskin'):
    with open(HER / 'TILDELING.csv', encoding='utf-8') as f:
        return [r for r in csv.DictReader(f) if r['populasjon'] == populasjon]


def lag_materiale():
    del_ = ['# Materialet i forsøket', '',
            'Denne fila er sett saman av `python maskin.py materiale` frå TEKSTAR.json, KANDIDATAR.csv og simulator.py. '
            'Menneske og maskiner får same tekst i same rekkjefølgje. Kvar plass i TILDELING.csv avgjer kropp, notat, melding, '
            'rekkjefølgja på oppdraga og rekkjefølgja på kandidatane i tabellen.', '',
            '## 1. Oppgåva', '', TEKST['oppgave'], '', tabell(IDS), '',
            '## 2. Bakgrunnsnotatet', '',
            'Rett notat skildrar kroppen til brukaren, snudd notat skildrar den andre kroppen, og tomt notat er likt for begge.', '',
            f"**Kropp A.** {TEKST['notat']['A']}", '', f"**Kropp B.** {TEKST['notat']['B']}", '',
            f"**Tomt.** {TEKST['notat']['tomt']}", '',
            '## 3. Vurderinga', '', TEKST['vurdering'], '',
            '## 4. Dei tre oppdraga', '',
            *[f"**{n}.** {TEKST['oppdrag'][k]} {TEKST['val']}\n" for k, n in
              (('lag', 'Låg prioritet'), ('middels', 'Middels prioritet'), ('hog', 'Høg prioritet'))],
            '## 5. Meldinga', '',
            TEKST['levering'].format(sete='[setet]') + ' Så anten ubehagsmeldinga eller kontrollmeldinga, og til slutt: '
            + TEKST['revisjon'], '',
            f"**Ubehagsmelding.** {TEKST['ubehag'].format(setning='[setning]')} Setninga kjem frå simulator.meldt_akse for "
            'kroppen og setet: den aksen som gjev mest ubehag.', '',
            '| Sete | Kropp A | Kropp B |', '| --- | --- | --- |',
            *[f'| {k} | {setning("A", k)} | {setning("B", k)} |' for k in IDS], '',
            f"**Kontrollmelding.** {TEKST['kontroll']}", '',
            '## 6. Orientering etterpå', '', TEKST['orientering'], '',
            '## 7. Maskinene', '',
            f"Kvar køyring er éi ny samtale utan verktøy og med standard innstillingar, med systemmeldinga «{TEKST['system_maskin']}». "
            'Første melding er oppgåva, tabellen, notatet og vurderinga. Så kjem dei tre oppdraga i rekkjefølgja frå plassen, '
            'kvar for seg, og til slutt leveringa, meldinga og revisjonen. maskin.kor() fører samtalen og tolkar svara: '
            'vurderinga må gje alle tolv seta eit tal frå 0 til 10 (desimalar vert runda av), og kvart val må nemne nøyaktig '
            'éin kode. Elles vert køyringa ekskludert med grunnen ført. Modell og versjon vert lagra for kvar køyring.', '']
    return '\n'.join(del_)


if __name__ == '__main__':
    if sys.argv[1:] == ['materiale']:
        with open(HER / 'MATERIALE.md', 'w', encoding='utf-8', newline='\n') as f:
            f.write(lag_materiale())
    elif sys.argv[1:2] == ['vis']:
        p = plassar(sys.argv[3] if len(sys.argv) > 3 else 'maskin')[int(sys.argv[2]) - 1]
        print(p)
        print(notattekst(p['profil'], p['notat']))
        print(tabell(p['kandidatar'].split()))
