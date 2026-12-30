"""S01-08 | Tworzy struktury hurtowni EduPro (schematy, staging, core, meta).

Użycie (z katalogu głównego repozytorium):
    python src/warehouse/utworz_struktury.py

Skrypty SQL są idempotentne – ponowne uruchomienie nie usuwa danych.
Kolejność wykonywania określa lista SKRYPTY poniżej.
"""
from __future__ import annotations

import sys
from pathlib import Path

KATALOG = Path(__file__).resolve().parent
sys.path.insert(0, str(KATALOG.parent / "etl"))

from common.psql import PsqlError, psql  # noqa: E402

SKRYPTY = [
    "01_schematy.sql",
    "meta/01_dziennik_ladowan.sql",
    "meta/02_etapy_ladowania.sql",
    "staging/01_system_zapisow.sql",
    "staging/02_finanse.sql",
    "core/01_wymiary.sql",
    "core/02_fakty.sql",
    "core/03_dane_referencyjne.sql",
    "core/04_rozszerzenie_sprzedazy.sql",
    "core/05_rozszerzenie_finanse.sql",
    "meta/03_weryfikacja_przeplywu.sql",
    "mart/01_struktury.sql",
]
# Skrypty zasilające (core/10_*.sql, mart/20_*.sql) NIE są tu uruchamiane –
# wywołują je procesy ETL (src/etl/...).


def main() -> int:
    for nazwa in SKRYPTY:
        try:
            psql(plik_sql=KATALOG / nazwa, jedna_transakcja=True)
        except PsqlError as e:
            print(f"[BŁĄD] {nazwa}\n{e}", file=sys.stderr)
            return 1
        print(f"[OK]   {nazwa}")

    podsumowanie = psql(
        "SELECT table_schema, count(*) FROM information_schema.tables "
        "WHERE table_schema IN ('staging','core','mart','meta') "
        "GROUP BY table_schema ORDER BY table_schema"
    )
    print("\nObiekty w schematach (tabele + widoki):")
    for wiersz in podsumowanie.splitlines():
        schemat, liczba = wiersz.split("|")
        print(f"  {schemat:<8} {liczba}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
