# Generator danych syntetycznych – EduPro Analytics

**Karty Trello:** S01-07a (`#97`), S01-07c (`#99`) | **Powiązanie:** R-01, ADR-002, ADR-004, [kontrakt v2](../../docs/architecture/kontrakt-system-zapisow.md), [Data Lineage](../../docs/architecture/diagrams/Data-Lineage.md), [SCD2 i Bridge](../../docs/architecture/diagrams/SCD2_Bridge.md)

Moduł generuje w pełni syntetyczny, odtwarzalny (stały `--seed`) zbiór danych szkoleniowych firmy **EduPro** dla pięciu źródeł z diagramu Data Lineage:

| Źródło | Skrypt | Katalog wyjściowy (`data/generated/...`) | Pliki | Wiersze (`seed=42`) |
|---|---|---|---|---:|
| **S1** System zapisów i sprzedaży | `generuj_sprzedaz.py` | `system_zapisow/` | `kursy.csv`, `edycje.csv`, `klienci.csv`, `uczestnicy.csv`, `rabaty.csv`, `zamowienia.csv`, `zapisy.csv`, `zwroty.csv` | 18 / 480 / 6 000 / 9 289 / 6 / 13 458 / 28 035 / 2 357 |
| **S2** CRM (klienci B2B) | `generuj_sprzedaz.py` | `crm/` | `crm_klienci_b2b.csv` | 200 |
| **S4** System harmonogramowania | `generuj_sprzedaz.py` | `harmonogramowanie/` | `hr_prowadzacy.csv`, `hr_sale.csv`, `hr_przydzialy.csv` | 26 / 7 / 580 |
| **S6** Dane finansowe | `generuj_finanse_ankiety.py` | `finanse/` | `fin_koszty_edycji.csv`, `fin_koszty_marketingu.csv`, `fin_plan_sprzedazy.csv` | 480 / 1 596 / 331 |
| **S5** Ankiety ewaluacyjne | `generuj_finanse_ankiety.py` | `ankiety/` | `ank_odpowiedzi.csv` | 7 786 |

Katalog `data/generated/` jest wyłączony z repozytorium Git (`.gitignore`) – pliki odtwarza się lokalnie w ok. 1–2 sekundy.

## Wymagania i kolejność uruchamiania

Wymagany jest wyłącznie **Python 3.10+** (biblioteka standardowa – brak zewnętrznych pakietów do instalowania, zgodnie z `NFR-05`).

Wszystkie polecenia wykonujemy z katalogu głównego repozytorium (na Windowsie zamiast `python` może być potrzebne `py`). Moduł `generuj_finanse_ankiety.py` korzysta z plików wygenerowanych w kroku 1, dlatego należy zachować kolejność:

    # 1. Sprzedaż S1, CRM S2 i harmonogramowanie S4 (domyślnie: seed=42, 480 edycji, >= 22 000 zapisów)
    python src/generator/generuj_sprzedaz.py

    # 2. Koszty edycji, koszty marketingu, plan sprzedaży (S6) i ankiety (S5)
    python src/generator/generuj_finanse_ankiety.py

    # Opcjonalna konfiguracja parametrów (np. wariant minimalny S1 albo inne katalogi)
    python src/generator/generuj_sprzedaz.py --seed 42 --edycje 300 --zapisy-min 20000 --wyjscie data/generated
    python src/generator/generuj_finanse_ankiety.py --seed 42 --wejscie data/generated --wyjscie data/generated

## Testy automatyczne (bez Dockera i bazy danych)

    # Testy S1/S2/S4 (G1–G11)
    python -m unittest tests/generator/test_generator_sprzedaz.py -v

    # Testy S5/S6 (F1–F7, w tym integracja z pełnym zbiorem: plan/wykonanie i marża wg formatu)
    python -m unittest tests/generator/test_generator_finanse_ankiety.py -v

    # Komplet testów generatora
    python -m unittest discover -s tests/generator -v

Zestaw `G1`–`G11` weryfikuje kontrakt v2 (`src/etl/sales/kontrakt.py`), wolumeny (`>= 300` edycji, `>= 20 000` zapisów, `>= 24` mies. historii), reguły `W03`–`W10`, zakres kalendarza (`2023-01-01`–`2027-12-31`), NIP, RODO, spójność S2/S4 (7 sal w 5 ośrodkach, relacja M:N trenerów), chronologię dat oraz determinizm SHA-256.

Zestaw `F1`–`F7` weryfikuje nagłówki i kompletność plików S5/S6, poprawność sum kosztów, realistyczną marżę wg formatu, pokrycie okresów marketingu, zgodność planu sprzedaży z wykonaniem (85–115% rocznie na pełnym zbiorze), skale ocen 1–5 i NPS 0–10 wyłącznie dla zakończonych edycji oraz odtwarzalność SHA-256.

