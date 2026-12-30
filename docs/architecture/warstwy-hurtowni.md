# Warstwy hurtowni danych: Staging → Core → Mart

**Zadanie:** S01-14 (#34) | **Epika:** Implementacja hurtowni | **Powiązanie:** ADR-004, Data Lineage (S01-06), ERD (S01-04) | **Silnik:** PostgreSQL 16

Hurtownia EduPro jest podzielona na trzy warstwy logiczne, każda w osobnym schemacie PostgreSQL. Czwarty schemat, `meta`, przechowuje dziennik procesów i wyniki kontroli jakości. Każda warstwa ma jedną odpowiedzialność, a dane przechodzą przez nie zawsze w tej samej kolejności.

```mermaid
flowchart LR
    F["Pliki CSV<br/>system zapisów<br/>(8 plików, kontrakt v2)"] -->|"1. COPY 1:1"| S
    subgraph PG["PostgreSQL 16 · baza edupro"]
        S["<b>staging</b><br/>dane źródłowe<br/>8 tabel sz_*"] -->|"2. weryfikacja W01–W10<br/>3. czyszczenie, typowanie,<br/>pseudonimizacja, UPSERT"| C
        C["<b>core</b><br/>dane oczyszczone<br/>model wymiarowy<br/>10 wymiarów · 2 fakty"] -->|"4. etykiety, miary,<br/>pełne odświeżenie"| M
        M["<b>mart</b><br/>dane analityczne<br/>schemat gwiazdy<br/>9 wymiarów · 2 fakty"]
        META["<b>meta</b><br/>dziennik ładowań i etapów<br/>wyniki weryfikacji"]
    end
    M -->|"import"| BI["Power BI<br/>model semantyczny<br/>i raporty"]
    S -. "5. weryfikacja przepływu P01–P09" .- M
```

## 1. Odpowiedzialność warstw

| | **staging** | **core** | **mart** |
|---|---|---|---|
| **Cel** | wierna kopia danych źródłowych | jedno, oczyszczone i zintegrowane źródło prawdy | dane gotowe do analizy w Power BI |
| **Zawartość** | 8 tabel `sz_*` (system zapisów); kolejne źródła z prefiksami `crm_`, `lms_`, `hr_`, `ank_`, `fin_` | model wymiarowy z S01-04 + rozszerzenia S01-09: 10 wymiarów, 2 fakty | schemat gwiazdy: 9 wymiarów, 2 fakty |
| **Typy danych** | wszystkie kolumny `text` | docelowe typy (`date`, `numeric(12,2)`, `boolean`), klucze sztuczne | jak core + etykiety tekstowe dla raportów |
| **Dane osobowe** | tak (`sz_uczestnicy`) – tylko tutaj | nie – uczestnik jako pseudonim (skrót SHA-256) | nie |
| **Ograniczenia** | brak (błędne wartości mają się załadować, by je wykryć) | PK, FK, UNIQUE, CHECK | PK; relacje definiuje model Power BI |
| **Historia** | brak – każde ładowanie to `TRUNCATE` + `COPY` | UPSERT po kluczach biznesowych; pola SCD2 (`wazny_od`, `wazny_do`, `czy_aktualny`) pod S01-15 | brak – pełne odświeżenie z core |
| **Kto zapisuje** | `src/etl/sales/zaladuj_system_zapisow.py` | `src/warehouse/core/10_zasil_z_systemu_zapisow.sql` | `src/warehouse/mart/20_odswiez_mart.sql` |
| **Kto czyta** | weryfikacja importu, transformacja do core | odświeżanie mart, analizy ad hoc, testy | Power BI (S01-18, S01-21, S01-23), widoki KPI |

## 2. Obiekty w warstwach

| Encja | staging | core | mart |
|---|---|---|---|
| Kalendarz | — | `dim_data` (dane referencyjne) | `dim_data` (+ `rok_miesiac`, `rok_kwartal`) |
| Kurs | `sz_kursy` | `dim_kurs` | `dim_kurs` |
| Format | — | `dim_format` (słownik) | `dim_format` |
| Lokalizacja | `sz_edycje.kod_lokalizacji`, `miasto` | `dim_lokalizacja` | `dim_lokalizacja` |
| Edycja | `sz_edycje` | `dim_edycja`, `fact_szkolenia` | `dim_edycja` (status po polsku), `fact_szkolenia` |
| Klient | `sz_klienci` | `dim_klient` | `dim_klient` (`nazwa_klienta`: firma albo „Klient indywidualny”) |
| Uczestnik | `sz_uczestnicy` (dane osobowe) | `dim_uczestnik` (pseudonim) | `dim_uczestnik` (pseudonim) |
| Rabat | `sz_rabaty` | `dim_rabat` (+ `BRAK`) | `dim_rabat` |
| Zamówienie | `sz_zamowienia` | `dim_zamowienie` | `dim_zamowienie` (+ `rodzaj_zamowienia`: jednoosobowe/grupowe) |
| Zapis | `sz_zapisy` | `fact_zapisy` | `fact_zapisy` (+ `przychod_netto`, `status_rozliczenia`) |
| Zwrot | `sz_zwroty` | suma w `fact_zapisy.kwota_zwrotu` | jak core |

### Fakty w mart

| Tabela | Ziarno | Najważniejsze miary | Dla KPI |
|---|---|---|---|
| `mart.fact_zapisy` | 1 zapis uczestnika na edycję | `liczba_zapisow`, `kwota_brutto`, `kwota_rabatu`, `kwota_netto`, `kwota_zwrotu`, `przychod_netto`; flagi `czy_oplacony`, `czy_anulowany`, `czy_ukonczono` | przychód, liczba opłaconych zapisów, rabaty, zwroty (S01-16), ukończenia (S01-17) |
| `mart.fact_szkolenia` | 1 edycja kursu | `limit_miejsc`, `liczba_zapisow`, `liczba_uczestnikow`, `liczba_anulowanych`, `liczba_ukonczen`, `przychod_netto`, `koszt_szkolenia`; flagi `czy_odwolana`, `czy_zrealizowana` | fill rate, completion rate (S01-17), marża (S01-19), odwołane edycje (S01-20) |

`przychod_netto` = `kwota_netto − kwota_zwrotu`, gdy wpłata wpłynęła; 0, gdy zapis nie został opłacony. To definicja robocza, którą S01-16 potwierdza w słowniku KPI.

`status_rozliczenia` łączy status zapisu i płatności w jedną etykietę do filtrów: *Opłacony*, *Opłacony – częściowy zwrot*, *Oczekuje na płatność*, *Anulowany przed wpłatą*, *Anulowany – zwrot*.

## 3. Etapy przetwarzania

Cały przepływ uruchamia jedno polecenie:

```bash
python src/etl/uruchom_przeplyw.py --wejscie data/sample/system_zapisow
```

| # | Etap (`meta.ladowanie_etap`) | Warstwa docelowa | Co się dzieje | Gdy błąd |
|---|---|---|---|---|
| 1 | `staging` | staging | kontrola nagłówków (kontrakt v2), `TRUNCATE` + `COPY` każdego pliku, SHA-256 i liczności w `meta.ladowanie_plik` | przerwanie, status `blad` |
| 2 | `weryfikacja_importu` | meta | 67 reguł W01–W10: liczności, sumy, klucze, typy, słowniki, spójność zamówień i statusów | core i mart **bez zmian** (`pominiety`) |
| 3 | `core` | core | jedna transakcja: typowanie, trim, pseudonimizacja, lookup kluczy, UPSERT wymiarów i faktów | wycofanie transakcji, mart bez zmian |
| 4 | `mart` | mart | jedna transakcja: `TRUNCATE` + `INSERT … SELECT` z core, etykiety i miary pomocnicze | wycofanie – zostaje poprzedni mart |
| 5 | `weryfikacja_przeplywu` | meta | reguły P01–P09 (sekcja 4) | status ładowania `blad` |

Podgląd przebiegu: `SELECT * FROM meta.v_przebieg_ostatniego_ladowania;`

## 4. Weryfikacja poprawności przepływu

Skrypt `src/etl/weryfikuj_przeplyw.py` porównuje te same wielkości w trzech warstwach i zapisuje je obok siebie w `meta.weryfikacja_przeplywu`. Wartości „staging” są liczone bezpośrednio z surowych tabel tekstowych, niezależnie od transformacji, więc błąd w SQL warstwy core lub mart nie może się „sam potwierdzić”.

| Reguła | Sprawdza |
|---|---|
| P01 | liczności 8 encji: staging = core = mart |
| P02 | sumy kwot brutto, rabatu, netto i zwrotów co do grosza |
| P03 | przychód netto (wpłaty po zwrotach) przeliczony ze staging = core = mart |
| P04 | podział zapisów na zamówienia B2B i B2C |
| P05 | liczba zapisów opłaconych, anulowanych i oczekujących na płatność |
| P06 | 15 relacji fakt → wymiar w mart bez „sierot” (mart nie ma FK) |
| P07 | fakt szkoleń zgodny z faktem zapisów (zapisy, uczestnicy, przychód) |
| P08 | brak kolumn z danymi osobowymi uczestników w core i mart |
| P09 | istnieją 3 schematy warstw, mart ma ≥ 2 tabele faktów i ≥ 5 wymiarów |

Wynik dla próbki: [docs/tests/S01-14-weryfikacja-przeplywu.md](../tests/S01-14-weryfikacja-przeplywu.md). Testy automatyczne: `tests/etl/test_przeplyw_warstw.py`.

### Uzgodnienie z systemem źródłowym (S01-25)

P01–P09 porównują warstwy hurtowni między sobą. `src/etl/uzgodnij_ze_zrodlem.py` porównuje `mart` z plikami źródłowymi
z pominięciem staging: przychód netto i liczba zapisów mogą się różnić najwyżej o 0,1% (NFR-02).
Wyniki: `meta.uzgodnienie_zrodla` i [raport](../tests/S01-25-uzgodnienie-ze-zrodlem.md).

## 5. Zasady dla kolejnych zadań

- Nowe źródło (CRM, LMS, finanse) = nowe tabele `staging.<prefiks>_*`, osobny skrypt `core/1x_zasil_z_<zrodla>.sql` i rozszerzenie `mart/20_odswiez_mart.sql`. Kolejność warstw się nie zmienia.
- Power BI czyta **wyłącznie** schemat `mart`. Nie łączymy raportów z `staging` ani `core`.
- Widoki KPI (S01-16, S01-17, S01-19, S01-20) powstają w `mart` na bazie tabel `fact_*` i `dim_*`.
- Dane osobowe nie opuszczają `staging`. Reguła P08 pilnuje tego przy każdym ładowaniu.
