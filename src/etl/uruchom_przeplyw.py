"""S01-14 | Pełny przepływ danych przez warstwy hurtowni: pliki -> staging -> core -> mart.

Użycie (z katalogu głównego repozytorium):
    python src/etl/uruchom_przeplyw.py --wejscie data/sample/system_zapisow
    python src/etl/uruchom_przeplyw.py                       # dane z generatora (data/generated/...)

Etapy (zapisywane w meta.ladowanie_etap, podgląd: SELECT * FROM meta.v_przebieg_ostatniego_ladowania):
  1. staging                – pliki CSV -> staging.sz_* (S01-08)
  2. weryfikacja_importu    – reguły W01–W10; błąd zatrzymuje przepływ, core i mart bez zmian
  3. core                   – oczyszczone, zintegrowane dane w modelu wymiarowym (S01-09)
  4. mart                   – tabele faktów i wymiarów dla Power BI (src/warehouse/mart/20_odswiez_mart.sql)
  5. weryfikacja_przeplywu  – reguły P01–P09: zgodność liczności, kwot i statusów w 3 warstwach

Każdy etap zapisujący dane działa w jednej transakcji; ponowne uruchomienie daje ten sam wynik.
Kod wyjścia: 0 = sukces, 1 = błąd etapu lub weryfikacji, 2 = pliki niezgodne z kontraktem.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common.psql import REPO_ROOT, PsqlError, psql  # noqa: E402
from sales import etl_sprzedaz  # noqa: E402
from sales.zaladuj_system_zapisow import DOMYSLNE_WEJSCIE, etap, zamknij_ladowanie  # noqa: E402
import weryfikuj_przeplyw  # noqa: E402

SQL_MART = REPO_ROOT / "src" / "warehouse" / "mart" / "20_odswiez_mart.sql"
TABELE_MART = ["mart.dim_data", "mart.dim_kurs", "mart.dim_format", "mart.dim_lokalizacja", "mart.dim_edycja",
               "mart.dim_klient", "mart.dim_uczestnik", "mart.dim_zamowienie", "mart.dim_rabat",
               "mart.fact_zapisy", "mart.fact_szkolenia"]


def odswiez_mart() -> dict[str, int]:
    psql(SQL_MART.read_text(encoding="utf-8"), jedna_transakcja=True)
    return etl_sprzedaz.licznosci(TABELE_MART)


def uruchom(katalog: Path, raport_importu: Path | None = None, raport_przeplywu: Path | None = None) -> int:
    id_ladowania, kod = etl_sprzedaz.uruchom(katalog, raport_importu)
    if id_ladowania is None or kod != 0:
        if id_ladowania is not None:
            etap(id_ladowania, "mart", "pominiety", "wcześniejszy etap nie powiódł się – mart bez zmian")
        return kod

    etap(id_ladowania, "mart", "w_toku")
    try:
        stan = odswiez_mart()
    except PsqlError as e:
        etap(id_ladowania, "mart", "blad", str(e)[:2000])
        zamknij_ladowanie(id_ladowania, False, f"mart: {e}")
        print(f"[BŁĄD] odświeżenie mart: {e}", file=sys.stderr)
        return 1
    etap(id_ladowania, "mart", "sukces", wiersze=stan)
    print("\nStan warstwy mart po odświeżeniu:")
    for t, n in stan.items():
        print(f"  {t:<24} {n:>8}")

    etap(id_ladowania, "weryfikacja_przeplywu", "w_toku")
    reguly = weryfikuj_przeplyw.sprawdz()
    weryfikuj_przeplyw.zapisz(id_ladowania, reguly)
    weryfikuj_przeplyw.wypisz(reguly)
    bledy = sum(not x[-1] for x in reguly)
    etap(id_ladowania, "weryfikacja_przeplywu", "sukces" if bledy == 0 else "blad",
         "OK" if bledy == 0 else f"niespełnione reguły: {bledy}")
    if raport_przeplywu:  # po zamknięciu etapu, aby raport pokazał jego końcowy status
        raport_przeplywu.parent.mkdir(parents=True, exist_ok=True)
        raport_przeplywu.write_text(weryfikuj_przeplyw.raport_md(id_ladowania, reguly), encoding="utf-8")
        print(f"\nRaport zapisano: {raport_przeplywu}")
    zamknij_ladowanie(id_ladowania, bledy == 0,
                      "staging → core → mart OK" if bledy == 0 else f"weryfikacja przepływu: {bledy} błędów")
    print(f"\nŁadowanie #{id_ladowania} zakończone: {'sukces' if bledy == 0 else 'blad'} (staging → core → mart)")
    return 0 if bledy == 0 else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                   help=f"katalog z plikami CSV (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    p.add_argument("--raport-importu", type=Path, help="raport weryfikacji importu (Markdown)")
    p.add_argument("--raport-przeplywu", type=Path, help="raport weryfikacji przepływu (Markdown)")
    a = p.parse_args()
    return uruchom(a.wejscie.resolve(), a.raport_importu, a.raport_przeplywu)


if __name__ == "__main__":
    sys.exit(main())
