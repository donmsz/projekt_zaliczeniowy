# Generator danych syntetycznych – EduPro Analytics

**Karta Trello:** S01-07a (`#97`) | **Powiązanie:** R-01, ADR-002, ADR-004, [kontrakt v2](../../docs/architecture/kontrakt-system-zapisow.md), [Data Lineage](../../docs/architecture/diagrams/Data-Lineage.md), [SCD2 i Bridge](../../docs/architecture/diagrams/SCD2_Bridge.md)

Moduł generuje w pełni syntetyczny, odtwarzalny (stały `--seed`) zbiór danych szkoleniowych firmy **EduPro** dla trzech źródeł z diagramu Data Lineage:

| Źródło | Katalog wyjściowy (`data/generated/...`) | Pliki | Wiersze (`seed=42`) |
|---|---|---|---:|
| **S1** System zapisów i sprzedaży | `system_zapisow/` | `kursy.csv`, `edycje.csv`, `klienci.csv`, `uczestnicy.csv`, `rabaty.csv`, `zamowienia.csv`, `zapisy.csv`, `zwroty.csv` | 18 / 480 / 6 000 / 9 289 / 6 / 13 458 / 28 035 / 2 357 |
| **S2** CRM (klienci B2B) | `crm/` | `crm_klienci_b2b.csv` | 200 |
| **S4** System harmonogramowania | `harmonogramowanie/` | `hr_prowadzacy.csv`, `hr_sale.csv`, `hr_przydzialy.csv` | 26 / 7 / 580 |

Katalog `data/generated/` jest wyłączony z repozytorium Git (`.gitignore`) – pliki odtwarza się lokalnie w ok. 1–2 sekundy.

## Wymagania i uruchomienie

Wymagany jest wyłącznie **Python 3.10+** (biblioteka standardowa – brak zewnętrznych pakietów do instalowania, zgodnie z `NFR-05`).

Wszystkie polecenia wykonujemy z katalogu głównego repozytorium (na Windowsie zamiast `python` może być potrzebne `py`):

    # Wygenerowanie pełnego zbioru (domyślnie: seed=42, 480 edycji, >= 22 000 zapisów, >= 36 mies. historii)
    python src/generator/generuj_sprzedaz.py

    # Opcjonalna konfiguracja parametrów (minimalny wariant z kryteriów akceptacji)
    python src/generator/generuj_sprzedaz.py --seed 42 --edycje 300 --zapisy-min 20000 --wyjscie data/generated

## Testy automatyczne (bez Dockera i bazy danych)

    python -m unittest tests/generator/test_generator_sprzedaz.py -v

Zestaw 11 testów (`G1`–`G11`) weryfikuje bez uruchamiania PostgreSQL:
- zgodność wszystkich 8 nagłówków S1 z jedynym źródłem prawdy (`src/etl/sales/kontrakt.py`),
- spełnienie kryteriów wolumenowych (`>= 300` edycji, `>= 20 000` zapisów, `>= 24` miesiące historii, 3 formaty, B2B i B2C),
- wszystkie reguły walidacji importu `W03`–`W10`, zakres kalendarza `core.dim_data` (`2023-01-01`–`2027-12-31`), poprawne sumy kontrolne NIP, RODO (`@example.com`, brak nazw firm/NIP w B2C) i chronologię pod SCD2,
- spójność źródeł S2 (`crm_klienci_b2b.csv`) i S4 (`hr_*`, 7 sal w 5 ośrodkach, relacja M:N pod `Bridge_Edycja_Prowadzacy`),
- determinizm (dwa uruchomienia z tym samym `seed` dają identyczne sumy SHA-256 dla wszystkich 12 plików),
- wariant minimalny (`--edycje 300 --zapisy-min 20000`) i rzucanie `ValueError` przy nieosiągalnym wolumenie,
- chronologię dat płatności i zwrotów (`<= DATA_ODNIESIENIA`), puste `czy_ukonczono` dla trwających edycji, brak piku na starcie historii, `POWROT-200` wyłącznie dla powracających B2C oraz brak jednoosobowych zamówień B2B.

## Zasilenie hurtowni pełnym zbiorem (dla osób z bazą PostgreSQL)

Wygenerowane pliki S1 trafiają od razu do domyślnego katalogu wejściowego procesu ETL (`data/generated/system_zapisow/`):

    python src/etl/uruchom_przeplyw.py

## Kontrakty dodatkowych źródeł (S2 i S4)

### `crm/crm_klienci_b2b.csv` (S2)

Relacja 1:1 z klientami B2B z `system_zapisow/klienci.csv` po `id_klienta_b2b` i `kod_klienta`.

- Kolumny: `id_klienta_b2b`, `kod_klienta`, `nazwa_firmy`, `nip`, `branza`, `wielkosc_firmy`, `segment_klienta`, `miasto`, `opiekun_b2b`, `data_pozyskania`, `status_umowy`.

### `harmonogramowanie/` (S4)

- `hr_prowadzacy.csv`: `kod_prowadzacego`, `imie`, `nazwisko`, `specjalizacja`, `typ_umowy`, `stawka_godz`, `miasto`, `data_zatrudnienia`, `czy_aktywny`.
- `hr_sale.csv`: `kod_lokalizacji`, `nazwa_sali`, `miasto`, `kraj`, `adres`, `pojemnosc`, `koszt_dnia` (7 sal w 5 ośrodkach, spójne z `edycje.kod_lokalizacji` i `edycje.miasto` dla formatu `STACJ`).
- `hr_przydzialy.csv`: `kod_edycji`, `kod_prowadzacego`, `rola_prowadzacego` (`Główny trener` / `Współprowadzący`), `liczba_godzin` (unikalna para `kod_edycji` + `kod_prowadzacego`; ok. 30% edycji stacjonarnych i online ma 2 trenerów pod `Bridge_Edycja_Prowadzacy`).

## Wskazówka dla kolejnych modułów generatora (`S01-07b` i `S01-07c`)

- **Zdarzenia LMS (`S01-07b`, JSON):** należy odczytać wygenerowane pliki `data/generated/system_zapisow/edycje.csv` (filtr `kod_formatu IN ('ONLINE', 'ELEARN')`) oraz `zapisy.csv` (`status_zapisu == 'potwierdzony'`), aby zdarzenia LMS w 100% zgadzały się z uczestnikami (`id_uczestnika_zrodlo`) i edycjami (`kod_edycji`).
- **Koszty, ankiety i plan sprzedaży (`S01-07c`):** osobny skrypt w tym katalogu odczyta wygenerowane `edycje.csv`, `zapisy.csv` oraz `harmonogramowanie/hr_*` i zapisze pliki do `data/generated/finanse/` oraz `data/generated/ankiety/`.