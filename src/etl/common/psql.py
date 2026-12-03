"""Wspólne narzędzia ETL EduPro: konfiguracja połączenia i wywoływanie psql.

Skrypty sprintu 1 komunikują się z PostgreSQL przez klienta ``psql`` (instalowanego
razem z PostgreSQL 16 lub dostępnego w kontenerze Dockera). Dzięki temu pierwsze
ładowanie nie wymaga instalowania żadnych pakietów Pythona – wystarcza biblioteka
standardowa (NFR-05). Masowe ładowanie odbywa się poleceniem ``\\copy`` (COPY),
zgodnie z ADR-002.

Konfiguracja połączenia (w tej kolejności):
  1. zmienne środowiskowe PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD,
  2. plik ``.env`` w katalogu głównym repozytorium (wzór: ``.env.example``),
  3. opcjonalnie EDUPRO_PSQL – pełne polecenie psql, np.
     ``docker compose exec -T db psql -U edupro -d edupro``.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


class PsqlError(RuntimeError):
    """Błąd zwrócony przez psql (niezerowy kod wyjścia)."""


def wczytaj_env(sciezka: Path = REPO_ROOT / ".env") -> None:
    """Wczytuje proste pary KLUCZ=WARTOŚĆ z pliku .env (nie nadpisuje istniejących zmiennych)."""
    if not sciezka.exists():
        return
    for linia in sciezka.read_text(encoding="utf-8").splitlines():
        linia = linia.strip()
        if not linia or linia.startswith("#") or "=" not in linia:
            continue
        klucz, wartosc = linia.split("=", 1)
        os.environ.setdefault(klucz.strip(), wartosc.strip().strip('"').strip("'"))


def polecenie_psql() -> list[str]:
    """Zwraca bazowe polecenie psql (lokalne lub z kontenera)."""
    wczytaj_env()
    if os.environ.get("EDUPRO_PSQL"):
        return shlex.split(os.environ["EDUPRO_PSQL"])
    if shutil.which("psql") is None:
        sys.exit(
            "Nie znaleziono programu psql. Zainstaluj PostgreSQL 16 (klient psql) "
            "albo ustaw w .env zmienną EDUPRO_PSQL, np.:\n"
            "  EDUPRO_PSQL=docker compose exec -T db psql -U edupro -d edupro"
        )
    return ["psql"]


def psql(
    *polecenia: str,
    plik_sql: Path | None = None,
    stdin: bytes | None = None,
    jedna_transakcja: bool = False,
    zmienne: dict[str, str] | None = None,
) -> str:
    """Uruchamia psql i zwraca wynik (tryb bez nagłówków, separator '|').

    ``polecenia`` – kolejne polecenia SQL / metapolecenia (przekazywane jako -c),
    ``plik_sql``  – skrypt SQL do wykonania (przekazywany przez stdin, więc działa
                    także dla psql uruchomionego w kontenerze),
    ``stdin``     – dane dla ``\\copy ... FROM pstdin``.
    """
    cmd = polecenie_psql() + ["-X", "-q", "-A", "-t", "-F", "|", "-v", "ON_ERROR_STOP=1"]
    if jedna_transakcja:
        cmd.append("-1")
    for nazwa, wartosc in (zmienne or {}).items():
        cmd += ["-v", f"{nazwa}={wartosc}"]
    for p in polecenia:
        cmd += ["-c", p]
    if plik_sql is not None:
        if stdin is not None:
            raise ValueError("Nie można jednocześnie przekazać plik_sql i stdin")
        cmd += ["-f", "-"]
        stdin = plik_sql.read_bytes()
    wynik = subprocess.run(cmd, input=stdin, capture_output=True, env=os.environ.copy())
    if wynik.returncode != 0:
        raise PsqlError(wynik.stderr.decode("utf-8", errors="replace").strip())
    return wynik.stdout.decode("utf-8", errors="replace").strip()


def wartosc(sql: str) -> str:
    """Zwraca pojedynczą wartość zapytania SQL."""
    wynik = psql(sql)
    return wynik.splitlines()[0] if wynik else ""


def literal(tekst: str) -> str:
    """Bezpieczny literał tekstowy SQL (podwojenie apostrofów)."""
    return "'" + tekst.replace("'", "''") + "'"
