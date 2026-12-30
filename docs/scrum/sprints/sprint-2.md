# Sprint 2 – hurtownia i podstawowe KPI (07.12–20.12.2026)

> Notatka spisana 30.12.2026 na podstawie Trello, GitHuba i relacji Scrum Mastera. Review i retrospektywa jeszcze się nie odbyły.

## Planning

- **Spotkanie:** Discord, cały zespół (5 osób). Zadania podzielono według ról. Data: Do uzupełnienia.
- **Cel (karta #100):** Wygenerować pełny zbiór danych syntetycznych (min. 24 mies., ≥ 300 edycji, ≥ 20 000 zapisów, ≥ 500 000 zdarzeń LMS, koszty, ankiety, plan sprzedaży), zasilić warstwy `staging → core → mart` wraz z SCD2 i tabelą pomostową oraz uruchomić pierwszy prototyp raportu w Power BI (PBIP).
- **Zaplanowano:** 37 SP, w tym 16 SP ze Sprintu 1.

| Zadanie | SP | Ukończone | PR |
|---|---:|---|---|
| S01-05 Projekt SCD2 i tabeli pomostowej | 3 | 13.12 | #10 |
| S01-09 ETL danych sprzedażowych | 5 | 13.12 | #8 |
| S01-14 Warstwy staging, core, mart | 5 | 13.12 | #9 |
| S01-07a Generator: sprzedaż | 5 | 16.12 | #12 |
| S01-16 KPI przychodów i liczby zapisów | 3 | 17.12 | #13 |
| S01-15 Mechanizm SCD2 | 5 | 17.12 | #17 |
| S01-07b Generator: zdarzenia LMS | 5 | 30.12, po terminie | #18 |
| S01-07c Generator: koszty, ankiety, plan | 3 | 30.12, po terminie | #16 |
| S01-18 Prototyp raportu Power BI | 3 | czeka na scalenie do `main` | #14, #20 |

## Wynik

- W terminie **26 z 37 SP (70%)**, o 5 SP więcej niż w Sprincie 1.
- Poza terminem: S01-07b, S01-07c i S01-18, razem 11 SP.
- **Powody:** zespół umówił się na przerwę świąteczną, dlatego recenzje dokończono 30.12. Szczegóły:
  - S01-07b: PR #18 powstał 17.12, recenzja i scalenie 30.12.
  - S01-07c: uwagi z recenzji 16.12, poprawki 17.12, ponowna recenzja 30.12.
  - S01-18: PR #14 scalono do gałęzi `feat/36-kpi-sprzedazy` zamiast do `main`. Wyszło to 30.12 przy sprawdzaniu gałęzi, raport przenosi PR #20.
- Minimum z harmonogramu na koniec Sprintu 2 obejmuje też załadowanie wszystkich źródeł oraz miary fill rate i completion rate. Karty S01-10, S01-11 i S01-17 nie były w planie tego sprintu.

![Burndown – Sprint 2](../metrics/burndown-sprint-2.svg)

## Stan prac tydzień po tygodniu

Na spotkaniach omawialiśmy, co zrobiliśmy, co robimy i co jest do zrobienia (informacja od Scrum Mastera). Nie zachował się zapis rozmów, dlatego poniższy stan **odtworzono 30.12.2026 z historii Trello i GitHuba**. Daty to końce tygodni, a nie daty spotkań.

| Stan na | Zrobione w tym tygodniu | W toku | Do zrobienia |
|---|---|---|---|
| 13.12 | S01-03 ADR (Yurii), S01-05 (Filip), S01-09 i S01-14 (Michał) | S01-15 SCD2 (Filip) | S01-07a/c (Yurii), S01-07b (Jan), S01-16 i S01-18 (Kamil) |
| 20.12 | S01-07a (Yurii), S01-15 (Filip), S01-16 (Kamil) | w Code Review: S01-07b (Jan), S01-07c (Yurii); S01-18 (Kamil) jeszcze nie w `main` | z kolumny Ready: S01-10, S01-11, S01-12, S01-13, S01-17, S01-26 |

## Daily, Review, Refinement

- **Daily:** asynchronicznie na Messengerze i Discordzie, co kilka dni. Log wiadomości nie jest dołączony.
- **Review:** jeszcze się nie odbyło. Zespół umówił się na termin po Nowym Roku, data nie jest ustalona. Prowadzący dostał dostęp do Trello i GitHuba.
- **Refinement:** ślad na Trello: 09.12 przeniesienie S01-10–S01-13, S01-17 i S01-26 do Ready.

## Retrospektywa

- **Sprawdzenie, czy dokończono zadania ze Sprintu 1:** z 16 przeniesionych SP w terminie ukończono 8 (S01-05, S01-07a), a pozostałe 8 (S01-07b, S01-07c) 30.12.
- **Uwagi zespołu i akcja na Sprint 3:** retrospektywa jeszcze się nie odbyła, będzie po Nowym Roku.
