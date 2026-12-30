# Metryki sprintów

Stan na 30.12.2026. Źródła: eksport tablicy Trello z 30.12 i historia PR-ów na GitHubie.

| Sprint | Plan (SP) | Ukończone w terminie | Realizacja | Nieukończone w terminie |
|---|---:|---:|---:|---:|
| Sprint 1 (23.11–06.12) | 42 | 21 | 50% | 21 |
| Sprint 2 (07.12–20.12) | 37 | 26 | 70% | 11 |

Średnia velocity: 23,5 SP. Sprint 0 nie miał wyceny w SP, więc nie ma dla niego burndown ani velocity.

![Velocity](velocity.svg)

![Burndown – Sprint 1](burndown-sprint-1.svg)

![Burndown – Sprint 2](burndown-sprint-2.svg)

## Jak liczymy

- Zadanie jest ukończone w dniu, w którym jest już i w `main`, i w kolumnie Done na Trello (późniejsza z dwóch dat). Wynika to z [Definition of Done](../dor-dod.md).
- S01-07b i S01-07c scalono 30.12, ale na Trello w chwili eksportu były jeszcze w Code Review. Przyjęto datę scalenia.
- **Sprint 1: 21 czy 26 SP.** Karta celu sprintu podaje 26/42, bo wlicza S01-03 (ADR, 5 SP). PR #5 scalono 08.12, dwa dni po końcu sprintu, dlatego velocity liczy 21. Te 5 SP nie wchodzi też do Sprintu 2, bo nie było w jego planie.
- **Sprint 2: 26 czy 29 SP.** S01-18 (3 SP) jest na Trello w Done, ale PR #14 trafił do `feat/36-kpi-sprzedazy`, a nie do `main`. Poprawia to PR #20.

## Postęp całego projektu

Zakres: 238 SP (Must 141, Should 50, Could 47).

| Dzień | Ukończone narastająco | Pozostało |
|---|---:|---:|
| 06.12 (koniec Sprintu 1) | 21 | 217 |
| 20.12 (koniec Sprintu 2) | 52 | 186 |
| 30.12 | 60 | 178 |

Wszystkie ukończone zadania to Must. Do końca projektu zostało 81 SP zadań Must. Przy średniej 23,5 SP potrzeba na nie około 3,5 sprintu, a harmonogram ma jeszcze Sprinty 3–5. Zakres Should i Could trzeba więc omówić z PO.

## Aktualizacja

Dane są w `zadania-sprintow.csv`. Po zmianie uruchom z katalogu głównego:

    python docs/scrum/metrics/wykresy.py
