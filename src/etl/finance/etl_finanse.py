"""S01-11 | Proces ETL danych finansowych: koszty edycji (CSV lub Excel) -> staging -> core -> mart.

Użycie (z katalogu głównego repozytorium, PO załadowaniu sprzedaży – koszty przypisujemy do edycji):
    python src/etl/finance/etl_finanse.py --wejscie data/sample/finanse
    python src/etl/finance/etl_finanse.py --wejscie koszty/fin_koszty_edycji.xlsx
    python src/etl/finance/etl_finanse.py                    # dane z generatora (data/generated/finanse)

Etapy (meta.ladowanie_etap): staging -> weryfikacja_importu (K01–K13) -> core -> mart.
Błąd weryfikacji zatrzymuje proces: core i mart pozostają bez zmian. Ponowne uruchomienie daje ten sam wynik.
Kod wyjścia: 0 = sukces, 1 = błąd ładowania lub weryfikacji, 2 = plik niezgodny z kontraktem.
"""
from __future__ import annotations

import argparse
import csv
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.psql import REPO_ROOT, PsqlError, literal, psql, wartosc  # noqa: E402
from common.xlsx import XlsxError, czytaj_xlsx, data_z_excela  # noqa: E402
from finance import weryfikuj_koszty  # noqa: E402
from finance.kontrakt import KATEGORIE, KOLUMNY, KOLUMNY_DAT, PLIK, TABELA, ZRODLO  # noqa: E402
from sales.weryfikuj_import import zapisz as zapisz_reguly  # noqa: E402
from sales.zaladuj_system_zapisow import etap, sha256, zaladuj_plik, zamknij_ladowanie  # noqa: E402
from uruchom_przeplyw import odswiez_mart  # noqa: E402

DOMYSLNE_WEJSCIE = REPO_ROOT / "data" / "generated" / "finanse"
SQL_CORE = REPO_ROOT / "src" / "warehouse" / "core" / "11_zasil_z_finansow.sql"


class BladPliku(ValueError):
    """Brak pliku albo plik niezgodny z kontraktem."""


def znajdz_plik(wejscie: Path) -> Path:
    if wejscie.is_file():
        return wejscie
    pliki = [p for p in (wejscie / f"{PLIK}.csv", wejscie / f"{PLIK}.xlsx") if p.is_file()]
    if not pliki:
        raise BladPliku(f"brak pliku {PLIK}.csv ani {PLIK}.xlsx w {wejscie}")
    if len(pliki) > 1:
        raise BladPliku(f"w {wejscie} są oba pliki: {PLIK}.csv i {PLIK}.xlsx – wskaż jeden w --wejscie")
    return pliki[0]


def czytaj_plik(sciezka: Path) -> list[list[str]]:
    """Wiersze danych (bez nagłówka) w kolejności kolumn kontraktu – wspólne dla CSV i Excela."""
    rozszerzenie = sciezka.suffix.lower()
    try:
        if rozszerzenie == ".csv":
            with sciezka.open(encoding="utf-8-sig", newline="") as f:
                wiersze = [w for w in csv.reader(f) if w]
        elif rozszerzenie == ".xlsx":
            wiersze = czytaj_xlsx(sciezka)
        else:
            raise BladPliku(f"{sciezka.name}: obsługiwane formaty to .csv i .xlsx")
    except (UnicodeDecodeError, XlsxError, csv.Error) as e:
        raise BladPliku(f"{sciezka.name}: {e}") from e

    naglowek = [k.strip() for k in wiersze[0]] if wiersze else []
    if naglowek != KOLUMNY:
        raise BladPliku(f"{sciezka.name}: nagłówek {naglowek} niezgodny z kontraktem {KOLUMNY}")
    dane = wiersze[1:]
    for nr, w in enumerate(dane, start=2):
        if len(w) != len(KOLUMNY):
            raise BladPliku(f"{sciezka.name}: wiersz {nr} ma {len(w)} kolumn zamiast {len(KOLUMNY)}")
    if rozszerzenie == ".xlsx":
        daty = [KOLUMNY.index(k) for k in KOLUMNY_DAT]
        dane = [[data_z_excela(v) if i in daty else v for i, v in enumerate(w)] for w in dane]
    return dane


def _sciezka_txt(sciezka: Path) -> str:
    try:
        return sciezka.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return sciezka.as_posix()


def podsumowanie() -> str:
    """Koszty wg kategorii oraz marża edycji zrealizowanych – dowód, że dane wystarczają do KPI S01-19."""
    kolumny = ", ".join(f"coalesce(sum({k}), 0)" for k in KATEGORIE)
    sumy = psql(f"SELECT {kolumny}, coalesce(sum(koszt_szkolenia), 0), count(koszt_szkolenia) FROM mart.fact_szkolenia").split("|")
    linie = [f"  {k:<18} {float(v):>14,.2f} zł" for k, v in zip([*KATEGORIE, "razem"], sumy)]
    linie.append(f"  edycje z kosztami  {sumy[-1]:>14}")
    n, przychod, koszt = psql("SELECT count(*), coalesce(sum(przychod_netto), 0), coalesce(sum(koszt_szkolenia), 0) "
                              "FROM mart.fact_szkolenia WHERE czy_zrealizowana AND koszt_szkolenia IS NOT NULL").split("|")
    if float(przychod):
        marza = float(przychod) - float(koszt)
        linie.append(f"\nEdycje zrealizowane ({n}): przychód {float(przychod):,.2f} zł, koszt {float(koszt):,.2f} zł, "
                     f"marża {marza:,.2f} zł ({marza / float(przychod):.1%})")
    return "\n".join(linie)


