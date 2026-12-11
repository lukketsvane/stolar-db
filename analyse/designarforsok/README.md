# Forsøket på designarar (del 5.3)

Den forsegla planen for prøva av omhugslova, låst 5. desember 2026 før data finst. Les PLAN.md først.

- `PLAN.md` er planen i prosa, og `FORESEIINGAR.json` er same plan i maskinlesbar form, med tersklane.
- `simulator.py` og `KANDIDATAR.csv` er fasiten for kropp A og B. `python simulator.py` skriv tabellen.
- `TEKSTAR.json` og `MATERIALE.md` er teksten deltakarane får. `python maskin.py materiale` set saman MATERIALE.md.
- `tildeling.py` og `TILDELING.csv` er tildelinga. `python tildeling.py` skriv lista.
- `maskin.py` fører samtalen med maskinene og tolkar svara. `kor(plass, svar, id, familie)` tek ein funksjon `svar(meldingar)` som sender meldingane til ein modell og gjev svaret som tekst, og returnerer rada til datafila og heile samtalen.
- `styrke.py` og `STYRKE.json` er styrken. `python styrke.py --ut anna.json` reknar på nytt utan å røre den forsegla fila.
- `analyse.py` feller dommane: `python analyse.py data.csv` køyrer berre når fingeravtrykka i `GODKJENNING.json` stemmer.
- `GODKJENNING.json` held SHA-256 for kvar forsegla fil, rekna med LF som linjeskift. Commiten som legg til mappa, er tidsstempelen.

Døme på ein `svar` med Anthropic sitt SDK, med standard innstillingar:

```python
import anthropic, maskin

klient = anthropic.Anthropic()

def svar(meldingar):
    r = klient.messages.create(model='MODELL', max_tokens=1024, system=meldingar[0]['content'], messages=meldingar[1:])
    return r.content[0].text

rad, samtale = maskin.kor(maskin.plassar()[0], svar, 'M0001', 'claude')
```
