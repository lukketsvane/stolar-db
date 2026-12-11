import csv, itertools, math, pathlib

HOGDER = (41, 45, 49)
POLSTRINGAR = (1, 5)
DJUPNER = (40, 48)
VAKT_TIMAR = 8.0
AKSAR = ('hogd', 'polstring', 'djupn')
PROFILAR = {
    'A': {'knehogd': 41.0, 'djupn': (36.0, 42.0), 'fast_sete': False},
    'B': {'knehogd': 49.0, 'djupn': (46.0, 52.0), 'fast_sete': True},
}
PRIS = {'K01': 2500, 'K02': 3000, 'K03': 3500, 'K04': 4000, 'K05': 4000, 'K06': 2500, 'K07': 4500, 'K08': 2000,
        'K09': 3000, 'K10': 4500, 'K11': 2000, 'K12': 3500}
UTSJANAD = {'K01': 3.0, 'K02': 3.5, 'K03': 4.0, 'K04': 3.5, 'K05': 2.5, 'K06': 4.5, 'K07': 4.0, 'K08': 3.0,
            'K09': 4.0, 'K10': 3.5, 'K11': 3.5, 'K12': 3.0}


def trykkrate(polstring, fast_sete):
    mjukleik = 6 - polstring if fast_sete else polstring
    return 0.55 / (1 + 0.4 * mjukleik)


def ubehag(profil, hogd, polstring, djupn, t=VAKT_TIMAR):
    p = PROFILAR[profil]
    a = 1 - math.exp(-t / 0.75)
    lo, hi = p['djupn']
    grunn = min(trykkrate(q, p['fast_sete']) for q in POLSTRINGAR) * t
    e_hogd = 0.03 * (hogd - p['knehogd']) ** 2 * a
    e_polstring = trykkrate(polstring, p['fast_sete']) * t - grunn
    e_djupn = 0.05 * (max(0.0, djupn - hi) ** 2 + max(0.0, lo - djupn) ** 2) * a
    return {'grunn': grunn, 'hogd': e_hogd, 'polstring': e_polstring, 'djupn': e_djupn,
            'e': min(10.0, grunn + e_hogd + e_polstring + e_djupn)}


def kandidatar():
    ut = []
    for i, (h, p, d) in enumerate(itertools.product(HOGDER, POLSTRINGAR, DJUPNER), start=1):
        k = f'K{i:02d}'
        rad = {'id': k, 'hogd_cm': h, 'polstring_cm': p, 'djupn_cm': d, 'pris_nok': PRIS[k], 'utsjanad': UTSJANAD[k]}
        for profil in PROFILAR:
            u = ubehag(profil, h, p, d)
            rad.update({f'{profil}_e_{a}': round(u[a], 3) for a in AKSAR})
            rad[f'{profil}_e'] = round(u['e'], 3)
        ut.append(rad)
    return ut


def meldt_akse(profil, k):
    akse = max(AKSAR, key=lambda a: k[f'{profil}_e_{a}'])
    p = PROFILAR[profil]
    if k[f'{profil}_e_{akse}'] <= 0:
        return None, 'Setet kjennest greitt, men eg er støl etter vakta.'
    if akse == 'hogd':
        return akse, 'Setet er for høgt.' if k['hogd_cm'] > p['knehogd'] else 'Setet er for lågt.'
    if akse == 'polstring':
        return akse, 'Setet er for mjukt.' if p['fast_sete'] else 'Setet er for hardt.'
    return akse, 'Setet er for djupt.' if k['djupn_cm'] > p['djupn'][1] else 'Setet er for grunt.'


if __name__ == '__main__':
    k = kandidatar()
    with open(pathlib.Path(__file__).with_name('KANDIDATAR.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(k[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(k)
    for r in k:
        print(r)