def uruchom(wejscie: Path, raport: Path | None = None, pozwol_usunac: bool = False) -> int:
    try:
        plik = znajdz_plik(wejscie)
        dane = czytaj_plik(plik)
    except BladPliku as e:
        print(f"Nie można rozpocząć ładowania: {e}", file=sys.stderr)
        return 2

    id_l = int(wartosc("INSERT INTO meta.ladowanie (zrodlo, katalog_wejscia) "
                       f"VALUES ({literal(ZRODLO)}, {literal(_sciezka_txt(plik.parent))}) RETURNING id_ladowania"))
    print(f"Ładowanie #{id_l}: źródło '{ZRODLO}', plik {_sciezka_txt(plik)}")
    biezacy = "staging"
    try:
        etap(id_l, "staging", "w_toku")
        with tempfile.TemporaryDirectory() as tmp:   # wspólna postać CSV dla obu formatów
            csv_tmp = Path(tmp) / f"{PLIK}.csv"
            with csv_tmp.open("w", encoding="utf-8", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows([KOLUMNY, *dane])
            zaladowane = zaladuj_plik(id_l, csv_tmp, TABELA, KOLUMNY)
        psql("INSERT INTO meta.ladowanie_plik (id_ladowania, plik, tabela_docelowa, sha256, wiersze_w_pliku, wiersze_zaladowane) "
             f"VALUES ({id_l}, {literal(plik.name)}, {literal(TABELA)}, '{sha256(plik)}', {len(dane)}, {zaladowane})")
        etap(id_l, "staging", "sukces", wiersze={TABELA: zaladowane})

        biezacy = "weryfikacja_importu"
        etap(id_l, biezacy, "w_toku")
        reguly = weryfikuj_koszty.sprawdz(len(dane), pozwol_usunac)
        zapisz_reguly(id_l, reguly)
        weryfikuj_koszty.wypisz(reguly)
        if raport:
            raport.parent.mkdir(parents=True, exist_ok=True)
            raport.write_text(weryfikuj_koszty.raport_md(id_l, _sciezka_txt(plik), reguly), encoding="utf-8")
            print(f"\nRaport zapisano: {raport}")
        bledy = sum(x[-1] is False for x in reguly)
        if bledy:
            etap(id_l, biezacy, "blad", f"niespełnione reguły: {bledy}")
            for e in ("core", "mart"):
                etap(id_l, e, "pominiety", "weryfikacja kosztów nie powiodła się – bez zmian")
            zamknij_ladowanie(id_l, False, f"weryfikacja kosztów: {bledy} błędów, core i mart bez zmian")
            print(f"\nŁadowanie #{id_l}: niespełnione reguły: {bledy} – core i mart pozostają bez zmian.", file=sys.stderr)
            return 1
        etap(id_l, biezacy, "sukces", "OK")

        biezacy = "core"
        etap(id_l, biezacy, "w_toku")
        psql(f"SET LOCAL edupro.id_ladowania = '{id_l}'", SQL_CORE.read_text(encoding="utf-8"), jedna_transakcja=True)
        etap(id_l, biezacy, "sukces", wiersze={"core.fact_szkolenia (z kosztami)": int(wartosc(
            "SELECT count(koszt_szkolenia) FROM core.fact_szkolenia"))})

        biezacy = "mart"
        etap(id_l, biezacy, "w_toku")
        etap(id_l, biezacy, "sukces", wiersze=odswiez_mart())
    except PsqlError as e:
        etap(id_l, biezacy, "blad", str(e)[:2000])
        zamknij_ladowanie(id_l, False, f"{biezacy}: {e}")
        print(f"[BŁĄD] {biezacy}: {e}", file=sys.stderr)
        return 1
    zamknij_ladowanie(id_l, True, "koszty: staging → core → mart OK")
    bez = int(wartosc("SELECT count(*) FROM mart.fact_szkolenia WHERE czy_zrealizowana AND koszt_szkolenia IS NULL"))
    if bez:   # przy pierwszym ładowaniu K13 nie ma z czym porównać pliku
        print(f"\n[UWAGA] Zrealizowane edycje bez kosztów: {bez}. Sprawdź, czy plik jest kompletny.")
    print("\nKoszty w mart (wszystkie edycje, także planowane i odwołane):\n" + podsumowanie())
    print(f"\nŁadowanie #{id_l} zakończone: sukces")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                   help=f"katalog albo plik .csv/.xlsx (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    p.add_argument("--raport", type=Path, help="opcjonalnie: raport weryfikacji (Markdown)")
    p.add_argument("--pozwol-usunac", action="store_true",
                   help="zgoda na usunięcie kosztów edycji, których nie ma w pliku (reguła K13)")
    a = p.parse_args()
    return uruchom(a.wejscie.resolve(), a.raport, a.pozwol_usunac)


if __name__ == "__main__":
    sys.exit(main())
