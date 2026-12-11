import csv, itertools, pathlib
import numpy as np

HER = pathlib.Path(__file__).resolve().parent
IDS = [f'K{i:02d}' for i in range(1, 13)]
KOMBINASJONAR = [(p, t, m) for p in ('A', 'B') for t in ('rett', 'tomt', 'snudd') for m in ('ubehag', 'kontroll')]
REKKJEFOLGJER = list(itertools.permutations(('lag', 'middels', 'hog')))
BLOKKER = {'menneske': (20, 20261205), 'maskin': (30, 20261206)}


def lag():
    rader = []
    for populasjon, (n_blokker, seed) in BLOKKER.items():
        rng = np.random.default_rng(seed)
        for blokk in range(1, n_blokker + 1):
            komb = rng.permutation(len(KOMBINASJONAR))
            rf = np.concatenate([rng.permutation(len(REKKJEFOLGJER)) for _ in range(2)])
            for j, k in enumerate(komb):
                profil, notat, melding = KOMBINASJONAR[k]
                rader.append({'populasjon': populasjon, 'plass': sum(r['populasjon'] == populasjon for r in rader) + 1,
                              'blokk': blokk, 'profil': profil, 'notat': notat, 'melding': melding,
                              'oppdrag': ','.join(REKKJEFOLGJER[rf[j]]), 'kandidatar': ' '.join(rng.permutation(IDS))})
    return rader


if __name__ == '__main__':
    rader = lag()
    with open(HER / 'TILDELING.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rader[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rader)
    print(len(rader), 'plassar')
