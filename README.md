# EduPro Analytics

Projekt zaliczeniowy: rozwiązanie analityczne dla firmy szkoleniowej **EduPro** – od źródeł danych do dashboardów biznesowych, realizowane w metodyce SCRUM z priorytetyzacją MoSCoW.

## Zespół (Grupa 2)

| Osoba | Rola w SCRUM | Obszary techniczne (min. 2) |
| :--- | :--- | :--- |
| **Kamil Zbylut** | Product Owner | Backlog i MoSCoW, architektura (C4), analiza BI i KPI |
| **Michał Szymański** | Scrum Master | Proces SCRUM i metryki, architektura danych, SQL/hurtownia |
| **Yurii Patsora** | Developer | Architektura i ADR, analiza wymagań, konfiguracja repo/Trello, wsparcie i Code Review |
| **Filip Pocentek** | Developer | Modelowanie hurtowni danych (ERD, SCD2), SQL, testy danych |
| **Jan Rojewski** | Developer | Python, generator danych i ETL, raportowanie BI |

## Linki

- **Tablica Trello:** [https://trello.com/b/BKMZIot8/edupro-analytics](https://trello.com/b/BKMZIot8/edupro-analytics)
- **Opublikowane raporty (Power BI):** _do uzupełnienia w Sprincie 2_
- **Arkusz metryk SCRUM:** _do uzupełnienia (link do arkusza Burndown / Burnup / Velocity)_

## Stos technologiczny (Sprint 1)

- **Integracja i generator danych:** Python 3 (skrypty ETL/ELT)
- **Hurtownia danych:** PostgreSQL (warstwy `staging` → `core` → `mart`)
- **Warstwa semantyczna i raportowanie:** Power BI Desktop (projekt `PBIP` / `TMDL`)

Szczegółowe uzasadnienie decyzji znajduje się w `docs/architecture/adr/` (zadanie `S01-03`).

## Struktura repozytorium

    docs/
      analysis/        mapa interesariuszy, katalog wymagań, MoSCoW, traceability
        interviews/    notatki z wywiadów i warsztatów
      architecture/    opis warstw hurtowni, kontrakt danych źródłowych, słownik danych i KPI
        adr/           rekordy decyzji architektonicznych (min. 4 ADR)
        diagrams/      diagramy C4 (Context, Container), ERD, Data Lineage
      scrum/           Team Agreement, DoR/DoD, konfiguracja Trello, metryki
        sprints/       notatki z Planning, Daily, Review, Retro (folder na sprint)
      tests/           raporty weryfikacji importu i przepływu, testy jakości, uzgodnienie ze źródłem, test użyteczności
    data/
      raw/             dane źródłowe (pliki wygenerowane lokalnie, wyłączone z Git)
      generated/       wynik generatora danych syntetycznych (wyłączony z Git)
      sample/          mała fikcyjna próbka danych w repo – do testów ETL bez generatora
    src/
      generator/       generator danych syntetycznych (min. 24 mies., 500 tys. zdarzeń LMS)
      etl/             ekstrakcja i ładowanie: sales, lms, finance, surveys; uruchom_przeplyw.py – cały przepływ
      warehouse/       DDL i transformacje: staging → core → mart (+ meta: dziennik ładowań)
    tests/
      etl/             testy automatyczne procesów ETL i przepływu przez warstwy
      data_quality/    reguły i testy jakości danych (min. 10)
    bi/                model i raporty Power BI w formacie tekstowym (PBIP/TMDL)

## Uruchomienie od zera

Instrukcja odtwarza całe rozwiązanie na czystym komputerze: baza, dane, hurtownia, raport (S01-28, NFR-05).
Cel: **poniżej 2 godzin**, z czego większość to instalacja narzędzi; kroki 2–7 zajęły w próbie ok. 2 minut
([przebieg próby](docs/tests/S01-28-proba-odtworzenia.md)).

Polecenia wykonujemy w katalogu głównym repozytorium. Na Windowsie używamy **PowerShella**, a zamiast `python` może być potrzebne `py`.

### 1. Narzędzia

| Narzędzie | Do czego | Sprawdzenie |
|---|---|---|
| [Git](https://git-scm.com/downloads) | pobranie repozytorium | `git --version` |
| [Python](https://www.python.org/downloads/) 3.11 lub nowszy | generator i ETL (bez dodatkowych pakietów) | `python --version` |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Linux: Docker Engine z Compose v2) | PostgreSQL 16 | `docker compose version` |
| [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) – tylko Windows | raport | – |

Docker musi być uruchomiony. Klient `psql` nie jest potrzebny – skrypty użyją tego z kontenera.
Wariant z lokalnym PostgreSQL 16 zamiast Dockera: [`src/warehouse/README.md`](src/warehouse/README.md).

### 2. Repozytorium i konfiguracja

    git clone https://github.com/donmsz/projekt_zaliczeniowy.git
    cd projekt_zaliczeniowy
    cp .env.example .env

W PowerShellu ostatnie polecenie to `Copy-Item .env.example .env`. Plik `.env` nie trafia do repozytorium.

| Zmienna | Domyślnie | Kiedy zmienić |
|---|---|---|
| `PGHOST` | `localhost` | baza na innym komputerze |
| `PGPORT` | `5432` | port jest zajęty, np. przez lokalny PostgreSQL → `55432` |
| `PGDATABASE`, `PGUSER` | `edupro` | zwykle bez zmian |
| `PGPASSWORD` | `edupro_local` | hasło lokalne; zmienić **przed** pierwszym startem bazy |
| `EDUPRO_PSQL` | (puste) | własne polecenie `psql`, zwykle niepotrzebne |

### 3. Baza danych

    docker compose up -d --wait
    python src/warehouse/utworz_struktury.py

Oczekiwany wynik: kontener `edupro-postgres` w stanie `Healthy`, potem `[OK]` przy każdym skrypcie SQL.

### 4. Generowanie danych

    python src/generator/generuj_sprzedaz.py
    python src/generator/generuj_finanse_ankiety.py

Kolejność jest ważna: koszty powstają na podstawie edycji i zapisów. Pliki trafiają do `data/generated/`
(480 edycji, 28 035 zapisów). Stałe ziarno losowe daje każdemu te same dane.

### 5. Import danych do hurtowni

    python src/etl/uruchom_przeplyw.py
    python src/etl/finance/etl_finanse.py

Pierwsze polecenie ładuje sprzedaż (staging → core → mart), drugie przypisuje koszty do edycji, więc musi być drugie.
Oba powinny zakończyć się słowem `sukces`. Można je bezpiecznie powtarzać.

### 6. Kontrola wyniku

    python src/etl/uzgodnij_ze_zrodlem.py

Oczekiwany wynik: `ZGODNE`, przekroczenia tolerancji: 0, liczba zapisów 28035, przychód netto 42 149 898.46 zł.
Podgląd danych: `docker compose exec db psql -U edupro -d edupro -c "SELECT * FROM meta.v_ostatnie_ladowania"`.

### 7. Testy automatyczne (opcjonalnie)

Testy ładują małą próbkę i **nadpisują dane**, dlatego uruchamiamy je na osobnej bazie:

    docker compose exec db createdb -U edupro edupro_test

    # Linux / macOS
    export EDUPRO_PSQL="docker compose exec -T db psql -U edupro -d edupro_test"
    # Windows PowerShell
    $env:EDUPRO_PSQL = "docker compose exec -T db psql -U edupro -d edupro_test"

`EDUPRO_PSQL` ma pierwszeństwo przed `PGDATABASE` i przed wpisem w `.env`, dlatego ustawiamy właśnie tę zmienną.
**Przed testami sprawdź, z jaką bazą łączą się skrypty.** Wynik musi brzmieć `edupro_test`:

    python -c "import sys; sys.path.insert(0, 'src/etl'); from common.psql import wartosc; print(wartosc('SELECT current_database()'))"

Dopiero wtedy:

    python src/warehouse/utworz_struktury.py
    python -m unittest discover -s tests/etl -t .

Na koniec wróć do głównej bazy: `unset EDUPRO_PSQL` (PowerShell: `Remove-Item Env:EDUPRO_PSQL`) albo zamknij terminal.

### 8. Raport Power BI

1. Otwórz `bi/Raport.pbip` w Power BI Desktop. Jeżeli pliku nie ma, pobierz prototyp raportu z gałęzi zadania #38:
   `git checkout origin/feat/38-prototyp-power-bi -- bi`.
2. Wybierz **Odśwież**. Przy pytaniu o dane logowania wskaż zakładkę **Baza danych**, użytkownik `edupro`, hasło z `.env`.
   Jeżeli pojawi się pytanie o połączenie nieszyfrowane, zaakceptuj je – baza działa lokalnie.
3. Model łączy się z `localhost:5432`, baza `edupro`. Po zmianie `PGPORT` popraw adres w
   **Przekształć dane → Ustawienia źródła danych → Zmień źródło**, np. na `localhost:55432`.
4. Porównaj przychód netto i liczbę opłaconych zapisów z wynikiem kroku 6.

### Najczęstsze problemy

| Objaw | Rozwiązanie |
|---|---|
| `port is already allocated` | ustaw inny `PGPORT` w `.env` i powtórz krok 3 |
| `container name "/edupro-postgres" is already in use` | baza działa już z innej kopii repozytorium – zatrzymaj ją tam: `docker compose down` |
| `Cannot connect to the Docker daemon` | uruchom Docker Desktop i poczekaj na jego start |
| `password authentication failed` | hasło zmieniono po pierwszym starcie bazy – przywróć poprzednie albo zacznij od nowa (niżej) |
| `Nie można rozpocząć ładowania: brak pliku` | najpierw krok 4 |
| koszty: `K13-utrata` niespełniona | w pliku brakuje edycji, które mają już koszty – plik jest niepełny; zamierzone usunięcie: `--pozwol-usunac` |
| koszty: `K07-edycja` niespełniona | koszty i sprzedaż pochodzą z różnych zbiorów – powtórz kroki 4 i 5 |

Zatrzymanie bazy: `docker compose down`. Start od nowa: `docker compose down -v` – **usuwa wszystkie dane z bazy**,
potem kroki 3–6.

## Zasady pracy

Zobacz [CONTRIBUTING.md](CONTRIBUTING.md), [Team Agreement](docs/scrum/team-agreement.md) oraz [DoR i DoD](docs/scrum/dor-dod.md).
