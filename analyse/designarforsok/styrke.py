import sys
sys.dont_write_bytecode = True
import argparse, json, math, os, pathlib, platform, time, warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np, pandas as pd, scipy

HER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HER))
import analyse
import simulator

K, IDS, E, AKSE = analyse.K, np.array(analyse.IDS), analyse.E, analyse.AKSE
PROFILAR, NOTAT = analyse.PROFILAR, analyse.NOTAT
HYP = ('H1', 'H2', 'H3', 'H4', 'H5', 'H6')
SEED = 12
N_PER_NOTAT = (20, 30, 40, 50, 60, 80, 100, 120)
SIGMA_RUTE = (0.5, 1.0, 1.5, 2.0, 2.5)
BETA_RUTE = (0.4, 0.8, 1.2, 1.6, 2.0)
EBAR = E.mean()
HOGD, POL, DJ = (K[c].to_numpy() for c in ('hogd_cm', 'polstring_cm', 'djupn_cm'))


def z(v):
    v = np.asarray(v, float)
    return (v - v.mean()) / v.std()


ZP, ZU = z(K['pris_nok']), z(K['utsjanad'])
STEREOTYPI = np.array([0.03 * (h - 45) ** 2 + simulator.trykkrate(p, False) * simulator.VAKT_TIMAR for h, p in zip(HOGD, POL)])
ZS = z(STEREOTYPI)


def fiks():
    ut = np.full((len(PROFILAR), 12), -1)
    for pi, profil in enumerate(PROFILAR):
        pr = simulator.PROFILAR[profil]
        for i in range(12):
            if AKSE[pi, i] < 0:
                continue
            a = simulator.AKSAR[AKSE[pi, i]]
            if a == 'hogd':
                mal = (HOGD[i] - 4 if HOGD[i] > pr['knehogd'] else HOGD[i] + 4, POL[i], DJ[i])
            elif a == 'polstring':
                mal = (HOGD[i], 1 if pr['fast_sete'] else 5, DJ[i])
            else:
                mal = (HOGD[i], POL[i], 40 if DJ[i] > pr['djupn'][1] else 48)
            j = np.flatnonzero((HOGD == mal[0]) & (POL == mal[1]) & (DJ == mal[2]))
            if len(j) and j[0] != i:
                ut[pi, i] = j[0]
    return ut


FIKS = fiks()

HOVUD = dict(beta=1.2, sigma=1.0, w=(0.4, 0.8, 1.6), ulik=False, flat=0.0, rival=0.0, forkunnskap=0.0,
             respons=True, fiks=0.5, behald=0.3, kontroll_byt=0.3)
SVAK = dict(beta=0.8, sigma=2.0, w=(0.6, 0.8, 1.2), fiks=0.3, behald=0.4)
MODELLAR = {
    'omhugslova': dict(HOVUD, tekst='Hovudmodellen.'),
    'omhugslova_svak': dict(HOVUD, **SVAK, tekst='Som hovudmodellen, men β = 0,8, støy 2, w = 0,6, 0,8 og 1,2, og eitt steg etter meldinga med sannsyn 0,3 (behald 0,4).'),
    'omhugslova_ulik': dict(HOVUD, ulik=True, flat=0.2, tekst='Som hovudmodellen, men β er jamt fordelt mellom 0,4 og 2 og støyen mellom 0,5 og 2,5 for kvar agent, w er gonga med ein lognormal faktor med σ = 0,5, og ein av fem agentar ser bort frå prioriteten.'),
    'omhugslova_forkunnskap': dict(HOVUD, forkunnskap=1.0, tekst='Som hovudmodellen, men under tomt notat trur agentane på stereotypien om stolar: tjukk polstring og 45 cm er best, og djupna spelar inga rolle.'),
    'omhugslova_verst': dict(HOVUD, **SVAK, ulik=True, flat=0.2, forkunnskap=1.0, tekst='Svak, ulik og med stereotypi under tomt notat, alt på ein gong.'),
    'blanda': dict(HOVUD, rival=0.5, tekst='Halvparten av agentane følgjer hovudmodellen, halvparten rivalen.'),
    'rival': dict(HOVUD, rival=1.0, tekst='Prioritet er eit allment signal om innsats: vekta på trua er 0,4 i alle oppdrag, medan vekta på pris går frå −0,6 til 0 og 0,6 og vekta på stereotypien om komfort frå 0 til 0,6 og 1,2, under alle notat.'),
    'null': dict(HOVUD, w=(0.8, 0.8, 0.8), respons=False, tekst='Prioriteten verkar ikkje (w = 0,8 i alle oppdrag), og ubehagsmeldinga verkar som kontrollmeldinga.'),
}


def trekk(rng, u):
    u = u - u.max(1, keepdims=True)
    c = np.exp(u).cumsum(1)
    return (c < rng.random(len(u))[:, None] * c[:, -1:]).sum(1)


def balansert(rng, verdiar, n):
    return rng.permutation(np.resize(np.array(verdiar), n))


