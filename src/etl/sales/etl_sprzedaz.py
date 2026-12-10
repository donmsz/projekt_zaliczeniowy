"""S01-09 | Proces ETL danych sprzedażowych: system zapisów -> staging -> core.

Użycie (z katalogu głównego repozytorium):
    python src/etl/sales/etl_sprzedaz.py --wejscie data/sample/system_zapisow
    python src/etl/sales/etl_sprzedaz.py                        # dane z generatora (data/generated/...)

Etapy (każdy zapisywany w meta.ladowanie_etap):
  1. staging              – kontrola kontraktu plików, TRUNCATE + COPY 8 plików (zaladuj_system_zapisow.py),
  2. weryfikacja_importu  – reguły W01–W10; przy błędzie proces się zatrzymuje, core pozostaje bez zmian,
  3. core                 – jedna transakcja SQL: src/warehouse/core/10_zasil_z_systemu_zapisow.sql
                            (UPSERT wymiarów, zamówień, rabatów, faktów zapisów i szkoleń).

Proces można uruchamiać wielokrotnie: staging jest ładowany od nowa, a core aktualizowany
po kluczach biznesowych, więc ponowne uruchomienie na tych samych danych daje ten sam stan hurtowni.
Kod wyjścia: 0 = sukces, 1 = błąd ładowania lub weryfikacji, 2 = pliki niezgodne z kontraktem.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.psql import REPO_ROOT, PsqlError, psql  # noqa: E402
from sales.zaladuj_system_zapisow import (  # noqa: E402
    DOMYSLNE_WEJSCIE, etap, zaladuj_staging, zamknij_ladowanie,
)

SQL_CORE = REPO_ROOT / "src" / "warehouse" / "core" / "10_zasil_z_systemu_zapisow.sql"
TABELE_CORE = ["core.dim_kurs", "core.dim_edycja", "core.dim_klient", "core.dim_uczestnik", "core.dim_lokalizacja",
               "core.dim_rabat", "core.dim_zamowienie", "core.fact_zapisy", "core.fact_szkolenia"]


def licznosci(tabele: list[str]) -> dict[str, int]:
    sql = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM {t}" for t in tabele)
    return {t: int(n) for t, n in (w.split("|") for w in psql(sql).splitlines())}


def zasil_core(id_ladowania: int) -> dict[str, int]:
    psql(f"SET LOCAL edupro.id_ladowania = '{id_ladowania}'",
         SQL_CORE.read_text(encoding="utf-8"), jedna_transakcja=True)
    return licznosci(TABELE_CORE)


def podsumowanie_sprzedazy() -> str:
    """Rozbicie załadowanych zapisów: B2B/B2C × opłacone/anulowane (kryteria S01-09)."""
    wynik = psql(
        "SELECT z.typ_zamowienia, count(*), "
        "       count(*) FILTER (WHERE f.czy_oplacony), count(*) FILTER (WHERE f.czy_anulowany), "
        "       count(*) FILTER (WHERE NOT f.czy_oplacony AND NOT f.czy_anulowany), "
        "       sum(f.kwota_netto), sum(f.kwota_zwrotu), count(DISTINCT f.id_zamowienia) "
        "FROM core.fact_zapisy f JOIN core.dim_zamowienie z USING (id_zamowienia) "
        "GROUP BY z.typ_zamowienia ORDER BY 1")
    linie = [f"  {'typ':<4} {'zamówienia':>10} {'zapisy':>7} {'opłacone':>9} {'anulowane':>10} "
             f"{'oczekujące':>11} {'netto [zł]':>13} {'zwroty [zł]':>12}"]
    for w in wynik.splitlines():
        typ, n, opl, anul, ocz, netto, zwr, zam = w.split("|")
        linie.append(f"  {typ:<4} {zam:>10} {n:>7} {opl:>9} {anul:>10} {ocz:>11} {float(netto):>13,.2f} {float(zwr):>12,.2f}")
    return "\n".join(linie)


def uruchom(katalog: Path, raport: Path | None = None) -> tuple[int | None, int]:
    """Etapy 1–3. Zwraca (id_ladowania, kod_wyjscia). Ładowanie zamyka tylko przy błędzie."""
    id_ladowania, bledy = zaladuj_staging(katalog, raport)
    if id_ladowania is None:
        return None, 2
    if bledy:
        etap(id_ladowania, "core", "pominiety", "weryfikacja importu nie powiodła się – core bez zmian")
        zamknij_ladowanie(id_ladowania, False, f"weryfikacja importu: {bledy} błędów, core bez zmian")
        print(f"\nŁadowanie #{id_ladowania}: weryfikacja importu nie powiodła się – core pozostaje bez zmian.")
        return id_ladowania, 1

    etap(id_ladowania, "core", "w_toku")
    try:
        stan = zasil_core(id_ladowania)
    except PsqlError as e:
        etap(id_ladowania, "core", "blad", str(e)[:2000])
        zamknij_ladowanie(id_ladowania, False, f"core: {e}")
        print(f"[BŁĄD] zasilenie core: {e}", file=sys.stderr)
        return id_ladowania, 1
    etap(id_ladowania, "core", "sukces", wiersze=stan)
    print("\nStan warstwy core po zasileniu:")
    for t, n in stan.items():
        print(f"  {t:<24} {n:>8}")
    print("\nSprzedaż w core (wg typu zamówienia):\n" + podsumowanie_sprzedazy())
    return id_ladowania, 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                   help=f"katalog z plikami CSV (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    p.add_argument("--raport", type=Path, help="opcjonalnie: raport weryfikacji importu (Markdown)")
    a = p.parse_args()
    id_ladowania, kod = uruchom(a.wejscie.resolve(), a.raport)
    if id_ladowania is not None and kod == 0:
        zamknij_ladowanie(id_ladowania, True, "staging + weryfikacja + core OK")
        print(f"\nŁadowanie #{id_ladowania} zakończone: sukces (staging → core)")
    return kod


if __name__ == "__main__":
    sys.exit(main())
