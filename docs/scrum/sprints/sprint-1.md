# Sprint 1 – architektura i pierwsze dane (23.11–06.12.2026)

> Notatka spisana 30.12.2026 na podstawie Trello, GitHuba i relacji Scrum Mastera.

## Planning

- **Spotkanie:** 23.11.2026, cały zespół (5 osób). Zadania podzielono według ról w projekcie.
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
- **Powód przeniesienia:** zespół nie zdążył wykonać tych zadań w sprincie.

![Burndown – Sprint 1](../metrics/burndown-sprint-1.svg)

## Stan prac tydzień po tygodniu

Na spotkaniach omawialiśmy, co zrobiliśmy, co robimy i co jest do zrobienia (informacja od Scrum Mastera). Nie zachował się zapis rozmów, dlatego poniższy stan **odtworzono 30.12.2026 z historii Trello i GitHuba**. Daty to końce tygodni, a nie daty spotkań.

| Stan na | Zrobione w tym tygodniu | W toku | Do zrobienia |
|---|---|---|---|
| 29.11 | S01-01 i S01-02 diagramy C4 (Kamil), podział S01-07 na trzy karty | w Code Review: S01-03 ADR (Yurii), S01-04 model wymiarowy (Filip) | S01-05 (Filip), S01-06 i S01-08 (Michał), S01-07a/c (Yurii), S01-07b (Jan) |
| 06.12 | S01-04 (Filip), S01-06 i S01-08 (Michał) | S01-03 w Code Review (Yurii), S01-05 (Filip) | S01-07a/c (Yurii), S01-07b (Jan) |

## Daily, Review, Refinement

- **Daily:** asynchronicznie na komunikatorze, co kilka dni. Log wiadomości nie jest dołączony.
- **Review:** pokaz dla prowadzącego się nie odbył, więc nie ma uwag PO. Zespół podsumował sprint we własnym gronie i rozmawiał o projekcie.
- **Refinement:** podział S01-07 (13 SP) na trzy karty, ustalony wspólnie na spotkaniu. Na Trello wpisany 24.11.

## Retrospektywa

- **Sprawdzenie akcji ze Sprintu 0:**
  - PR z Code Review: PR-y #4–#7 mają akceptację innej osoby. PR-y #2 i #3 z 24.11 scaliła inna osoba niż autor, ale bez formalnej recenzji na GitHubie.
  - Podział kart > 8 SP: wykonany 24.11, dzień po starcie sprintu, a nie przed nim.
- **Dobrze:** każdy radzi sobie ze swoimi zadaniami i oddaje je na czas.
- **Źle:** część prac nie została skończona w sprincie.
- **Akcja na Sprint 2:** nie ustalono osobnej akcji. Zespół postanowił dokończyć przeniesione zadania w kolejnym sprincie.