def lag_data(rng, m, n_per):
    n = 3 * n_per
    notat = np.repeat(np.array(NOTAT), n_per)
    pi = np.concatenate([balansert(rng, np.arange(len(PROFILAR)), n_per) for _ in NOTAT])
    melding = np.empty(n, dtype=object)
    for t in NOTAT:
        for p in range(len(PROFILAR)):
            blokk = np.flatnonzero((notat == t) & (pi == p))
            melding[blokk] = balansert(rng, ['ubehag', 'kontroll'], len(blokk))
    rival = rng.random(n) < m['rival']
    flat = rng.random(n) < m['flat']
    if m['ulik']:
        beta, sigma, faktor = rng.uniform(0.4, 2.0, n), rng.uniform(0.5, 2.5, n), rng.lognormal(0.0, 0.5, n)
    else:
        beta, sigma, faktor = np.full(n, m['beta']), np.full(n, m['sigma']), np.ones(n)
    w = np.where(flat[:, None], 0.8, np.array(m['w'])[None, :]) * faktor[:, None]
    w = np.where(rival[:, None], 0.4, w)
    pris = np.where(rival[:, None], np.array((-0.6, 0.0, 0.6))[None, :], -0.6)
    stereo = np.where(rival[:, None], np.array((0.0, 0.6, 1.2))[None, :], 0.0)
    tomt = EBAR + m['forkunnskap'] * (STEREOTYPI - STEREOTYPI.mean())
    tru = np.where((notat == 'rett')[:, None], E[pi], np.where((notat == 'snudd')[:, None], E[1 - pi], tomt[None, :]))
    tru = tru + rng.normal(size=(n, 12)) * sigma[:, None]
    ehat = np.clip(np.rint(tru), 0, 10)
    nytte = [beta[:, None] * (-w[:, t, None] * tru + pris[:, t, None] * ZP + 0.6 * ZU - stereo[:, t, None] * ZS)
             for t in range(3)]
    lag, mid, hog = (trekk(rng, u) for u in nytte)
    u = rng.random(n)
    nytte[1][np.arange(n), mid] = -np.inf
    annan = trekk(rng, nytte[1])
    rev = mid.copy()
    ub = melding == 'ubehag'
    fk = FIKS[pi, mid]
    if m['respons']:
        f = ub & (u < m['fiks']) & (fk >= 0)
        rev[f] = fk[f]
        byt = (ub & (u >= m['fiks'] + m['behald'])) | (~ub & (u < m['kontroll_byt']))
    else:
        byt = u < m['kontroll_byt']
    rev[byt] = annan[byt]
    return pd.DataFrame({'profil': np.array(PROFILAR)[pi], 'notat': notat,
                         **{f'ehat_{i}': ehat[:, j] for j, i in enumerate(IDS)},
                         'val_lag': IDS[lag], 'val_middels': IDS[mid], 'val_hog': IDS[hog],
                         'melding': melding, 'val_revidert': IDS[rev]})


def kjor_bit(oppgave):
    namn, n_per, sigma, beta, bit, reps = oppgave
    warnings.simplefilter('ignore')
    m = dict(MODELLAR[namn])
    if sigma is not None:
        m.update(sigma=sigma, beta=beta)
    rng = np.random.default_rng(np.random.SeedSequence(
        [SEED, list(MODELLAR).index(namn), n_per, int(round(10 * (sigma or 0))), int(round(10 * (beta or 0))), bit]))
    tel = dict.fromkeys(HYP + ('omhugslova_held',), 0)
    sum_ = dict.fromkeys(NOTAT + ('H4_stigning', 'H5_snitt', 'H6_skilnad'), 0.0)
    feil = 0
    for _ in range(reps):
        try:
            r = analyse.prov(lag_data(rng, m, n_per))
        except Exception:
            feil += 1
            continue
        for h in HYP:
            tel[h] += r['dom'][h]
        tel['omhugslova_held'] += r['omhugslova_held']
        for t in NOTAT:
            sum_[t] += r['stigning'][t]['snitt']
        sum_['H4_stigning'] += r['H4']['stigning']
        sum_['H5_snitt'] += r['H5']['snitt']
        sum_['H6_skilnad'] += r['H6']['skilnad']
    return oppgave, tel, sum_, feil


