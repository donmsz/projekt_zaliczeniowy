"""S01-11 | Weryfikacja kosztów edycji (plik <-> staging <-> edycje w hurtowni).

Reguły (wynik w meta.weryfikacja_importu); błąd zatrzymuje proces, core i mart pozostają bez zmian:
  K01  liczba wierszy w pliku = liczba wierszy w staging, plik nie jest pusty
  K02  puste pola wymagane (wszystkie kolumny są wymagane)
  K03  unikalność klucza kosztu; K04 – najwyżej jeden wiersz kosztów na edycję
  K05  kwoty: liczba nieujemna, najwyżej 2 miejsca po przecinku, kropka dziesiętna
  K06  suma składników = koszt_calkowity
  K07  edycja istnieje w hurtowni; K08 – kurs i format zgodne z edycją
  K09  data księgowania: poprawna i w zakresie kalendarza core.dim_data
  K10  status rozliczenia ze słownika
  K11  catering tylko na szkoleniach stacjonarnych
  K13  żadna edycja nie traci kosztów, które już ma w hurtowni (chroni przed uciętym plikiem);
       świadome usunięcie wymaga opcji --pozwol-usunac, wtedy reguła jest informacyjna
  K12  INFORMACYJNE (nie blokują): edycje bez kosztów, kwota rozpoznana w każdej z 5 kategorii
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.psql import wartosc  # noqa: E402
from finance.kontrakt import (  # noqa: E402
    KATEGORIE, KLUCZ, KOLUMNY, KWOTY, SKLADNIKI, STATUSY_ROZLICZENIA, TABELA, ZRODLO,
)
from sales.weryfikuj_import import Regula  # noqa: E402

KWOTA = r"trim({k}) ~ '^\d{{1,10}}(\.\d{{1,2}})?$'"   # odrzuca też NaN, 1e5, wartości ujemne i '1 200,50'
DATA_OK = "trim(data_ksiegowania) ~ '^\\d{4}-\\d{2}-\\d{2}$' AND pg_input_is_valid(trim(data_ksiegowania), 'date')"


LIMIT_KODOW = 10   # tyle kodów edycji pokazuje komunikat o błędzie
WIERSZ = "coalesce(nullif(trim(kod_edycji), ''), kod_kosztu_edycji)"   # po czym rozpoznać wiersz pliku


def _kwota(kol: str) -> str:
    return f"CASE WHEN {KWOTA.format(k=kol)} THEN trim({kol})::numeric END"


def regula_brak(kod: str, opis: str, sql: str) -> Regula:
    """Reguła spełniona, gdy zapytanie (jedna kolumna: kod edycji lub kosztu) nie zwraca wierszy.

    Do liczby błędów dopisuje kody, bo jeden błędny wiersz odrzuca cały plik i trzeba go łatwo znaleźć.
    """
    n, kody = wartosc(
        f"SELECT count(*), coalesce(string_agg(x, ', ' ORDER BY x) FILTER (WHERE nr <= {LIMIT_KODOW}), '') FROM ("
        "SELECT x, row_number() OVER (ORDER BY x) AS nr FROM ("
        "SELECT coalesce(nullif(left(regexp_replace(trim(k), '[[:cntrl:]|]', ' ', 'g'), 50), ''), '(bez kodu)') AS x "
        f"FROM ({sql}) q(k)) a) b").split("|", 1)
    reszta = f" i {int(n) - LIMIT_KODOW} kolejnych" if int(n) > LIMIT_KODOW else ""
    return (kod, opis, "0", n if n == "0" else f"{n}: {kody}{reszta}", n == "0")


def sprawdz(wierszy_w_pliku: int, pozwol_usunac: bool = False) -> list[Regula]:
    t = TABELA
    w_bazie = int(wartosc(f"SELECT count(*) FROM {t}"))
    r: list[Regula] = [("K01-wiersze", f"Liczba wierszy pliku = {t} (> 0)", str(wierszy_w_pliku), str(w_bazie),
                        wierszy_w_pliku == w_bazie > 0)]

    puste = " OR ".join(f"coalesce(trim({k}), '') = ''" for k in KOLUMNY)
    r.append(regula_brak("K02-puste", "Wiersze z pustym polem wymaganym", f"SELECT {WIERSZ} FROM {t} WHERE {puste}"))
    for kod, kol, opis in (("K03-klucz", KLUCZ, "Duplikaty klucza kosztu"),
                           ("K04-edycja", "kod_edycji", "Edycje z więcej niż jednym wierszem kosztów")):
        r.append(regula_brak(kod, opis, f"SELECT trim({kol}) FROM {t} WHERE trim({kol}) <> '' "
                                        "GROUP BY 1 HAVING count(*) > 1"))
    for k in KWOTY:
        r.append(regula_brak(f"K05-{k}"[:20], f"Niepoprawne kwoty w {k}",
                             f"SELECT {WIERSZ} FROM {t} WHERE trim({k}) <> '' AND NOT {KWOTA.format(k=k)}"))
    suma = " + ".join(_kwota(k) for k in SKLADNIKI)
    r.append(regula_brak("K06-suma", "Wiersze, w których suma składników <> koszt_calkowity",
                         f"SELECT {WIERSZ} FROM {t} WHERE {suma} <> {_kwota('koszt_calkowity')}"))
    r.append(regula_brak("K07-edycja", "Koszty edycji nieistniejących w hurtowni",
                         f"SELECT f.kod_edycji FROM {t} f WHERE trim(f.kod_edycji) <> '' AND NOT EXISTS "
                         "(SELECT 1 FROM core.dim_edycja e WHERE e.kod_edycji = trim(f.kod_edycji))"))
    r.append(regula_brak("K08-kurs-format", "Kurs lub format niezgodny z edycją",
                         f"SELECT f.kod_edycji FROM {t} f JOIN core.dim_edycja e ON e.kod_edycji = trim(f.kod_edycji) "
                         "JOIN core.fact_szkolenia s USING (id_edycji) JOIN core.dim_kurs k USING (id_kursu) "
                         "JOIN core.dim_format m USING (id_formatu) "
                         "WHERE k.kod_kursu <> trim(f.kod_kursu) OR m.kod_formatu <> trim(f.kod_formatu)"))
    r.append(regula_brak("K09-data", "Niepoprawne daty księgowania lub daty spoza kalendarza",
                         f"SELECT {WIERSZ} FROM {t} WHERE trim(data_ksiegowania) <> '' AND CASE WHEN {DATA_OK} "
                         "THEN trim(data_ksiegowania)::date NOT IN (SELECT data FROM core.dim_data) ELSE true END"))
    slownik = ", ".join(f"'{s}'" for s in STATUSY_ROZLICZENIA)
    r.append(regula_brak("K10-status", "Status rozliczenia spoza słownika",
                         f"SELECT {WIERSZ} FROM {t} WHERE trim(status_rozliczenia) <> '' "
                         f"AND trim(status_rozliczenia) NOT IN ({slownik})"))
    r.append(regula_brak("K11-catering", "Catering na szkoleniu zdalnym",
                         f"SELECT {WIERSZ} FROM {t} WHERE trim(kod_formatu) <> 'STACJ' AND {_kwota('koszt_cateringu')} > 0"))

    k13 = regula_brak("K13-utrata", "Edycje, które straciłyby koszty (brak ich w pliku)",
                      "SELECT e.kod_edycji FROM core.fact_szkolenia s JOIN core.dim_edycja e USING (id_edycji) "
                      "WHERE s._id_ladowania_kosztow IS NOT NULL AND NOT EXISTS "
                      f"(SELECT 1 FROM {t} f WHERE trim(f.kod_edycji) = e.kod_edycji)")
    r.append((*k13[:4], None) if pozwol_usunac and not k13[4] else k13)

    bez = wartosc("SELECT count(*) FROM core.dim_edycja e WHERE NOT EXISTS "
                  f"(SELECT 1 FROM {t} f WHERE trim(f.kod_edycji) = e.kod_edycji)")
    r.append(("K12-bez-kosztow", "Edycje w hurtowni bez danych o kosztach", "0", bez, None))
    for nazwa, (warunek, kol) in KATEGORIE.items():
        s = wartosc(f"SELECT coalesce(sum({_kwota(kol)}) FILTER (WHERE {warunek}), 0)::numeric(14,2) FROM {t}")
        r.append((f"K12-{nazwa}"[:20], f"Kategoria {nazwa}: suma [zł]", "> 0", s, None))
    return r


def _etykieta(ok: "bool | None") -> str:
    return "INFO" if ok is None else ("OK" if ok else "BŁĄD")


def wypisz(reguly: list[Regula]) -> None:
    print("\nWeryfikacja kosztów:")
    for k, o, e, g, ok in reguly:
        print(f"  [{_etykieta(ok):<4}] {k:<20} {o} (oczekiwano {e}, otrzymano {g})")


def raport_md(id_ladowania: int, plik: str, reguly: list[Regula]) -> str:
    kontrolne = [x for x in reguly if x[-1] is not None]
    linie = [f"# Weryfikacja importu – źródło `{ZRODLO}` (ładowanie #{id_ladowania})", "",
             f"- **Data weryfikacji:** {datetime.now():%Y-%m-%d %H:%M}",
             f"- **Plik:** `{plik}`",
             f"- **Wynik:** {sum(x[-1] for x in kontrolne)}/{len(kontrolne)} reguł kontrolnych spełnionych "
             f"(+ {len(reguly) - len(kontrolne)} informacyjnych)", "",
             "| Kod | Opis | Oczekiwano | Otrzymano | Wynik |", "|---|---|---:|---:|:---:|"]
    linie += [f"| {k} | {o} | {e} | {g} | {_etykieta(ok)} |" for k, o, e, g, ok in reguly]
    return "\n".join(linie) + "\n"
