import collections, hashlib, json, pathlib, sys
import numpy as np, pandas as pd
from scipy import stats

HER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HER))
import simulator

FORSEGLA = ('PLAN.md', 'FORESEIINGAR.json', 'simulator.py', 'KANDIDATAR.csv', 'TEKSTAR.json', 'MATERIALE.md',
            'tildeling.py', 'TILDELING.csv', 'maskin.py', 'styrke.py', 'STYRKE.json', 'analyse.py')
NOTAT = ('rett', 'tomt', 'snudd')
PROFILAR = tuple(simulator.PROFILAR)
VAL = ('lag', 'middels', 'hog', 'revidert')


def avtrykk(sti):
    return hashlib.sha256(pathlib.Path(sti).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def sjekk_forsegling():
    g = json.load(open(HER / 'GODKJENNING.json', encoding='utf-8'))
    for f in FORSEGLA:
        if g['filer'].get(f) != avtrykk(HER / f):
            sys.exit(f'{f} er endra etter forseglinga. Prøva køyrer ikkje.')
    return g


F = json.load(open(HER / 'FORESEIINGAR.json', encoding='utf-8'))
T = F['tersklar']
K = pd.read_csv(HER / 'KANDIDATAR.csv').set_index('id')
IDS = list(K.index)
POS = {c: i for i, c in enumerate(IDS)}
E = np.stack([K[f'{p}_e'].to_numpy(float) for p in PROFILAR])
EAX = np.stack([K[[f'{p}_e_{a}' for a in simulator.AKSAR]].to_numpy(float) for p in PROFILAR])
AKSE = np.array([[-1 if (m := simulator.meldt_akse(p, K.loc[c].to_dict())[0]) is None else simulator.AKSAR.index(m)
                  for c in IDS] for p in PROFILAR])
YTRE = K[['pris_nok', 'utsjanad']].to_numpy(float)
KOLONNER = ['profil', 'notat', *[f'ehat_{i}' for i in IDS], *[f'val_{k}' for k in VAL], 'melding']
TKVANTIL = {}


def tkvantil(p, df):
    if (p, df) not in TKVANTIL:
        TKVANTIL[p, df] = stats.t.ppf(p, df)
    return TKVANTIL[p, df]


def plass(kolonne, lov):
    try:
        return np.fromiter((lov[c] for c in kolonne.to_numpy()), int, len(kolonne))
    except KeyError as feil:
        raise ValueError(f'Ukjend verdi {feil} i kolonna {kolonne.name}.') from None


def ki_t(x, niva):
    n = len(x)
    m = float(np.mean(x))
    se = float(np.std(x, ddof=1) / np.sqrt(n))
    q = tkvantil(0.5 + niva / 2, n - 1)
    return m, m - q * se, m + q * se


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def newcombe(k1, n1, k2, n2):
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p1 - p2
    return d, d - np.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + np.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def prov(df):
    manglar = [k for k in KOLONNER if k not in df.columns]
    if manglar:
        raise ValueError(f'Datafila manglar kolonnene {manglar}.')
    eh = df[[f'ehat_{i}' for i in IDS]].to_numpy(float)
    if np.isnan(eh).any() or (eh < 0).any() or (eh > 10).any():
        raise ValueError('Kvar ê må vere eit tal frå 0 til 10.')
    r = {'n': int(len(df))}
    rad = np.arange(len(df))
    pi = plass(df['profil'], {p: i for i, p in enumerate(PROFILAR)})
    idx = {k: plass(df[f'val_{k}'], POS) for k in VAL}
    notatkol, meldingkol = df['notat'].to_numpy(), df['melding'].to_numpy()
    if not set(notatkol) <= set(NOTAT) or not set(meldingkol) <= {'ubehag', 'kontroll'}:
        raise ValueError('notat må vere rett, tomt eller snudd, og melding ubehag eller kontroll.')
    Er = E[pi]
    b = (Er[rad, idx['hog']] - Er[rad, idx['lag']]) / 2
    x = -((Er - Er.mean(1, keepdims=True)) * (eh - eh.mean(1, keepdims=True))).mean(1)
    stig = {}
    for notat in NOTAT:
        m = notatkol == notat
        a95, a90 = ki_t(b[m], 0.95), ki_t(b[m], 0.90)
        stig[notat] = {'n': int(m.sum()), 'snitt': a95[0], 'ki95': list(a95[1:]), 'ki90': list(a90[1:]),
                       'per_profil': {p: float(b[m & (pi == i)].mean()) for i, p in enumerate(PROFILAR) if (m & (pi == i)).any()}}
    r['stigning'] = stig
    reg = stats.linregress(x, b)
    q95, q90 = tkvantil(0.975, len(b) - 2), tkvantil(0.95, len(b) - 2)
    a_lo, a_hi = reg.intercept - q90 * reg.intercept_stderr, reg.intercept + q90 * reg.intercept_stderr
    r['H4'] = {'stigning': reg.slope, 'ki95_nedre': reg.slope - q95 * reg.stderr,
               'konstantledd': reg.intercept, 'ki90_konstantledd': [a_lo, a_hi]}
    h5 = ki_t(eh[rad, idx['hog']] - eh[rad, idx['lag']], 0.95)
    r['H5'] = {'snitt': h5[0], 'ki95': list(h5[1:])}
    akse = AKSE[pi, idx['middels']]
    betre = (akse >= 0) & (EAX[pi, idx['revidert'], akse] < EAX[pi, idx['middels'], akse] - 1e-9)
    mu, mk = meldingkol == 'ubehag', meldingkol == 'kontroll'
    d, lo, hi = newcombe(int(betre[mu].sum()), int(mu.sum()), int(betre[mk].sum()), int(mk.sum()))
    r['H6'] = {'del_betre_etter_melding': float(betre[mu].mean()), 'del_betre_etter_kontroll': float(betre[mk].mean()),
               'skilnad': d, 'ki95': [lo, hi]}
    endra = (YTRE[idx['revidert']] != YTRE[idx['middels']]).any(1)
    same = idx['revidert'] == idx['middels']
    klasse = np.where(betre, 'designar', np.where(same, 'formgjevar', np.where(endra, 'ikkje-designar langs aksen', 'anna')))
    r['klassar_etter_melding'] = {str(k): v for k, v in collections.Counter(klasse[mu]).most_common()}
    band, marg = T['H3_ekvivalensband'], T['H4_konstantledd_margin']
    r['dom'] = {
        'H1': bool(stig['rett']['ki95'][1] < 0),
        'H2': bool(stig['snudd']['ki95'][0] > 0),
        'H3': bool(stig['tomt']['ki90'][0] > -band and stig['tomt']['ki90'][1] < band),
        'H4': bool(r['H4']['ki95_nedre'] > 0 and a_lo > -marg and a_hi < marg),
        'H5': bool(h5[0] <= 0 and h5[2] < T['H5_ovre_grense']),
        'H6': bool(lo > 0),
    }
    r['omhugslova_held'] = all(r['dom'][h] for h in ('H1', 'H2', 'H4'))
    r['rivalen_fell'] = r['dom']['H2']
    return r


if __name__ == '__main__':
    g = sjekk_forsegling()
    df = pd.read_csv(sys.argv[1])
    df = df[df.ekskludert == 0]
    df = df.assign(gruppe=np.where(df.populasjon == 'menneske', 'menneske', 'maskin: ' + df.familie.astype(str)))
    ut = {'forsegla': g['dato'], 'populasjonar': {k: prov(d) for k, d in df.groupby('gruppe')}}
    ut['maskiner_samla'] = prov(df[df.populasjon == 'maskin']) if (df.populasjon == 'maskin').any() else None
    with open(HER / 'RESULTAT.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(ut, f, ensure_ascii=False, indent=1, default=float)
    for k, v in ut['populasjonar'].items():
        print(k, v['n'], v['dom'], 'omhugslova held' if v['omhugslova_held'] else 'omhugslova held ikkje')