def samla(svar, bitar):
    ok = sum(o[-1] - svar[o][2] for o in bitar)
    tel = {k: sum(svar[o][0][k] for o in bitar) for k in svar[bitar[0]][0]}
    sum_ = {k: math.fsum(svar[o][1][k] for o in bitar) for k in svar[bitar[0]][1]}
    return {**{k: round(v / ok, 4) for k, v in tel.items()},
            'snitt_b': {t: round(sum_[t] / ok, 3) for t in NOTAT},
            'snitt_H4_stigning': round(sum_['H4_stigning'] / ok, 3), 'snitt_H5': round(sum_['H5_snitt'] / ok, 3),
            'snitt_H6_skilnad': round(sum_['H6_skilnad'] / ok, 3), 'feil': sum(o[-1] for o in bitar) - ok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reps', type=int, default=20000)
    ap.add_argument('--reps_rute', type=int, default=4000)
    ap.add_argument('--bit', type=int, default=250)
    ap.add_argument('--arbeidarar', type=int, default=min(61, os.cpu_count() or 1))
    ap.add_argument('--ut', default=str(HER / 'STYRKE.json'))
    ap.add_argument('--logg', default=None)
    a = ap.parse_args()
    logg = open(a.logg, 'a', encoding='utf-8') if a.logg else None

    def skriv(s):
        print(s, flush=True)
        if logg:
            logg.write(s + '\n')
            logg.flush()

    oppg = [(namn, n, None, None, b, min(a.bit, a.reps - b * a.bit)) for namn in MODELLAR for n in N_PER_NOTAT
            for b in range(math.ceil(a.reps / a.bit))]
    oppg += [('omhugslova', 60, s, be, b, min(a.bit, a.reps_rute - b * a.bit)) for s in SIGMA_RUTE for be in BETA_RUTE
             for b in range(math.ceil(a.reps_rute / a.bit))]
    oppg.sort(key=lambda o: -o[1])
    skriv(f'{len(oppg)} bitar, {a.reps} forsøk per celle og {a.reps_rute} per rute, {a.arbeidarar} arbeidarar')
    t0, svar = time.time(), {}
    with ProcessPoolExecutor(a.arbeidarar) as ex:
        for i, f in enumerate(as_completed([ex.submit(kjor_bit, o) for o in oppg]), 1):
            o, tel, sum_, feil = f.result()
            svar[o] = (tel, sum_, feil)
            if i % max(1, len(oppg) // 50) == 0 or i == len(oppg):
                dt = time.time() - t0
                skriv(f'{i}/{len(oppg)} bitar, {dt / 60:.1f} min, att om lag {dt / i * (len(oppg) - i) / 60:.1f} min')
    res = {namn: {str(n): samla(svar, sorted(o for o in svar if o[0] == namn and o[1] == n and o[2] is None))
                  for n in N_PER_NOTAT} for namn in MODELLAR}
    rute = {f'sigma={s}, beta={be}': samla(svar, sorted(o for o in svar if o[2] == s and o[3] == be))
            for s in SIGMA_RUTE for be in BETA_RUTE}
    ut = {
        'metode': ('Kvart simulert forsøk lagar ei datafil i same format som det verkelege forsøket, og prov() i analyse.py '
                   'feller dommane på henne, slik at styrken gjeld for den forsegla koden og ikkje for ei avskrift av han. '
                   'Halvparten av agentane i kvart notat har kropp A, halvparten kropp B, og meldingane er fordelte 1:1 innanfor '
                   'kvar kropp og kvart notat. Agentane trur at ubehaget er e for sin eigen kropp under rett notat, e for den andre '
                   'kroppen under snudd og ē under tomt, med normalfordelt støy på kvar kandidat. Vurderinga ê er trua runda av til '
                   'heile tal og avgrensa til 0 og 10. Agentane vel etter ein eksponentiell valmodell med nytte '
                   'U = −w·tru − 0,6·z(pris) + 0,6·z(utsjånad) og sannsyn proporsjonalt med exp(β·U). I hovudmodellen er β = 1,2, '
                   'støyen har standardavvik 1, og w er 0,4, 0,8 og 1,6 for låg, middels og høg prioritet. Etter ubehagsmeldinga '
                   'flyttar agenten setet eitt steg i den retninga meldinga seier med sannsyn 0,5, held på setet med sannsyn 0,3 og vel '
                   'eit anna sete etter eiga nytte ved middels prioritet med sannsyn 0,2. Etter kontrollmeldinga vel agenten eit anna '
                   'sete med sannsyn 0,3. Rutenettet gjev styrken ved 60 per notat i hovudmodellen når støy og β varierer.'),
        'modellar': {k: v['tekst'] for k, v in MODELLAR.items()},
        'seed': SEED,
        'forsok_per_celle': a.reps,
        'forsok_per_rute': a.reps_rute,
        'monte_carlo_feil': f'Standardfeilen for ein del p er sqrt(p(1 − p)/n), høgst {0.5 / math.sqrt(a.reps):.4f} per celle og {0.5 / math.sqrt(a.reps_rute):.4f} per rute.',
        'n_per_notat': list(N_PER_NOTAT),
        'resultat': res,
        'rutenett_60_per_notat': rute,
        'samandrag_60_per_notat': {
            'styrke': {h: res['omhugslova']['60'][h] for h in HYP + ('omhugslova_held',)},
            'lova_held_under_andre_modellar': {k: res[k]['60']['omhugslova_held'] for k in MODELLAR if k != 'omhugslova'},
            'rivalen_fell_feilaktig': res['rival']['60']['H2'],
            'venta_b': res['omhugslova']['60']['snitt_b'],
        },
        'versjonar': {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__,
                      'scipy': scipy.__version__},
    }
    with open(a.ut, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(ut, f, ensure_ascii=False, indent=1)
        f.write('\n')
    skriv(f'Ferdig på {(time.time() - t0) / 60:.1f} min. Skreiv {a.ut}')
    skriv(json.dumps(ut['samandrag_60_per_notat'], ensure_ascii=False))


if __name__ == '__main__':
    main()
