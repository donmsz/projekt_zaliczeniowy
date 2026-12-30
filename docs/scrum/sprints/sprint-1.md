# Sprint 1 – architektura i pierwsze dane (23.11–06.12.2026)

> Notatka spisana 30.12.2026 na podstawie Trello i GitHuba. Pola „Do uzupełnienia” wymagają wpisu osób, które były na spotkaniach.

## Planning

- **Cel (karta #96):** Zaprojektować i zatwierdzić architekturę rozwiązania EduPro Analytics (C4, 4 dokumenty ADR, model wymiarowy ERD z SCD2 i tabelą pomostową, Data Lineage) oraz uruchomić bazę PostgreSQL zasilaną pierwszym pakietem danych syntetycznych.
- **Zaplanowano:** 42 SP.

| Zadanie | SP | Ukończone | PR |
|---|---:|---|---|
| S01-01 Diagram C4 Context | 2 | 26.11 | |
| S01-02 Diagram C4 Container | 3 | 26.11 | |
| S01-04 Model wymiarowy hurtowni | 8 | 01.12 | #4 |
| S01-06 Diagram Data Lineage | 3 | 04.12 | #7 |
| S01-08 Konfiguracja hurtowni i pierwsze ładowanie | 5 | 04.12 | #6 |
| S01-03 Dokumenty ADR | 5 | 08.12, po terminie | #5 |
| S01-05 Projekt SCD2 i tabeli pomostowej | 3 | przeniesione | #10 |
| S01-07a/b/c Generator danych | 13 | przeniesione | #12, #18, #16 |

## Wynik

- W terminie **21 z 42 SP (50%)**. Karta celu podaje 26, bo wlicza ADR ukończone 08.12 ([wyjaśnienie](../metrics/README.md)).
- Przeniesiono do Sprintu 2: S01-05 i S01-07a/b/c, razem 16 SP.
- **Odchylenie widoczne w danych:** pracę nad S01-05 zaczęto 01.12, a karty generatora nie wyszły w tym sprincie ze Sprint Backlogu.
- **Powód przeniesienia:** Do uzupełnienia.

![Burndown – Sprint 1](../metrics/burndown-sprint-1.svg)

## Daily, Review, Refinement

- **Daily:** Do uzupełnienia (log z kanału `#daily`).
- **Review – data, uwagi PO i wpływ na backlog:** Do uzupełnienia.
- **Refinement:** Do uzupełnienia. Ślad na Trello: 24.11 podział S01-07 (13 SP) na trzy karty.

## Retrospektywa (Start / Stop / Continue)

- **Sprawdzenie akcji ze Sprintu 0:**
  - PR z Code Review: PR-y #4–#7 mają akceptację innej osoby. PR-y #2 i #3 z 24.11 scaliła inna osoba niż autor, ale bez formalnej recenzji na GitHubie.
  - Podział kart > 8 SP: wykonany 24.11, dzień po starcie sprintu, a nie przed nim.
- **Uwagi zespołu:** Do uzupełnienia.
- **Akcja na Sprint 2:** Do uzupełnienia. Propozycja Scrum Mastera: zadania, od których zależą inne (np. generator danych), zaczynamy w pierwszych dniach sprintu.
