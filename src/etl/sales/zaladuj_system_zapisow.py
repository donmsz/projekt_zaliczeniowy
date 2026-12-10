"""S01-08, S01-09 | Ładowanie: system zapisów i sprzedaży -> staging.sz_*

Użycie (z katalogu głównego repozytorium):
    python src/etl/sales/zaladuj_system_zapisow.py                       # dane z generatora
    python src/etl/sales/zaladuj_system_zapisow.py --wejscie data/sample/system_zapisow

Przebieg:
  1. kontrola obecności plików i zgodności nagłówków z kontraktem (kontrakt.py),
  2. rejestracja ładowania w meta.ladowanie (status 'w_toku'),
  3. dla każdego pliku w osobnej transakcji: TRUNCATE + \\copy (COPY ... HEADER MATCH),
  4. zapis liczby wierszy i sumy SHA-256 pliku w meta.ladowanie_plik,
  5. weryfikacja poprawności importu (weryfikuj_import.py) i zamknięcie ładowania.
Ładowanie jest pełne i idempotentne – ponowne uruchomienie daje ten sam wynik.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.psql import REPO_ROOT, PsqlError, literal, psql, wartosc  # noqa: E402
from sales.kontrakt import PLIKI, ZRODLO  # noqa: E402
from sales import weryfikuj_import  # noqa: E402

DOMYSLNE_WEJSCIE = REPO_ROOT / "data" / "generated" / "system_zapisow"


def sprawdz_pliki(katalog: Path) -> list[str]:
    bledy = []
    for plik, (_, kolumny, _) in PLIKI.items():
        sciezka = katalog / plik
        if not sciezka.exists():
            bledy.append(f"brak pliku {sciezka}")
            continue
        with sciezka.open(encoding="utf-8-sig", newline="") as f:
            naglowek = next(csv.reader(f), [])
        if naglowek != kolumny:
            bledy.append(f"{plik}: nagłówek {naglowek} niezgodny z kontraktem {kolumny}")
    return bledy


def sha256(sciezka: Path) -> str:
    h = hashlib.sha256()
    with sciezka.open("rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def policz_wiersze(sciezka: Path) -> int:
    with sciezka.open(encoding="utf-8-sig", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def zaladuj_plik(id_ladowania: int, sciezka: Path, tabela: str, kolumny: list[str]) -> int:
    dane = sciezka.read_bytes()
    if dane.startswith(b"\xef\xbb\xbf"):  # BOM z Excela
        dane = dane[3:]
    psql(
        f"SET LOCAL edupro.id_ladowania = '{id_ladowania}'",
        f"TRUNCATE {tabela}",
        f"\\copy {tabela} ({', '.join(kolumny)}) FROM pstdin "
        "WITH (FORMAT csv, HEADER match, DELIMITER ',', ENCODING 'UTF8')",
        stdin=dane,
        jedna_transakcja=True,
    )
    return int(wartosc(f"SELECT count(*) FROM {tabela} WHERE _id_ladowania = {id_ladowania}"))


def etap(id_ladowania: int, nazwa: str, status: str, komunikat: str = "", wiersze: dict | None = None) -> None:
    """Zapisuje / aktualizuje etap przetwarzania w meta.ladowanie_etap."""
    wiersze_sql = literal(json.dumps(wiersze, ensure_ascii=False)) + "::jsonb" if wiersze else "NULL"
    koniec = "NULL" if status == "w_toku" else "now()"
    psql("INSERT INTO meta.ladowanie_etap (id_ladowania, etap, status, zakonczono, wiersze, komunikat) VALUES "
         f"({id_ladowania}, {literal(nazwa)}, '{status}', {koniec}, {wiersze_sql}, {literal(komunikat)}) "
         "ON CONFLICT (id_ladowania, etap) DO UPDATE SET status = EXCLUDED.status, "
         "zakonczono = EXCLUDED.zakonczono, wiersze = EXCLUDED.wiersze, komunikat = EXCLUDED.komunikat")


def zamknij_ladowanie(id_ladowania: int, ok: bool, komunikat: str) -> None:
    psql(f"UPDATE meta.ladowanie SET status = '{'sukces' if ok else 'blad'}', zakonczono = now(), "
         f"komunikat = {literal(komunikat[:2000])} WHERE id_ladowania = {id_ladowania}")


def zaladuj_staging(katalog: Path, raport: Path | None = None) -> tuple[int | None, int]:
    """Ładuje pliki do staging i weryfikuje import.

    Zwraca (id_ladowania, liczba_bledow). id_ladowania = None, gdy pliki nie spełniają kontraktu.
    Nie zamyka ładowania w meta.ladowanie – robi to wywołujący (main lub etl_sprzedaz.py).
    """
    bledy = sprawdz_pliki(katalog)
    if bledy:
        print("Nie można rozpocząć ładowania:\n  - " + "\n  - ".join(bledy), file=sys.stderr)
        return None, len(bledy)

    try:
        wzgledny = katalog.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        wzgledny = katalog.as_posix()
    id_ladowania = int(wartosc(
        "INSERT INTO meta.ladowanie (zrodlo, katalog_wejscia) "
        f"VALUES ({literal(ZRODLO)}, {literal(wzgledny)}) RETURNING id_ladowania"
    ))
    print(f"Ładowanie #{id_ladowania}: źródło '{ZRODLO}', katalog {wzgledny}")

    etap(id_ladowania, "staging", "w_toku")
    licznosci = {}
    try:
        for plik, (tabela, kolumny, _) in PLIKI.items():
            sciezka = katalog / plik
            w_pliku = policz_wiersze(sciezka)
            zaladowane = zaladuj_plik(id_ladowania, sciezka, tabela, kolumny)
            psql(
                "INSERT INTO meta.ladowanie_plik (id_ladowania, plik, tabela_docelowa, sha256, "
                "wiersze_w_pliku, wiersze_zaladowane) VALUES "
                f"({id_ladowania}, {literal(plik)}, {literal(tabela)}, {literal(sha256(sciezka))}, "
                f"{w_pliku}, {zaladowane})"
            )
            licznosci[tabela] = zaladowane
            print(f"  {plik:<16} -> {tabela:<24} {zaladowane:>8} wierszy")
    except PsqlError as e:
        etap(id_ladowania, "staging", "blad", str(e)[:2000])
        zamknij_ladowanie(id_ladowania, False, str(e))
        print(f"[BŁĄD] {e}", file=sys.stderr)
        return id_ladowania, 1
    etap(id_ladowania, "staging", "sukces", wiersze=licznosci)

    etap(id_ladowania, "weryfikacja_importu", "w_toku")
    liczba_bledow = weryfikuj_import.weryfikuj(id_ladowania, katalog, raport)
    etap(id_ladowania, "weryfikacja_importu", "sukces" if liczba_bledow == 0 else "blad",
         "OK" if liczba_bledow == 0 else f"niespełnione reguły: {liczba_bledow}")
    return id_ladowania, liczba_bledow


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                        help=f"katalog z plikami CSV (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    parser.add_argument("--raport", type=Path,
                        help="opcjonalnie: ścieżka pliku Markdown z raportem weryfikacji importu")
    args = parser.parse_args()

    id_ladowania, liczba_bledow = zaladuj_staging(args.wejscie.resolve(), args.raport)
    if id_ladowania is None:
        return 2
    komunikat = "weryfikacja OK" if liczba_bledow == 0 else f"niespełnione reguły weryfikacji: {liczba_bledow}"
    zamknij_ladowanie(id_ladowania, liczba_bledow == 0, komunikat)
    print(f"\nŁadowanie #{id_ladowania} zakończone: {'sukces' if liczba_bledow == 0 else 'blad'} ({komunikat})")
    return 0 if liczba_bledow == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