## Zasilenie hurtowni pełnym zbiorem (dla osób z bazą PostgreSQL)

Wygenerowane pliki S1 trafiają od razu do domyślnego katalogu wejściowego procesu ETL (`data/generated/system_zapisow/`):

    python src/etl/uruchom_przeplyw.py

## Kontrakty dodatkowych źródeł (S2, S4, S5, S6)

### `crm/crm_klienci_b2b.csv` (S2)

Relacja 1:1 z klientami B2B z `system_zapisow/klienci.csv` po `id_klienta_b2b` i `kod_klienta`.

- Kolumny: `id_klienta_b2b`, `kod_klienta`, `nazwa_firmy`, `nip`, `branza`, `wielkosc_firmy`, `segment_klienta`, `miasto`, `opiekun_b2b`, `data_pozyskania`, `status_umowy`.

### `harmonogramowanie/` (S4)

- `hr_prowadzacy.csv`: `kod_prowadzacego`, `imie`, `nazwisko`, `specjalizacja`, `typ_umowy`, `stawka_godz`, `miasto`, `data_zatrudnienia`, `czy_aktywny`.
- `hr_sale.csv`: `kod_lokalizacji`, `nazwa_sali`, `miasto`, `kraj`, `adres`, `pojemnosc`, `koszt_dnia` (7 sal w 5 ośrodkach, spójne z `edycje.kod_lokalizacji` i `edycje.miasto` dla formatu `STACJ`).
- `hr_przydzialy.csv`: `kod_edycji`, `kod_prowadzacego`, `rola_prowadzacego` (`Główny trener` / `Współprowadzący`), `liczba_godzin` (unikalna para `kod_edycji` + `kod_prowadzacego`; ok. 30% edycji stacjonarnych i online ma 2 trenerów pod `Bridge_Edycja_Prowadzacy`).

### `finanse/` (S6)

- `fin_koszty_edycji.csv`: `kod_kosztu_edycji`, `kod_edycji`, `kod_kursu`, `kod_formatu`, `status_edycji`, `data_ksiegowania`, `koszt_trenerow`, `koszt_sali_platformy`, `koszt_materialow`, `koszt_cateringu`, `koszt_calkowity`, `status_rozliczenia`. Relacja 1:1 z `edycje.csv`. Dla edycji o statusie `planowana` (`status_rozliczenia = planowany`) pole `data_ksiegowania` oznacza planowaną datę rozpoczęcia edycji (może wypadać po `DATA_ODNIESIENIA` – budżet planowany); dla edycji `zrealizowana` i `odwolana` zawsze `data_ksiegowania <= DATA_ODNIESIENIA`.
- `fin_koszty_marketingu.csv`: `kod_kampanii`, `rok`, `miesiac`, `rok_miesiac`, `data_ksiegowania`, `kanal_marketingowy`, `kategoria`, `koszt_kampanii`, `liczba_klikniec`, `liczba_leadow` (okresy zgodne z datami zapisów, 6 kanałów × 7 kategorii, zawsze `data_ksiegowania <= DATA_ODNIESIENIA`).
- `fin_plan_sprzedazy.csv`: `kod_planu`, `rok`, `miesiac`, `rok_miesiac`, `kod_kursu`, `kategoria`, `plan_zapisow`, `plan_przychodu_netto`. Ziarno `kurs × miesiąc` wyłącznie dla miesięcy z aktywnymi edycjami danego kursu; okres planu jest liczony według `data_rozpoczecia` edycji (istotne przy porównaniu plan vs wykonanie w `S01-22`).

### `ankiety/` (S5)

- `ank_odpowiedzi.csv`: `kod_ankiety`, `kod_edycji`, `kod_kursu`, `kod_prowadzacego`, `id_uczestnika_zrodlo`, `data_ankiety`, `ocena_ogolna`, `ocena_trenera`, `ocena_materialow`, `ocena_organizacji`, `nps`, `kategoria_nps`, `komentarz`. Wyłącznie zakończone edycje (`status_edycji = zrealizowana`, `data_zakonczenia <= DATA_ODNIESIENIA`) i potwierdzeni uczestnicy; oceny w skali `1–5`, NPS `0–10`, `data_ankiety <= DATA_ODNIESIENIA`.

## Wskazówka dla kolejnego modułu generatora (`S01-07b`)

- **Zdarzenia LMS (`S01-07b`, JSON):** należy odczytać wygenerowane pliki `data/generated/system_zapisow/edycje.csv` (filtr `kod_formatu IN ('ONLINE', 'ELEARN')`) oraz `zapisy.csv` (`status_zapisu == 'potwierdzony'`), aby zdarzenia LMS w 100% zgadzały się z uczestnikami (`id_uczestnika_zrodlo`) i edycjami (`kod_edycji`).