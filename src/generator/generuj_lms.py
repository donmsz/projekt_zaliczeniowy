"""S01-07b (#98) – syntetyczne zdarzenia platformy LMS (S3)."""
import argparse
import csv
import json
import random
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

if __package__:
    from .generuj_sprzedaz import DATA_ODNIESIENIA, DOMYSLNE_WYJSCIE
else:
    from generuj_sprzedaz import DATA_ODNIESIENIA, DOMYSLNE_WYJSCIE


def wczytaj(folder, nazwa):
    with (folder / f"{nazwa}.csv").open(encoding="utf-8-sig", newline="") as plik:
        yield from csv.DictReader(plik)


def wybierz_zapisy(folder):
    edycje = {e["kod_edycji"]: e for e in wczytaj(folder, "edycje")}
    osoby = {u["id_uczestnika_zrodlo"] for u in wczytaj(folder, "uczestnicy")}
    for z in wczytaj(folder, "zapisy"):
        e = edycje[z["kod_edycji"]]
        if e["kod_formatu"] not in ("ONLINE", "ELEARN") or z["status_zapisu"] != "potwierdzony":
            continue
        if z["id_uczestnika_zrodlo"] not in osoby:
            raise ValueError(f"Brak uczestnika dla {z['kod_zapisu']}")
        start = date.fromisoformat(max(e["data_rozpoczecia"], z["data_zapisu"]))
        koniec = min(DATA_ODNIESIENIA, date.fromisoformat(e["data_zakonczenia"]))
        if start <= koniec:
            yield z, start, koniec


def aktywnosc(z, start, koniec, minimum_sesji, rng):
    ukonczony = z["czy_ukonczono"] == "true"
    cel = 100 if ukonczony else rng.randint(25, 95)
    n = minimum_sesji + rng.randint(0, 3)
    dni = (koniec - start).days + 1
    if n > 24 * dni:
        raise ValueError("Za mało zapisów do uzyskania wolumenu. Użyj pełnych danych S01-07a.")
    for i in range(n):
        dzien, godzina = divmod(i * dni, n)
        godzina = 8 + godzina * 10 // n if n <= 10 * dni else godzina * 24 // n
        t = datetime.combine(start + timedelta(days=dzien), time(godzina), timezone.utc)
        minuty = rng.randint(10, 45)
        yield t, "logowanie", {}
        t += timedelta(minutes=minuty)
        yield t, "czas_nauki", {"minuty": minuty}
        postep = (i + 1) * cel // n
        modul = max(1, (postep + 19) // 20)
        yield t + timedelta(seconds=1), "postep_modulu", {"modul": modul, "postep_kursu_proc": postep}
        yield t + timedelta(seconds=2), "wynik_quizu", {"modul": modul, "wynik_proc": rng.randint(30, 100)}
        if ukonczony and i == n - 1:
            yield t + timedelta(seconds=3), "ukonczenie", {}


def generuj(katalog=DOMYSLNE_WYJSCIE, seed=42):
    zapisy = list(wybierz_zapisy(katalog / "system_zapisow"))
    if not zapisy:
        raise ValueError("Brak potwierdzonych zapisów ONLINE/ELEARN.")
    # Cztery zdarzenia na sesję. Zaokrąglenie w górę gwarantuje próg karty.
    minimum = (125_000 + len(zapisy) - 1) // len(zapisy)
    rng = random.Random(seed)
    wynik = katalog / "lms" / "zdarzenia.json"
    wynik.parent.mkdir(parents=True, exist_ok=True)
    tmp = wynik.with_suffix(".tmp")
    licznik = Counter()
    nr = 0
    with tmp.open("w", encoding="utf-8", newline="\n") as plik:
        plik.write("[\n")
        for z, start, koniec in zapisy:
            klucze = {k: z[k] for k in ("kod_zapisu", "id_uczestnika_zrodlo", "kod_edycji")}
            for czas, typ, pola in aktywnosc(z, start, koniec, minimum, rng):
                nr += 1
                rekord = {"id_zdarzenia": nr, **klucze, "czas_utc": czas.isoformat(), "typ": typ, **pola}
                if nr > 1:
                    plik.write(",\n")
                plik.write(json.dumps(rekord, separators=(",", ":")))
                licznik[typ] += 1
        plik.write("\n]\n")
    tmp.replace(wynik)
    return wynik, licznik


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--katalog", type=Path, default=DOMYSLNE_WYJSCIE)
    args = parser.parse_args()
    try:
        sciezka, liczby = generuj(args.katalog, args.seed)
    except FileNotFoundError as blad:
        parser.error(f"Brak {blad.filename}. Uruchom najpierw generuj_sprzedaz.py.")
    print(sciezka)
    for nazwa, ile in liczby.items():
        print(nazwa, ile)
    print("Razem:", sum(liczby.values()))
