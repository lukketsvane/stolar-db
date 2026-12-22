"""Kontroller setehøgdene i API-et mot råkatalogen og den reinsa tabellen."""

import argparse
import csv
import json
from pathlib import Path


HER = Path(__file__).resolve().parent
API = HER / "api.json"
REINSA = HER.parent / "analyse" / "data" / "stolar_reinsa.csv"


def indeks(rader, felt):
    ut = {}
    for rad in rader:
        nr = rad[felt]
        if not nr or nr in ut:
            raise ValueError(f"Tomt eller gjenteke inventarnummer {nr!r} i {felt}")
        ut[nr] = rad
    return ut


def les_csv(sti, felt):
    with sti.open(encoding="utf-8-sig", newline="") as fil:
        return indeks(csv.DictReader(fil), felt)


def sjekk(stolar, katalog, reinsa):
    """Finn avviste råmål. Stopp ved ukjende postar eller motstridande tal."""
    api = indeks(stolar, "id")
    if not api.keys() == katalog.keys() == reinsa.keys():
        raise ValueError("Inventarnummera i API-et og dei to tabellane samsvarar ikkje")

    avviste = []
    for nr, stol in api.items():
        rad = reinsa[nr]
        if rad["sete_ok"] not in {"0", "1"}:
            raise ValueError(f"Ukjent verdi for sete_ok ved {nr}")
        raa = katalog[nr]["Setehøgde (cm)"]
        if not raa:
            if "seat_height_cm" in stol:
                raise ValueError(f"{nr} har setehøgd i API-et utan mål i råkatalogen")
            continue
        maal = float(raa)
        if rad["sete_ok"] == "1":
            if stol.get("seat_height_cm") != maal or float(rad["sete"]) != maal:
                raise ValueError(f"Godkjend setehøgd manglar eller har ulik verdi for {nr}")
        elif "seat_height_cm" in stol:
            if stol["seat_height_cm"] != maal:
                raise ValueError(f"Setehøgda for {nr} samsvarar ikkje med råkatalogen")
            avviste.append(stol)
    return avviste


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skriv", action="store_true", help="Ta avviste råmål ut av api.json")
    args = parser.parse_args()
    data = json.loads(API.read_text(encoding="utf-8"))
    stolar = data["chairs"]
    avviste = sjekk(stolar, les_csv(HER / "STOLAR.csv", "Objekt-ID"), les_csv(REINSA, "id"))
    if avviste:
        if not args.skriv:
            raise SystemExit(f"API-et har {len(avviste)} avviste setehøgder. Køyr med --skriv for å ta dei ut.")
        for stol in avviste:
            del stol["seat_height_cm"]
        API.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Tok ut {len(avviste)} avviste setehøgder.")
    tal = sum("seat_height_cm" in stol for stol in stolar)
    print(f"{len(stolar)} postar, {tal} godkjende setehøgder i API-et.")


if __name__ == "__main__":
    main()
