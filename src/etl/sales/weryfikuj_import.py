"""S01-08, S01-09 | Weryfikacja poprawności importu systemu zapisów (plik źródłowy <-> staging).

Reguły (wynik zapisywany w meta.weryfikacja_importu):
  W01  liczba wierszy w pliku = liczba wierszy w tabeli staging (dla każdego pliku)
  W02  sumy kwot w pliku = sumy kwot w staging (uzgodnienie finansowe)
  W03  unikalność kluczy biznesowych
  W04  brak pustych kluczy biznesowych
  W05  integralność powiązań: kursy -> edycje -> zapisy -> uczestnicy/klienci/zamówienia/rabaty, zwroty -> zapisy
  W06  poprawność typów: daty (RRRR-MM-DD) i liczby dają się zrzutować
  W07  wartości słownikowe (format, statusy edycji/zapisu/płatności/zamówienia, typy klienta/zamówienia/rabatu)
  W08  spójność kwot: kwota_netto = kwota_brutto - kwota_rabatu; suma zwrotów zapisu <= kwota_netto
  W10  spójność biznesowa zamówień i statusów (S01-09): klient i typ zamówienia, liczba miejsc,
       status 'zwrocona' <=> istnieje zwrot, anulowany zapis nie jest „opłacony bez zwrotu”,
       status zamówienia zgodny ze statusami zapisów, rabat zgodny z typem klienta
  W09  zakres dat zapisów – reguła INFORMACYJNA (wynik INFO, nie blokuje ładowania);
       wymóg >= 24 mies. historii dotyczy pełnego zbioru z generatora (S01-07)

Uruchomienie samodzielne (dla ostatniego ładowania):
    python src/etl/sales/weryfikuj_import.py [--wejscie KATALOG] [--raport PLIK.md]
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.psql import REPO_ROOT, literal, psql, wartosc  # noqa: E402
from sales.kontrakt import (  # noqa: E402
    FORMATY, KWOTY, PLIKI, STATUSY_EDYCJI, STATUSY_PLATNOSCI, STATUSY_ZAMOWIENIA, STATUSY_ZAPISU,
    TYPY_KLIENTA, TYPY_KLIENTA_RABATU, TYPY_RABATU, ZRODLO,
)

Regula = tuple[str, str, str, str, "bool | None"]  # kod, opis, oczekiwano, otrzymano, ok (None = INFO)


def _suma_w_pliku(sciezka: Path, kolumna: str) -> Decimal:
    """Suma kolumny w pliku; wartości nieliczbowe pomija (wychwytuje je reguła W06)."""
    suma = Decimal("0")
    with sciezka.open(encoding="utf-8-sig", newline="") as f:
        for w in csv.DictReader(f):
            try:
                suma += Decimal(w[kolumna]) if w[kolumna] else 0
            except ArithmeticError:
                pass
    return suma


def _liczba(sql: str) -> int:
    return int(wartosc(sql) or 0)


def regula_zero(kod: str, opis: str, sql_liczacy: str) -> Regula:
    n = _liczba(sql_liczacy)
    return (kod, opis, "0", str(n), n == 0)


def sprawdz(katalog: Path) -> list[Regula]:
    r: list[Regula] = []

    # W01 – liczności
    for plik, (tabela, _, _) in PLIKI.items():
        with (katalog / plik).open(encoding="utf-8-sig", newline="") as f:
            w_pliku = sum(1 for _ in csv.reader(f)) - 1
        w_bazie = _liczba(f"SELECT count(*) FROM {tabela}")
        r.append((f"W01-{plik.removesuffix('.csv')}", f"Liczba wierszy {plik} = {tabela}",
                  str(w_pliku), str(w_bazie), w_pliku == w_bazie))

    # W02 – sumy kwot
    for plik, kolumny in KWOTY.items():
        tabela = PLIKI[plik][0]
        for kol in kolumny:
            w_pliku = _suma_w_pliku(katalog / plik, kol)
            w_bazie = Decimal(wartosc(f"SELECT coalesce(sum(CASE WHEN pg_input_is_valid({kol}, 'numeric') "
                                       f"THEN {kol}::numeric END), 0) FROM {tabela}"))
            r.append((f"W02-{kol}"[:20], f"Suma {kol}: {plik} = {tabela}",
                      f"{w_pliku:.2f}", f"{w_bazie:.2f}", w_pliku == w_bazie))

    # W03 / W04 – klucze
    for plik, (tabela, _, klucz) in PLIKI.items():
        nazwa = plik.removesuffix(".csv")
        r.append(regula_zero(f"W03-{nazwa}", f"Duplikaty klucza {klucz} w {tabela}",
                             f"SELECT count(*) FROM (SELECT {klucz} FROM {tabela} "
                             f"GROUP BY {klucz} HAVING count(*) > 1) d"))
        r.append(regula_zero(f"W04-{nazwa}", f"Puste wartości klucza {klucz} w {tabela}",
                             f"SELECT count(*) FROM {tabela} WHERE coalesce(trim({klucz}), '') = ''"))

    # W05 – integralność powiązań
    powiazania = [
        ("W05-edycja-kurs", "Edycje bez kursu w katalogu", "staging.sz_edycje", "kod_kursu", "staging.sz_kursy", "kod_kursu"),
        ("W05-zapis-edycja", "Zapisy bez istniejącej edycji", "staging.sz_zapisy", "kod_edycji", "staging.sz_edycje", "kod_edycji"),
        ("W05-zapis-uczestn", "Zapisy bez istniejącego uczestnika", "staging.sz_zapisy", "id_uczestnika_zrodlo", "staging.sz_uczestnicy", "id_uczestnika_zrodlo"),
        ("W05-zapis-klient", "Zapisy bez istniejącego klienta", "staging.sz_zapisy", "kod_klienta", "staging.sz_klienci", "kod_klienta"),
        ("W05-uczestn-klient", "Uczestnicy bez istniejącego klienta", "staging.sz_uczestnicy", "kod_klienta", "staging.sz_klienci", "kod_klienta"),
        ("W05-zapis-zamowien", "Zapisy bez istniejącego zamówienia", "staging.sz_zapisy", "kod_zamowienia", "staging.sz_zamowienia", "kod_zamowienia"),
        ("W05-zamow-klient", "Zamówienia bez istniejącego klienta", "staging.sz_zamowienia", "kod_klienta", "staging.sz_klienci", "kod_klienta"),
        ("W05-zwrot-zapis", "Zwroty do nieistniejącego zapisu", "staging.sz_zwroty", "kod_zapisu", "staging.sz_zapisy", "kod_zapisu"),
    ]
    for kod, opis, t_dz, k_dz, t_rodz, k_rodz in powiazania:
        r.append(regula_zero(kod, opis,
                             f"SELECT count(*) FROM {t_dz} d WHERE NOT EXISTS "
                             f"(SELECT 1 FROM {t_rodz} p WHERE p.{k_rodz} = d.{k_dz})"))
    r.append(regula_zero("W05-zapis-rabat", "Zapisy z kodem rabatu spoza słownika rabaty.csv",
                         "SELECT count(*) FROM staging.sz_zapisy d WHERE coalesce(kod_rabatu, '') <> '' AND NOT EXISTS "
                         "(SELECT 1 FROM staging.sz_rabaty p WHERE p.kod_rabatu = d.kod_rabatu)"))

    # W06 – typy danych (pg_input_is_valid – PostgreSQL 16)
    typy = {
        "staging.sz_kursy": {"date": ["data_modyfikacji"], "numeric": ["cena_katalogowa", "czas_trwania_godz"]},
        "staging.sz_edycje": {"date": ["data_rozpoczecia", "data_zakonczenia"], "numeric": ["limit_miejsc", "cena"]},
        "staging.sz_klienci": {"date": ["data_rejestracji"], "numeric": []},
        "staging.sz_uczestnicy": {"date": ["data_rejestracji"], "numeric": []},
        "staging.sz_rabaty": {"date": ["data_od", "data_do"], "numeric": ["wartosc_rabatu"]},
        "staging.sz_zamowienia": {"date": ["data_zamowienia"], "numeric": ["liczba_miejsc"]},
        "staging.sz_zapisy": {"date": ["data_zapisu", "data_platnosci"],
                              "numeric": ["kwota_brutto", "kwota_rabatu", "kwota_netto"]},
        "staging.sz_zwroty": {"date": ["data_zwrotu"], "numeric": ["kwota_zwrotu"]},
    }
    for tabela, grupy in typy.items():
        warunki = []
        for typ, kolumny in grupy.items():
            for kol in kolumny:
                wzorzec = r" AND {k} ~ '^\d{{4}}-\d{{2}}-\d{{2}}$'" if typ == "date" else ""
                warunki.append(f"({kol} IS NOT NULL AND NOT (pg_input_is_valid({kol}, '{typ}')"
                               + wzorzec.format(k=kol) + "))")
        r.append(regula_zero(f"W06-{tabela.split('.sz_')[1]}"[:20],
                             f"Niepoprawne daty/liczby w {tabela}",
                             f"SELECT count(*) FROM {tabela} WHERE " + " OR ".join(warunki)))

    # W07 – słowniki
    def lista(v: tuple[str, ...]) -> str:
        return ", ".join(literal(x) for x in v)

    slowniki = [
        ("W07-format", "Nieznany kod formatu", "staging.sz_edycje", "kod_formatu", FORMATY),
        ("W07-status-edycji", "Nieznany status edycji", "staging.sz_edycje", "status_edycji", STATUSY_EDYCJI),
        ("W07-typ-klienta", "Nieznany typ klienta", "staging.sz_klienci", "typ_klienta", TYPY_KLIENTA),
        ("W07-status-zapisu", "Nieznany status zapisu", "staging.sz_zapisy", "status_zapisu", STATUSY_ZAPISU),
        ("W07-status-platn", "Nieznany status płatności", "staging.sz_zapisy", "status_platnosci", STATUSY_PLATNOSCI),
        ("W07-typ-zamow", "Nieznany typ zamówienia", "staging.sz_zamowienia", "typ_zamowienia", TYPY_KLIENTA),
        ("W07-status-zamow", "Nieznany status zamówienia", "staging.sz_zamowienia", "status_zamowienia", STATUSY_ZAMOWIENIA),
        ("W07-typ-rabatu", "Nieznany typ rabatu", "staging.sz_rabaty", "typ_rabatu", TYPY_RABATU),
        ("W07-rabat-klient", "Nieznany typ klienta w rabacie", "staging.sz_rabaty", "typ_klienta", TYPY_KLIENTA_RABATU),
    ]
    for kod, opis, tabela, kol, dozwolone in slowniki:
        r.append(regula_zero(kod, opis,
                             f"SELECT count(*) FROM {tabela} WHERE {kol} IS NULL OR {kol} NOT IN ({lista(dozwolone)})"))
    r.append(regula_zero("W07-online-lokal", "Edycje online/e-learning z lokalizacją inną niż ONLINE",
                         "SELECT count(*) FROM staging.sz_edycje WHERE kod_formatu IN ('ONLINE','ELEARN') "
                         "AND kod_lokalizacji <> 'ONLINE'"))

    # W08 – spójność kwot
    # (wiersze z niepoprawnymi liczbami wychwytuje W06 – tu są pomijane, aby rzutowanie nie przerwało kontroli)
    poprawne_kwoty = ("FROM staging.sz_zapisy WHERE " + " AND ".join(
        f"pg_input_is_valid(coalesce({k}, '0'), 'numeric')"
        for k in ("kwota_brutto", "kwota_rabatu", "kwota_netto")))
    r.append(regula_zero("W08-netto", "kwota_netto = kwota_brutto - kwota_rabatu (niezgodne wiersze)",
                         f"SELECT count(*) FROM (SELECT * {poprawne_kwoty}) z WHERE "
                         "coalesce(kwota_netto, '0')::numeric <> coalesce(kwota_brutto, '0')::numeric "
                         "- coalesce(kwota_rabatu, '0')::numeric"))
    r.append(regula_zero("W08-zwrot", "Suma zwrotów zapisu <= kwota_netto (niezgodne zapisy)",
                         f"SELECT count(*) FROM (SELECT * {poprawne_kwoty}) z "
                         "JOIN (SELECT kod_zapisu, sum(kwota_zwrotu::numeric) s FROM staging.sz_zwroty "
                         "      WHERE pg_input_is_valid(kwota_zwrotu, 'numeric') GROUP BY kod_zapisu) w USING (kod_zapisu) "
                         "WHERE w.s > coalesce(z.kwota_netto, '0')::numeric"))

    # W10 – spójność biznesowa zamówień i statusów (S01-09)
    spojnosc = [
        ("W10-klient-zamow", "Zapis i jego zamówienie mają różnych klientów",
         "SELECT count(*) FROM staging.sz_zapisy z JOIN staging.sz_zamowienia o USING (kod_zamowienia) "
         "WHERE z.kod_klienta <> o.kod_klienta"),
        ("W10-typ-zamow", "Typ zamówienia (B2B/B2C) różny od typu klienta",
         "SELECT count(*) FROM staging.sz_zamowienia o JOIN staging.sz_klienci k USING (kod_klienta) "
         "WHERE o.typ_zamowienia <> k.typ_klienta"),
        ("W10-liczba-miejsc", "Liczba miejsc w zamówieniu różna od liczby zapisów",
         "SELECT count(*) FROM staging.sz_zamowienia o WHERE pg_input_is_valid(o.liczba_miejsc, 'integer') AND "
         "o.liczba_miejsc::int <> (SELECT count(*) FROM staging.sz_zapisy z WHERE z.kod_zamowienia = o.kod_zamowienia)"),
        ("W10-zwrot-status", "Status płatności 'zwrocona' bez zwrotu albo zwrot przy innym statusie",
         "SELECT count(*) FROM staging.sz_zapisy z WHERE (z.status_platnosci = 'zwrocona') <> "
         "EXISTS (SELECT 1 FROM staging.sz_zwroty w WHERE w.kod_zapisu = z.kod_zapisu)"),
        ("W10-anul-platnosc", "Zapis anulowany ze statusem 'oplacona' (wpłata bez zwrotu)",
         "SELECT count(*) FROM staging.sz_zapisy WHERE status_zapisu = 'anulowany' AND status_platnosci = 'oplacona'"),
        ("W10-platnosc-data", "Niespójna data płatności: opłacony bez daty albo nieopłacony z datą",
         "SELECT count(*) FROM staging.sz_zapisy WHERE (status_platnosci = 'nieoplacona') = (coalesce(data_platnosci, '') <> '')"),
        ("W10-status-zamow", "Status zamówienia niezgodny ze statusami jego zapisów",
         "SELECT count(*) FROM staging.sz_zamowienia o JOIN ("
         "  SELECT kod_zamowienia, bool_and(status_zapisu = 'anulowany') wsz_anul, bool_or(status_zapisu = 'anulowany') jakis_anul, "
         "         bool_or(status_platnosci = 'nieoplacona') jakis_nieopl FROM staging.sz_zapisy GROUP BY kod_zamowienia) z USING (kod_zamowienia) "
         "WHERE o.status_zamowienia <> CASE WHEN wsz_anul THEN 'anulowane' WHEN jakis_anul THEN 'czesciowo_anulowane' "
         "                                  WHEN jakis_nieopl THEN 'nieoplacone' ELSE 'oplacone' END"),
        ("W10-rabat-klient", "Rabat przeznaczony dla innego typu klienta",
         "SELECT count(*) FROM staging.sz_zapisy z JOIN staging.sz_rabaty r USING (kod_rabatu) "
         "JOIN staging.sz_klienci k ON k.kod_klienta = z.kod_klienta "
         "WHERE r.typ_klienta <> 'wszyscy' AND r.typ_klienta <> k.typ_klienta"),
    ]
    for kod, opis, sql in spojnosc:
        r.append(regula_zero(kod, opis, sql))

    # W09 – zakres historii (informacyjnie; wymóg >= 24 mies. dotyczy pełnego zbioru z generatora)
    zakres = wartosc("SELECT min(data_zapisu::date) || '|' || max(data_zapisu::date) || '|' || "
                     "(extract(year FROM age(max(data_zapisu::date), min(data_zapisu::date)))*12 + "
                     "extract(month FROM age(max(data_zapisu::date), min(data_zapisu::date))) + 1)::int "
                     "FROM staging.sz_zapisy WHERE pg_input_is_valid(data_zapisu, 'date')")
    od, do, mies = (zakres.split("|") + ["", "", "0"])[:3] if zakres else ("", "", "0")
    mies = mies or "0"
    r.append(("W09-zakres-dat", f"Zakres dat zapisów {od} – {do}, liczba miesięcy (informacyjnie)",
              ">= 24 (pełny zbiór)", mies, None))
    return r


def _wynik(ok: "bool | None") -> str:
    return "INFO" if ok is None else ("OK" if ok else "BLAD")


def zapisz(id_ladowania: int, reguly: list[Regula]) -> None:
    wartosci = ",\n".join(
        f"({id_ladowania}, {literal(k)}, {literal(o)}, {literal(e)}, {literal(g)}, '{_wynik(ok)}')"
        for k, o, e, g, ok in reguly
    )
    psql(f"DELETE FROM meta.weryfikacja_importu WHERE id_ladowania = {id_ladowania}",
         "INSERT INTO meta.weryfikacja_importu (id_ladowania, kod_reguly, opis, oczekiwano, otrzymano, wynik) "
         f"VALUES {wartosci}", jedna_transakcja=True)


def raport_md(id_ladowania: int, katalog: Path, reguly: list[Regula]) -> str:
    pliki = psql("SELECT plik, tabela_docelowa, wiersze_w_pliku, wiersze_zaladowane, left(sha256, 12) "
                 f"FROM meta.ladowanie_plik WHERE id_ladowania = {id_ladowania} ORDER BY zaladowano")
    wersja = wartosc("SELECT split_part(version(), ' on ', 1)")
    try:
        katalog_txt = katalog.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        katalog_txt = katalog.as_posix()
    linie = [
        f"# Weryfikacja importu – źródło `{ZRODLO}` (ładowanie #{id_ladowania})",
        "",
        f"- **Data weryfikacji:** {datetime.now():%Y-%m-%d %H:%M}",
        f"- **Silnik:** {wersja}",
        f"- **Katalog wejściowy:** `{katalog_txt}`",
        f"- **Wynik:** {sum(ok is True for *_, ok in reguly)}/{sum(ok is not None for *_, ok in reguly)} "
        f"reguł kontrolnych spełnionych (+ {sum(ok is None for *_, ok in reguly)} informacyjna)",
        "",
        "## Załadowane pliki",
        "",
        "| Plik | Tabela staging | Wiersze w pliku | Wiersze załadowane | SHA-256 (12 zn.) |",
        "|---|---|---:|---:|---|",
    ]
    for w in pliki.splitlines():
        p, t, a, b, s = w.split("|")
        linie.append(f"| `{p}` | `{t}` | {a} | {b} | `{s}` |")
    linie += ["", "## Reguły weryfikacji", "",
              "| Kod | Opis | Oczekiwano | Otrzymano | Wynik |", "|---|---|---:|---:|:---:|"]
    for k, o, e, g, ok in reguly:
        linie.append(f"| {k} | {o} | {e} | {g} | {'ℹ️ INFO' if ok is None else ('✅ OK' if ok else '❌ BŁĄD')} |")
    return "\n".join(linie) + "\n"


def weryfikuj(id_ladowania: int, katalog: Path, raport: Path | None = None) -> int:
    reguly = sprawdz(katalog)
    zapisz(id_ladowania, reguly)
    print("\nWeryfikacja importu:")
    for k, o, e, g, ok in reguly:
        print(f"  [{ {'INFO': 'INFO', 'OK': 'OK  ', 'BLAD': 'BŁĄD'}[_wynik(ok)] }] {k:<20} {o} (oczekiwano {e}, otrzymano {g})")
    if raport:
        raport.parent.mkdir(parents=True, exist_ok=True)
        raport.write_text(raport_md(id_ladowania, katalog, reguly), encoding="utf-8")
        print(f"\nRaport zapisano: {raport}")
    return sum(ok is False for *_, ok in reguly)


def main() -> int:
    p = argparse.ArgumentParser(description="Weryfikacja ostatniego ładowania systemu zapisów")
    p.add_argument("--wejscie", type=Path, default=None)
    p.add_argument("--raport", type=Path)
    a = p.parse_args()
    ostatnie = wartosc(f"SELECT id_ladowania || '|' || katalog_wejscia FROM meta.ladowanie "
                       f"WHERE zrodlo = {literal(ZRODLO)} ORDER BY id_ladowania DESC LIMIT 1")
    if not ostatnie:
        print("Brak ładowań do weryfikacji.", file=sys.stderr)
        return 2
    id_l, kat = ostatnie.split("|", 1)
    katalog = (a.wejscie or REPO_ROOT / kat).resolve()  # REPO_ROOT / ścieżka_bezwzględna = ścieżka_bezwzględna
    return 0 if weryfikuj(int(id_l), katalog, a.raport) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
