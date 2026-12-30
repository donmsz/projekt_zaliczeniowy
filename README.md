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
- **Raport Power BI:** jeszcze nieopublikowany; projekt w formacie tekstowym jest w katalogu [`bi/`](bi/)
- **Metryki SCRUM (burndown, velocity):** [`docs/scrum/metrics/`](docs/scrum/metrics/README.md)
- **Notatki ze sprintów:** [Sprint 0](docs/scrum/sprints/sprint-0.md), [Sprint 1](docs/scrum/sprints/sprint-1.md), [Sprint 2](docs/scrum/sprints/sprint-2.md)

## Stan projektu (30.12.2026)

| Obszar | Gotowe w `main` | W trakcie lub zaplanowane |
|---|---|---|
| Architektura | diagramy C4, ERD, Data Lineage, 4 ADR | – |
| Dane syntetyczne | sprzedaż, CRM, harmonogram, koszty, ankiety, plan sprzedaży, zdarzenia LMS | – |
| ETL | sprzedaż | koszty (`S01-11`, w recenzji), LMS (`S01-10`) |
| Hurtownia | warstwy staging, core i mart, SCD2 dla kursu | – |
| Raporty | model Power BI z KPI przychodów i zapisów, [słownik KPI](docs/architecture/slownik-kpi.md) | prototyp raportu (`S01-18`, w recenzji), pozostałe KPI i dashboardy |

## Stos technologiczny

- **Integracja i generator danych:** Python 3 (skrypty ETL/ELT)
- **Hurtownia danych:** PostgreSQL (warstwy `staging` → `core` → `mart`)
- **Warstwa semantyczna i raportowanie:** Power BI Desktop (projekt `PBIP` / `TMDL`)

Uzasadnienie decyzji: [rekordy ADR](docs/architecture/adr/README.md).

## Struktura repozytorium

    docs/
      analysis/        mapa interesariuszy, katalog wymagań, MoSCoW, traceability
        interviews/    notatki z wywiadów i warsztatów
      architecture/    opis warstw hurtowni, kontrakt danych źródłowych, słownik danych i KPI
        adr/           rekordy decyzji architektonicznych (min. 4 ADR)
        diagrams/      diagramy C4 (Context, Container), ERD, Data Lineage
      scrum/           Team Agreement, DoR/DoD, konfiguracja Trello
        metrics/       burndown i velocity: dane CSV, skrypt i wykresy
        sprints/       notatki ze sprintów (plik na sprint)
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
      generator/       testy generatora danych (bez bazy danych)
      data_quality/    reguły i testy jakości danych (min. 10)
    bi/                model i raporty Power BI w formacie tekstowym (PBIP/TMDL)

## Uruchomienie

_Pełna instrukcja odtworzenia środowiska (NFR-05) powstanie w zadaniu `S01-28`. Poniżej stan po `S01-14`._

1. Wymagania wstępne: Python 3.11+, Docker (lub PostgreSQL 16 z klientem `psql`), Power BI Desktop.
2. Konfiguracja i baza danych:

        cp .env.example .env
        docker compose up -d
        python src/warehouse/utworz_struktury.py

3. Przepływ danych przez warstwy hurtowni: pliki → staging → core → mart (próbka z repozytorium, docelowo dane z generatora `S01-07a`):

        python src/etl/uruchom_przeplyw.py --wejscie data/sample/system_zapisow

   Opis warstw: [`docs/architecture/warstwy-hurtowni.md`](docs/architecture/warstwy-hurtowni.md).

4. Szczegóły, wariant bez Dockera i kontrola wyniku: [`src/warehouse/README.md`](src/warehouse/README.md).
5. Generator danych (`src/generator/`), testy jakości (`tests/data_quality/`) i raporty (`bi/`) – _w przygotowaniu_.

## Zasady pracy

Zobacz [CONTRIBUTING.md](CONTRIBUTING.md), [Team Agreement](docs/scrum/team-agreement.md) oraz [DoR i DoD](docs/scrum/dor-dod.md).
