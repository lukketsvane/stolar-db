import collections, glob, json, os, re, subprocess

HER = os.path.dirname(os.path.abspath(__file__))
ROT = os.path.dirname(HER)
UTFALL = ("HELDT", "SLO FEIL", "UGYLDIG", "UTSETT")

UTANFOR = """## Prøvd utanfor repoet

Desse står ikkje i nokon commit og har difor ikkje tidsstempel. Etter 7.174 står dei her til dei anten er forsegla eller strokne som tap.

| Kva | Kvar | Utfall |
|---|---|---|
| F5: stål som negativ attraktor for trestolar etter 1925 | Studie D i manuskriptet «Kva held stolen på plass?» (5.12.2026), ikkje forsegla | SLO FEIL: tre går mot stålet, ikkje bort frå det |

P5 til P9 frå tabell 6 i same manuskript er forsegla i forsegla11 (steg 1). Samlinga, innhaustingsreglane og analysekoden blir forsegla i steg 2 før nokon mål blir henta.

Designarforsøket (designarforsok) vart låst 5.12.2026 med SHA-256 for kvar fil i GODKJENNING.json, men låg berre lokalt til 11.12.2026. Det offentlege tidsstempelet er commiten som la mappa til.
"""


def git(*a):
    return subprocess.run(["git", "-C", ROT] + list(a), capture_output=True, text=True, encoding="utf-8").stdout.strip()


GRUNN = os.path.join(ROT, git("rev-parse", "--git-path", "shallow"))
GRUNN = set(open(GRUNN).read().split()) if os.path.exists(GRUNN) else set()


def lagt_til(sti):
    rel = os.path.relpath(sti, ROT).replace("\\", "/")
    s = git("log", "--diff-filter=A", "--format=%ad %h %H", "--date=short", "--", rel).splitlines()
    if not s:
        return "ikkje committa"
    dato, kort, heil = s[-1].split()
    return "ukjend (grunn klone)" if heil in GRUNN else dato + " " + kort


def postar(fo):
    if isinstance(fo, dict):
        return list(fo.items())
    return [("", v) for v in fo] if isinstance(fo, list) else []


def utfall(namn, d):
    if isinstance(d, bool):
        yield namn, "HELDT" if d else "SLO FEIL"
    elif isinstance(d, str) and d in UTFALL:
        yield namn, d
    elif isinstance(d, str):
        for ledd, u in re.findall(r"(\S+) (HELDT|SLO FEIL|UGYLDIG|UTSETT)", d):
            yield (namn + " " + ledd).strip(), u
    elif isinstance(d, dict):
        alle_bool = all(isinstance(v, bool) for v in d.values())
        for k, v in d.items():
            if alle_bool or not isinstance(v, bool):
                yield from utfall((namn + " " + k).strip(), v)


def domar(o, namn=""):
    fo = postar(o.get("foreseiingar")) if isinstance(o, dict) else []
    if any(isinstance(v, dict) and "dom" in v for _, v in fo):
        for k, v in fo:
            if isinstance(v, dict) and "dom" in v:
                ledd = [v.get("id") or v.get("namn") or ("nr " + k if k.isdigit() else k)]
                ledd += [v.get(x) for x in ("nivaa", "museum", "storleik") if isinstance(v.get(x), str)]
                yield from utfall(" ".join(x for x in ledd if x), v["dom"])
    elif isinstance(o, dict) and "dom" in o:
        yield from utfall(namn, o["dom"])
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from domar(v, k if namn in ("", "modular", "resultat") else namn)
    elif isinstance(o, list):
        for v in o:
            yield from domar(v, namn)


def tittel(F, mappe):
    for k in ("prove", "hypotese", "merknad"):
        t = F.get(k)
        if isinstance(t, str) and " " in t:
            return t.split(". ")[0][:80]
    return os.path.basename(mappe)


rader, opne, tal = [], [], collections.Counter()
for f in sorted(glob.glob(os.path.join(HER, "**", "FORESEIINGAR.json"), recursive=True)):
    mappe = os.path.dirname(f)
    rel = os.path.relpath(mappe, HER).replace("\\", "/")
    F = json.load(open(f, encoding="utf-8"))
    t = tittel(F, mappe)
    kontroll = {v.get("id") for _, v in postar(F.get("foreseiingar")) if isinstance(v, dict) and "kontroll" in str(v.get("dom_knytt_til", ""))}
    res = sorted(glob.glob(os.path.join(mappe, "RESULTAT*.json")), key=lambda r: (os.path.basename(r) != "RESULTAT.json", r))
    if not res:
        opne.append("| %s | %s | %s |" % (rel, t, lagt_til(f)))
        continue
    funne = {}
    for r in res:
        ekstra = re.match(r"RESULTAT_(.+)\.json", os.path.basename(r))
        for namn, u in domar(json.load(open(r, encoding="utf-8"))):
            if ekstra and not namn:
                namn = next((n for n in funne if n.startswith(ekstra.group(1) + "_")), ekstra.group(1))
            funne[namn] = (u, lagt_til(r))
    for namn, (u, opna) in funne.items():
        if namn.split(" ")[0] in kontroll:
            namn += " (kontrollkrav)"
        else:
            tal[u] += 1
        rader.append("| %s | %s | %s | %s | %s | %s |" % (rel, t.replace("|", "\\|"), namn.replace("|", "\\|"), lagt_til(f), opna, u))

ut = ["# Forseglingar", "",
      "Alle føreseiingar i analyse/ som vart forsegla (FORESEIINGAR.json committa før opning), med utfallet frå RESULTAT-fila. "
      "Laga av analyse/forseglingar.py frå filene og git-loggen. Køyr skriptet på nytt etter kvar opning.", "",
      "Utfall over alle føreseiingar med eigen dom, kontrollkrav ikkje medrekna: " + ", ".join("%s %d" % kv for kv in tal.most_common()) + ".", "",
      "| Mappe | Prøve | Føreseiing | Forsegla | Opna | Utfall |", "|---|---|---|---|---|---|"] + rader
if opne:
    ut += ["", "## Forsegla, ikkje opna", "", "| Mappe | Prøve | Forsegla |", "|---|---|---|"] + opne
ut += ["", "Utkast som aldri vart forsegla, står i parallell/STATUS.md og protokoll/PROTOKOLL.json.", "", UTANFOR]
open(os.path.join(HER, "FORSEGLINGAR.md"), "w", encoding="utf-8", newline="\n").write("\n".join(ut))
print(ut[4])
