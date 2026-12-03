"""S01-08 | Pierwsze ładowanie: system zapisów i sprzedaży -> staging.sz_*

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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wejscie", type=Path, default=DOMYSLNE_WEJSCIE,
                        help=f"katalog z plikami CSV (domyślnie {DOMYSLNE_WEJSCIE.relative_to(REPO_ROOT)})")
    parser.add_argument("--raport", type=Path,
                        help="opcjonalnie: ścieżka pliku Markdown z raportem weryfikacji importu")
    args = parser.parse_args()
    katalog = args.wejscie.resolve()

    bledy = sprawdz_pliki(katalog)
    if bledy:
        print("Nie można rozpocząć ładowania:\n  - " + "\n  - ".join(bledy), file=sys.stderr)
        return 2

    try:
        wzgledny = katalog.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        wzgledny = katalog.as_posix()
    id_ladowania = int(wartosc(
        "INSERT INTO meta.ladowanie (zrodlo, katalog_wejscia) "
        f"VALUES ({literal(ZRODLO)}, {literal(wzgledny)}) RETURNING id_ladowania"
    ))
    print(f"Ładowanie #{id_ladowania}: źródło '{ZRODLO}', katalog {wzgledny}")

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
            print(f"  {plik:<16} -> {tabela:<24} {zaladowane:>8} wierszy")
    except PsqlError as e:
        psql(f"UPDATE meta.ladowanie SET status = 'blad', zakonczono = now(), "
             f"komunikat = {literal(str(e)[:2000])} WHERE id_ladowania = {id_ladowania}")
        print(f"[BŁĄD] {e}", file=sys.stderr)
        return 1

    liczba_bledow = weryfikuj_import.weryfikuj(id_ladowania, katalog, args.raport)
    status = "sukces" if liczba_bledow == 0 else "blad"
    komunikat = "weryfikacja OK" if liczba_bledow == 0 else f"niespełnione reguły weryfikacji: {liczba_bledow}"
    psql(f"UPDATE meta.ladowanie SET status = '{status}', zakonczono = now(), "
         f"komunikat = {literal(komunikat)} WHERE id_ladowania = {id_ladowania}")
    print(f"\nŁadowanie #{id_ladowania} zakończone: {status} ({komunikat})")
    return 0 if liczba_bledow == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
