"""S01-25 | Uzgodnienie hurtowni z systemem źródłowym: przychód i liczba zapisów (NFR-02).

Użycie (z katalogu głównego repozytorium, po uruchom_przeplyw.py):
    python src/etl/uzgodnij_ze_zrodlem.py --wejscie data/sample/system_zapisow
    python src/etl/uzgodnij_ze_zrodlem.py --raport uzgodnienie.md      # dane z generatora

Wartości źródłowe są liczone w Pythonie wprost z plików CSV, z pominięciem staging i SQL-a hurtowni,
i porównywane z mart.fact_zapisy, czyli z tabelą, którą czyta Power BI. Dzięki temu błąd ładowania
lub transformacji nie może potwierdzić sam siebie.

  * miary: przychód netto (wpłaty minus zwroty), liczba zapisów, liczba opłaconych zapisów,
  * zakresy: ogółem, miesiąc zapisu, kurs – podział wykrywa błędy, które w sumie się znoszą,
  * tolerancja: różnica do 0,1% wartości źródłowej,
  * każdy rozbieżny zapis jest wymieniany z kodem, nawet gdy suma mieści się w tolerancji.

Wyniki trafiają do meta.uzgodnienie_zrodla (podgląd: SELECT * FROM meta.v_ostatnie_uzgodnienie).
Kod wyjścia: 0 = w tolerancji, 1 = przekroczona tolerancja, 2 = nie można odczytać źródła lub hurtowni.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.psql import REPO_ROOT, PsqlError, literal, psql, wartosc  # noqa: E402

DOMYSLNE_WEJSCIE = REPO_ROOT / "data" / "generated" / "system_zapisow"
TOLERANCJA = Decimal("0.1")   # procent (NFR-02)
MIARY = {"przychod_netto": "Przychód netto [zł]", "liczba_zapisow": "Liczba zapisów",
         "liczba_oplaconych": "Liczba opłaconych zapisów"}
ZAKRESY = {"ogolem": "Ogółem", "miesiac": "Według miesiąca zapisu", "kurs": "Według kursu"}
POWTORZONY = " #"         # drugi wiersz tego samego zapisu w hurtowni: „ZAP-000001 #2”
LIMIT_LISTY = 50              # tyle rozbieżnych zapisów wypisuje raport; komplet jest w meta


class Zapis(NamedTuple):
    przychod: Decimal
    oplacony: bool
    miesiac: str
    kurs: str


class Pozycja(NamedTuple):
    zakres: str
    klucz: str
    miara: str
    zrodlo: "Decimal | None"
    hurtownia: "Decimal | None"
    roznica: Decimal
    procent: "Decimal | None"
    wynik: str


def _csv(sciezka: Path) -> list[dict[str, str]]:
    with sciezka.open(encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in w.items()} for w in csv.DictReader(f)]


def czytaj_zrodlo(katalog: Path) -> dict[str, Zapis]:
    kurs_edycji = {e["kod_edycji"]: e["kod_kursu"] for e in _csv(katalog / "edycje.csv")}
    zwroty: dict[str, Decimal] = defaultdict(Decimal)
    for z in _csv(katalog / "zwroty.csv"):
        zwroty[z["kod_zapisu"]] += Decimal(z["kwota_zwrotu"])
    wynik = {}
    for z in _csv(katalog / "zapisy.csv"):
        kod, oplacony = z["kod_zapisu"], bool(z["data_platnosci"])
        if kod in wynik:
            raise ValueError(f"zapisy.csv: powtórzony kod_zapisu {kod}")
        przychod = Decimal(z["kwota_netto"]) - zwroty[kod] if oplacony else Decimal(0)
        wynik[kod] = Zapis(przychod, oplacony, z["data_zapisu"][:7], kurs_edycji[z["kod_edycji"]])
    if not wynik:
        raise ValueError("zapisy.csv: brak danych")
    return wynik


def czytaj_hurtownie() -> dict[str, Zapis]:
    # LEFT JOIN: zapis z błędnym kluczem wymiaru ma zostać wykazany, a nie zniknąć z porównania
    wiersze = psql("SELECT f.kod_zapisu, f.przychod_netto, f.czy_oplacony, coalesce(d.rok_miesiac, 'brak'), "
                   "coalesce(k.kod_kursu, 'brak') FROM mart.fact_zapisy f "
                   "LEFT JOIN mart.dim_data d USING (id_daty) LEFT JOIN mart.dim_kurs k USING (id_kursu)")
    wynik: dict[str, Zapis] = {}
    ile: dict[str, int] = defaultdict(int)
    for kod, p, o, m, k in (w.split("|") for w in wiersze.splitlines()):
        ile[kod] += 1   # powtórzony wiersz zostaje w sumach (raport też go liczy) i na liście rozbieżności
        wynik[kod if ile[kod] == 1 else f"{kod}{POWTORZONY}{ile[kod]}"] = Zapis(Decimal(p), o == "t", m, k)
    return wynik


def agreguj(zapisy: dict[str, Zapis]) -> dict[tuple[str, str, str], Decimal]:
    sumy: dict[tuple[str, str, str], Decimal] = defaultdict(Decimal)
    for z in zapisy.values():
        for zakres, klucz in (("ogolem", "razem"), ("miesiac", z.miesiac), ("kurs", z.kurs)):
            sumy[zakres, klucz, "przychod_netto"] += z.przychod
            sumy[zakres, klucz, "liczba_zapisow"] += 1
            sumy[zakres, klucz, "liczba_oplaconych"] += z.oplacony
    return sumy


def procent(zrodlo: Decimal, hurtownia: Decimal) -> "Decimal | None":
    if zrodlo == hurtownia:
        return Decimal(0)
    return abs(hurtownia - zrodlo) / abs(zrodlo) * 100 if zrodlo else None


def porownaj(zrodlo: dict[str, Zapis], hurtownia: dict[str, Zapis], tolerancja: Decimal = TOLERANCJA) -> list[Pozycja]:
    a, b = agreguj(zrodlo), agreguj(hurtownia)
    porzadek = {z: i for i, z in enumerate(ZAKRESY)}
    pozycje = []
    for klucz in sorted(a.keys() | b.keys(), key=lambda k: (porzadek[k[0]], k[1], list(MIARY).index(k[2]))):
        s, h = a.get(klucz, Decimal(0)), b.get(klucz, Decimal(0))
        p = procent(s, h)
        pozycje.append(Pozycja(*klucz, s, h, h - s, p, "OK" if p is not None and p <= tolerancja else "BLAD"))

    for kod in sorted(zrodlo.keys() | hurtownia.keys()):
        s, h = zrodlo.get(kod), hurtownia.get(kod)
        if s == h:
            continue
        ps, ph = (s.przychod if s else None), (h.przychod if h else None)
        pozycje.append(Pozycja("zapis", kod, "przychod_netto", ps, ph, (ph or Decimal(0)) - (ps or Decimal(0)),
                               procent(ps or Decimal(0), ph or Decimal(0)), "UWAGA"))
    return pozycje


def opis_rozbieznosci(kod: str, zrodlo: dict[str, Zapis], hurtownia: dict[str, Zapis]) -> str:
    s, h = zrodlo.get(kod), hurtownia.get(kod)
    if h is None:
        return "brak w hurtowni"
    if s is None and POWTORZONY in kod:
        return "powtórzony w hurtowni"
    if s is None:
        return "nadmiarowy w hurtowni (brak w źródle)"
    nazwy = {"przychod": "przychód", "oplacony": "opłacony", "miesiac": "miesiąc", "kurs": "kurs"}
    return "; ".join(f"{nazwy[p]}: {_tekst(getattr(s, p))} → {_tekst(getattr(h, p))}"
                     for p in Zapis._fields if getattr(s, p) != getattr(h, p))


def _tekst(v) -> str:
    return {True: "tak", False: "nie"}[v] if isinstance(v, bool) else str(v)


def zapisz(katalog: str, tolerancja: Decimal, pozycje: list[Pozycja]) -> int:
    id_u = int(wartosc("SELECT nextval('meta.seq_uzgodnienie')"))

    def sql(v) -> str:
        return "NULL" if v is None else (literal(v) if isinstance(v, str) else f"{v:.4f}")
    wiersze = ",\n".join(f"({id_u}, {literal(katalog)}, {tolerancja}, {', '.join(sql(v) for v in p)})" for p in pozycje)
    psql("INSERT INTO meta.uzgodnienie_zrodla (id_uzgodnienia, katalog_zrodla, tolerancja_proc, zakres, klucz, miara, "
         f"zrodlo, hurtownia, roznica, roznica_proc, wynik) VALUES {wiersze}", jedna_transakcja=True)
    return id_u


def _kwota(v: "Decimal | None", miara: str) -> str:
    if v is None:
        return "—"
    return f"{v:,.2f}".replace(",", " ") if miara == "przychod_netto" else f"{v:.0f}"


def _proc(v: "Decimal | None") -> str:
    return "—" if v is None else f"{v:.4f}%"


def raport_md(id_u: int, katalog: str, tolerancja: Decimal, pozycje: list[Pozycja], opisy: dict[str, str]) -> str:
    bledy = sum(p.wynik == "BLAD" for p in pozycje)
    linie = [f"# Uzgodnienie hurtowni z systemem źródłowym (#{id_u})", "",
             f"- **Data:** {datetime.now():%Y-%m-%d %H:%M}", f"- **Źródło:** `{katalog}` (pliki CSV)",
             "- **Hurtownia:** `mart.fact_zapisy`", f"- **Tolerancja:** {tolerancja}% wartości źródłowej (NFR-02)",
             f"- **Wynik:** {'❌ NIEZGODNE – przekroczenia tolerancji: ' + str(bledy) if bledy else '✅ ZGODNE'}",
             f"- **Rozbieżne zapisy:** {len(opisy)}"]
    for zakres, tytul in ZAKRESY.items():
        linie += ["", f"## {tytul}", "", "| Klucz | Miara | Źródło | Hurtownia | Różnica | Różnica % | Wynik |",
                  "|---|---|---:|---:|---:|---:|:---:|"]
        linie += [f"| {p.klucz} | {MIARY[p.miara]} | {_kwota(p.zrodlo, p.miara)} | {_kwota(p.hurtownia, p.miara)} | "
                  f"{_kwota(p.roznica, p.miara)} | {_proc(p.procent)} | {'✅ OK' if p.wynik == 'OK' else '❌ BŁĄD'} |"
                  for p in pozycje if p.zakres == zakres]
    linie += ["", "## Rozbieżne zapisy", ""]
    if opisy:
        linie += ["| Zapis | Rozbieżność (źródło → hurtownia) |", "|---|---|"]
        linie += [f"| {k} | {o} |" for k, o in list(opisy.items())[:LIMIT_LISTY]]
        if len(opisy) > LIMIT_LISTY:
            linie += ["", f"Pokazano {LIMIT_LISTY} z {len(opisy)}. Komplet: `SELECT * FROM meta.uzgodnienie_zrodla "
                      f"WHERE id_uzgodnienia = {id_u} AND zakres = 'zapis'`."]
    else:
        linie.append("Brak – wszystkie zapisy są zgodne.")
    return "\n".join(linie) + "\n"


def uruchom(katalog: Path, raport: Path | None = None, tolerancja: Decimal = TOLERANCJA) -> int:
    try:
        zrodlo = czytaj_zrodlo(katalog)
    except (OSError, ValueError, KeyError, ArithmeticError) as e:
        print(f"Nie można odczytać źródła {katalog}: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    try:
        katalog_txt = katalog.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        katalog_txt = katalog.as_posix()
    try:
        hurtownia = czytaj_hurtownie()
        pozycje = porownaj(zrodlo, hurtownia, tolerancja)
        id_u = zapisz(katalog_txt, tolerancja, pozycje)
    except PsqlError as e:
        print(f"[BŁĄD] hurtownia: {e}", file=sys.stderr)
        return 2
    opisy = {p.klucz: opis_rozbieznosci(p.klucz, zrodlo, hurtownia) for p in pozycje if p.zakres == "zapis"}
    bledy = [p for p in pozycje if p.wynik == "BLAD"]

    print(f"Uzgodnienie #{id_u}: {katalog_txt} ↔ mart.fact_zapisy, tolerancja {tolerancja}%")
    for p in pozycje:
        if p.zakres == "ogolem" or p.wynik == "BLAD":
            print(f"  [{'OK  ' if p.wynik == 'OK' else 'BŁĄD'}] {p.zakres:<8} {p.klucz:<10} {MIARY[p.miara]}: "
                  f"źródło {_kwota(p.zrodlo, p.miara)}, hurtownia {_kwota(p.hurtownia, p.miara)}, różnica {_proc(p.procent)}")
    for kod, opis in list(opisy.items())[:LIMIT_LISTY]:
        print(f"  [UWAGA] {kod}: {opis}")
    if len(opisy) > LIMIT_LISTY:
        print(f"  … i {len(opisy) - LIMIT_LISTY} kolejnych (meta.v_ostatnie_uzgodnienie)")
    if raport:
        raport.parent.mkdir(parents=True, exist_ok=True)
        raport.write_text(raport_md(id_u, katalog_txt, tolerancja, pozycje, opisy), encoding="utf-8")
        print(f"Raport zapisano: {raport}")
    print(f"Wynik: {'NIEZGODNE' if bledy else 'ZGODNE'} – przekroczenia tolerancji: {len(bledy)}, rozbieżne zapisy: {len(opisy)}")
    return 1 if bledy else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                   help=f"katalog z plikami źródłowymi (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    p.add_argument("--raport", type=Path, help="opcjonalnie: raport uzgodnienia (Markdown)")
    a = p.parse_args()
    return uruchom(a.wejscie.resolve(), a.raport)


if __name__ == "__main__":
    sys.exit(main())
