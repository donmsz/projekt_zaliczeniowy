"""S01-14 | Weryfikacja poprawności przepływu danych przez warstwy staging -> core -> mart.

Reguły (wynik w meta.weryfikacja_przeplywu, wartości z trzech warstw obok siebie):
  P01  liczności encji: staging = core = mart (zapisy, zamówienia, edycje, szkolenia, klienci, uczestnicy, kursy, rabaty)
       Dla kursów SCD2 porównywane są tylko wersje aktualne (S01-15).
  P02  sumy kwot co do grosza: brutto, rabat, netto, zwroty
  P03  przychód netto (wpłaty po zwrotach) przeliczony ze staging = suma w mart
  P04  podział zapisów B2B / B2C zachowany w każdej warstwie
  P05  liczba zapisów opłaconych / anulowanych / oczekujących zachowana w każdej warstwie
  P06  integralność kluczy w mart: każdy klucz faktu ma wiersz w wymiarze (mart nie ma FK)
  P07  spójność faktu szkoleń z faktem zapisów (liczba zapisów, uczestników, przychód)
  P08  RODO: brak kolumn z danymi osobowymi uczestników w core i mart
  P09  struktura: istnieją 3 warstwy, mart zawiera tabele faktów (>= 2) i wymiarów (>= 5)

Uruchomienie samodzielne (dla ostatniego ładowania):
    python src/etl/weryfikuj_przeplyw.py [--raport PLIK.md]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.psql import literal, psql, wartosc  # noqa: E402

# wiersz reguły: (kod, opis, staging, core, mart, ok)
Regula = tuple[str, str, str, str, str, bool]

NUM = "CASE WHEN pg_input_is_valid({k}, 'numeric') THEN {k}::numeric END"
OPLACONY_STG = "coalesce(z.data_platnosci, '') <> ''"
# przychód netto policzony bezpośrednio z surowych danych staging (niezależnie od transformacji)
PRZYCHOD_STG = ("SELECT (coalesce(sum(" + NUM.format(k="z.kwota_netto") + "), 0) - coalesce(sum(w.s), 0))::numeric(14,2) "
                "FROM staging.sz_zapisy z LEFT JOIN (SELECT kod_zapisu, sum(" + NUM.format(k="kwota_zwrotu") + ") s "
                "FROM staging.sz_zwroty GROUP BY kod_zapisu) w USING (kod_zapisu) WHERE " + OPLACONY_STG)


def _w(sql: str) -> str:
    return wartosc(sql) or "0"


def trzy(kod: str, opis: str, stg: str, core: str, mart: str) -> Regula:
    s, c, m = _w(stg), _w(core), _w(mart)
    return (kod, opis, s, c, m, s == c == m)


def sprawdz() -> list[Regula]:
    r: list[Regula] = []

    # P01 – liczności
    encje = [
        ("zapisy", "staging.sz_zapisy", "core.fact_zapisy", "mart.fact_zapisy"),
        ("zamowienia", "staging.sz_zamowienia", "core.dim_zamowienie", "mart.dim_zamowienie"),
        ("edycje", "staging.sz_edycje", "core.dim_edycja", "mart.dim_edycja"),
        ("szkolenia", "staging.sz_edycje", "core.fact_szkolenia", "mart.fact_szkolenia"),
        ("klienci", "staging.sz_klienci", "core.dim_klient", "mart.dim_klient"),
        ("uczestnicy", "staging.sz_uczestnicy", "core.dim_uczestnik", "mart.dim_uczestnik"),
        ("kursy", "staging.sz_kursy", "core.dim_kurs", "mart.dim_kurs"),
    ]
    for nazwa, s, c, m in encje:
        # S01-15: kursy mają wersje historyczne; źródło opisuje stan aktualny.
        warunek = " WHERE czy_aktualny" if nazwa == "kursy" else ""
        opis = f"Liczba rekordów: {nazwa}" + (" (aktualne wersje)" if warunek else "")
        r.append(trzy(f"P01-{nazwa}", opis,
                      f"SELECT count(*) FROM {s}", f"SELECT count(*) FROM {c}{warunek}",
                      f"SELECT count(*) FROM {m}{warunek}"))
    r.append(trzy("P01-rabaty", "Liczba rabatów (+ rekord techniczny BRAK w core i mart)",
                  "SELECT count(*) + 1 FROM staging.sz_rabaty", "SELECT count(*) FROM core.dim_rabat",
                  "SELECT count(*) FROM mart.dim_rabat"))

    # P02 – sumy kwot
    for kol in ("kwota_brutto", "kwota_rabatu", "kwota_netto"):
        r.append(trzy(f"P02-{kol}", f"Suma {kol} [zł]",
                      f"SELECT coalesce(sum({NUM.format(k=kol)}), 0)::numeric(14,2) FROM staging.sz_zapisy",
                      f"SELECT sum({kol})::numeric(14,2) FROM core.fact_zapisy",
                      f"SELECT sum({kol})::numeric(14,2) FROM mart.fact_zapisy"))
    r.append(trzy("P02-kwota_zwrotu", "Suma zwrotów [zł]",
                  f"SELECT coalesce(sum({NUM.format(k='kwota_zwrotu')}), 0)::numeric(14,2) FROM staging.sz_zwroty",
                  "SELECT sum(kwota_zwrotu)::numeric(14,2) FROM core.fact_zapisy",
                  "SELECT sum(kwota_zwrotu)::numeric(14,2) FROM mart.fact_zapisy"))

    # P03 – przychód netto
    r.append(trzy("P03-przychod-netto", "Przychód netto = wpłacone netto − zwroty [zł]", PRZYCHOD_STG,
                  "SELECT sum(kwota_netto - kwota_zwrotu) FILTER (WHERE czy_oplacony)::numeric(14,2) FROM core.fact_zapisy",
                  "SELECT sum(przychod_netto)::numeric(14,2) FROM mart.fact_zapisy"))

    # P04 – B2B / B2C
    for typ in ("B2B", "B2C"):
        r.append(trzy(f"P04-zapisy-{typ}", f"Zapisy w zamówieniach {typ}",
                      "SELECT count(*) FROM staging.sz_zapisy z JOIN staging.sz_zamowienia o USING (kod_zamowienia) "
                      f"WHERE o.typ_zamowienia = '{typ}'",
                      "SELECT count(*) FROM core.fact_zapisy f JOIN core.dim_zamowienie o USING (id_zamowienia) "
                      f"WHERE o.typ_zamowienia = '{typ}'",
                      "SELECT count(*) FROM mart.fact_zapisy f JOIN mart.dim_zamowienie o USING (id_zamowienia) "
                      f"WHERE o.typ_zamowienia = '{typ}'"))

    # P05 – statusy
    statusy = [
        ("oplacone", "Zapisy opłacone (wpłata wpłynęła)", OPLACONY_STG, "czy_oplacony", "czy_oplacony"),
        ("anulowane", "Zapisy anulowane", "z.status_zapisu = 'anulowany'", "czy_anulowany", "czy_anulowany"),
        ("oczekujace", "Zapisy potwierdzone, oczekujące na płatność",
         "z.status_zapisu <> 'anulowany' AND NOT " + OPLACONY_STG,
         "NOT czy_anulowany AND NOT czy_oplacony", "status_rozliczenia = 'Oczekuje na płatność'"),
    ]
    for nazwa, opis, w_stg, w_core, w_mart in statusy:
        r.append(trzy(f"P05-{nazwa}", opis,
                      f"SELECT count(*) FROM staging.sz_zapisy z WHERE {w_stg}",
                      f"SELECT count(*) FROM core.fact_zapisy WHERE {w_core}",
                      f"SELECT count(*) FROM mart.fact_zapisy WHERE {w_mart}"))

    # P06 – integralność kluczy w mart
    klucze = [
        ("fact_zapisy", "id_daty", "dim_data"), ("fact_zapisy", "id_daty_platnosci", "dim_data"),
        ("fact_zapisy", "id_edycji", "dim_edycja"), ("fact_zapisy", "id_kursu", "dim_kurs"),
        ("fact_zapisy", "id_formatu", "dim_format"), ("fact_zapisy", "id_lokalizacji", "dim_lokalizacja"),
        ("fact_zapisy", "id_klienta", "dim_klient"), ("fact_zapisy", "id_uczestnika", "dim_uczestnik"),
        ("fact_zapisy", "id_zamowienia", "dim_zamowienie"), ("fact_zapisy", "id_rabatu", "dim_rabat"),
        ("fact_szkolenia", "id_daty", "dim_data"), ("fact_szkolenia", "id_edycji", "dim_edycja"),
        ("fact_szkolenia", "id_kursu", "dim_kurs"), ("fact_szkolenia", "id_formatu", "dim_format"),
        ("fact_szkolenia", "id_lokalizacji", "dim_lokalizacja"),
    ]
    sql = " + ".join(
        f"(SELECT count(*) FROM mart.{f} x WHERE x.{k} IS NOT NULL AND NOT EXISTS "
        f"(SELECT 1 FROM mart.{d} y WHERE y.{k.replace('_platnosci', '')} = x.{k}))"
        for f, k, d in klucze)
    sieroty = _w(f"SELECT {sql}")
    r.append(("P06-klucze-mart", f"Klucze faktów bez wiersza w wymiarze ({len(klucze)} relacji)",
              "—", "0 (FK)", sieroty, sieroty == "0"))

    # P07 – spójność faktu szkoleń
    r.append(trzy("P07-zapisy-edycji", "Suma zapisów na edycjach = liczba zapisów",
                  "SELECT count(*) FROM staging.sz_zapisy",
                  "SELECT count(*) FROM core.fact_zapisy",
                  "SELECT sum(liczba_zapisow) FROM mart.fact_szkolenia"))
    r.append(trzy("P07-uczestnicy", "Uczestnicy (zapisy potwierdzone) na edycjach",
                  "SELECT count(*) FROM staging.sz_zapisy WHERE status_zapisu = 'potwierdzony'",
                  "SELECT sum(liczba_uczestnikow) FROM core.fact_szkolenia",
                  "SELECT sum(liczba_uczestnikow) FROM mart.fact_szkolenia"))
    r.append(trzy("P07-przychod-edycji", "Suma przychodu na edycjach = przychód netto [zł]", PRZYCHOD_STG,
                  "SELECT sum(kwota_netto - kwota_zwrotu) FILTER (WHERE czy_oplacony)::numeric(14,2) FROM core.fact_zapisy",
                  "SELECT sum(przychod_netto)::numeric(14,2) FROM mart.fact_szkolenia"))

    # P08 – RODO
    osobowe = psql("SELECT table_schema || '.' || table_name || '.' || column_name FROM information_schema.columns "
                   "WHERE table_schema IN ('core', 'mart') AND table_name <> 'dim_prowadzacy' "
                   "AND column_name ~ '(imie|nazwisko|email|telefon|nip|pesel)'")
    lista = osobowe.splitlines()
    r.append(("P08-rodo", "Kolumny z danymi osobowymi uczestników/klientów w core i mart", "dozwolone",
              str(sum(x.startswith("core.") for x in lista)), str(sum(x.startswith("mart.") for x in lista)), not lista))

    # P09 – struktura warstw
    schematy = _w("SELECT count(*) FROM information_schema.schemata WHERE schema_name IN ('staging', 'core', 'mart')")
    fakty = _w("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'mart' AND table_type = 'BASE TABLE' AND table_name LIKE 'fact\\_%'")
    wymiary = _w("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'mart' AND table_type = 'BASE TABLE' AND table_name LIKE 'dim\\_%'")
    r.append(("P09-warstwy", "Schematy warstw / tabele faktów w mart / tabele wymiarów w mart",
              f"{schematy} schematy", "—", f"{fakty} fakty, {wymiary} wymiarów",
              schematy == "3" and int(fakty) >= 2 and int(wymiary) >= 5))
    return r


def zapisz(id_ladowania: int, reguly: list[Regula]) -> None:
    wartosci = ",\n".join(
        f"({id_ladowania}, {literal(k)}, {literal(o)}, {literal(s)}, {literal(c)}, {literal(m)}, '{'OK' if ok else 'BLAD'}')"
        for k, o, s, c, m, ok in reguly)
    psql(f"DELETE FROM meta.weryfikacja_przeplywu WHERE id_ladowania = {id_ladowania}",
         "INSERT INTO meta.weryfikacja_przeplywu (id_ladowania, kod_reguly, opis, staging, core, mart, wynik) "
         f"VALUES {wartosci}", jedna_transakcja=True)


def raport_md(id_ladowania: int, reguly: list[Regula]) -> str:
    etapy = psql("SELECT etap, status, round(extract(epoch FROM zakonczono - rozpoczeto)::numeric, 1), coalesce(komunikat, '') "
                 f"FROM meta.ladowanie_etap WHERE id_ladowania = {id_ladowania} ORDER BY rozpoczeto")
    wersja = wartosc("SELECT split_part(version(), ' on ', 1)")
    ok = sum(x[-1] for x in reguly)
    linie = [f"# Weryfikacja przepływu danych staging → core → mart (ładowanie #{id_ladowania})", "",
             f"- **Data:** {datetime.now():%Y-%m-%d %H:%M}", f"- **Silnik:** {wersja}",
             f"- **Wynik:** {ok}/{len(reguly)} reguł spełnionych", "",
             "## Etapy przetwarzania", "", "| Etap | Status | Czas [s] | Komunikat |", "|---|---|---:|---|"]
    for w in etapy.splitlines():
        e, s, t, k = w.split("|", 3)
        linie.append(f"| {e} | {s} | {t or '—'} | {k} |")
    linie += ["", "## Reguły", "", "| Kod | Opis | staging | core | mart | Wynik |", "|---|---|---:|---:|---:|:---:|"]
    for k, o, s, c, m, okk in reguly:
        linie.append(f"| {k} | {o} | {s} | {c} | {m} | {'✅ OK' if okk else '❌ BŁĄD'} |")
    return "\n".join(linie) + "\n"


def wypisz(reguly: list[Regula]) -> None:
    print("\nWeryfikacja przepływu (staging | core | mart):")
    for k, o, s, c, m, ok in reguly:
        print(f"  [{'OK  ' if ok else 'BŁĄD'}] {k:<20} {o}: {s} | {c} | {m}")


def weryfikuj(id_ladowania: int, raport: Path | None = None) -> int:
    reguly = sprawdz()
    zapisz(id_ladowania, reguly)
    wypisz(reguly)
    if raport:
        raport.parent.mkdir(parents=True, exist_ok=True)
        raport.write_text(raport_md(id_ladowania, reguly), encoding="utf-8")
        print(f"\nRaport zapisano: {raport}")
    return sum(not x[-1] for x in reguly)


def main() -> int:
    p = argparse.ArgumentParser(description="Weryfikacja przepływu dla ostatniego ładowania")
    p.add_argument("--raport", type=Path)
    a = p.parse_args()
    id_l = wartosc("SELECT max(id_ladowania) FROM meta.ladowanie")
    if not id_l:
        print("Brak ładowań do weryfikacji.", file=sys.stderr)
        return 2
    return 0 if weryfikuj(int(id_l), a.raport) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
