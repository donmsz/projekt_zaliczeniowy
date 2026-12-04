"""Wspólne narzędzia ETL EduPro: konfiguracja połączenia i wywoływanie psql.

Skrypty sprintu 1 komunikują się z PostgreSQL przez klienta ``psql`` (instalowanego
razem z PostgreSQL 16 lub dostępnego w kontenerze Dockera). Dzięki temu pierwsze
ładowanie nie wymaga instalowania żadnych pakietów Pythona – wystarcza biblioteka
standardowa (NFR-05). Masowe ładowanie odbywa się poleceniem ``\\copy`` (COPY),
zgodnie z ADR-002. Odstępstwo od ADR-002 (psql zamiast psycopg) opisano
w src/warehouse/README.md.

Wybór klienta psql (w tej kolejności):
  1. EDUPRO_PSQL – pełne polecenie psql z .env, np.
     ``docker compose exec -T db psql -U edupro -d edupro``,
  2. program ``psql`` z PATH (lokalna instalacja PostgreSQL 16),
  3. psql z kontenera ``db`` z docker-compose.yml (gdy psql nie ma w PATH, a jest Docker).

Parametry połączenia: zmienne PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
ze środowiska lub z pliku ``.env`` w katalogu głównym repozytorium.

Kodowanie: treść SQL (zawierającą polskie znaki) przekazujemy do psql przez
standardowe wejście w UTF-8, a nie w argumentach wiersza poleceń – na Windowsie
argumenty są przekodowywane na stronę kodową konsoli, co psuje polskie znaki.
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
    for linia in sciezka.read_text(encoding="utf-8-sig").splitlines():
        linia = linia.strip()
        if not linia or linia.startswith("#") or "=" not in linia:
            continue
        klucz, wartosc = linia.split("=", 1)
        os.environ.setdefault(klucz.strip(), wartosc.strip().strip('"').strip("'"))


def polecenie_psql() -> list[str]:
    """Zwraca bazowe polecenie psql (lokalne lub z kontenera)."""
    wczytaj_env()
    if os.environ.get("EDUPRO_PSQL"):
        return shlex.split(os.environ["EDUPRO_PSQL"], posix=(os.name != "nt"))
    if shutil.which("psql"):
        return ["psql"]
    if shutil.which("docker"):
        return ["docker", "compose", "-f", str(REPO_ROOT / "docker-compose.yml"),
                "exec", "-T", "-e", "PGCLIENTENCODING=UTF8", "db", "psql",
                "-U", os.environ.get("PGUSER", "edupro"), "-d", os.environ.get("PGDATABASE", "edupro")]
    sys.exit(
        "Nie znaleziono programu psql ani Dockera. Zainstaluj PostgreSQL 16 (klient psql) "
        "albo Docker Desktop, albo ustaw w .env zmienną EDUPRO_PSQL, np.:\n"
        "  EDUPRO_PSQL=docker compose exec -T db psql -U edupro -d edupro"
    )


def psql(
    *polecenia: str,
    plik_sql: Path | None = None,
    stdin: bytes | None = None,
    jedna_transakcja: bool = False,
) -> str:
    """Uruchamia psql i zwraca wynik (tryb bez nagłówków, separator '|').

    Tryb zwykły: ``polecenia`` (instrukcje SQL) albo ``plik_sql`` są wysyłane do psql
    przez standardowe wejście w UTF-8.
    Tryb ładowania (``stdin`` = dane CSV): ``polecenia`` trafiają do argumentów -c
    (muszą być w ASCII), a dane – na standardowe wejście dla ``\\copy ... FROM pstdin``.
    """
    cmd = polecenie_psql() + ["-X", "-q", "-A", "-t", "-F", "|", "-v", "ON_ERROR_STOP=1"]
    if jedna_transakcja:
        cmd.append("-1")
    if stdin is not None:
        if plik_sql is not None:
            raise ValueError("Nie można jednocześnie przekazać plik_sql i stdin")
        for p in polecenia:
            if not p.isascii():
                raise ValueError(f"Polecenie -c musi być w ASCII: {p!r}")
            cmd += ["-c", p]
        wejscie = stdin
    else:
        skrypt = plik_sql.read_bytes() if plik_sql is not None else b""
        if polecenia:
            skrypt += ("\n" + ";\n".join(polecenia) + ";\n").encode("utf-8")
        cmd += ["-f", "-"]
        wejscie = skrypt
    env = os.environ.copy()
    env["PGCLIENTENCODING"] = "UTF8"
    wynik = subprocess.run(cmd, input=wejscie, capture_output=True, env=env, cwd=REPO_ROOT)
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
