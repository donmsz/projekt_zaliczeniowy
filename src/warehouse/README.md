# Hurtownia danych EduPro – konfiguracja i pierwsze ładowanie (S01-08)

**Karta Trello:** S01-08 (#28) | **Powiązanie:** R-01, ADR-001, ADR-002, ADR-004 | **Silnik:** PostgreSQL 16

## Co zawiera ten katalog

| Plik | Zawartość |
|---|---|
| `00_utworz_baze.sql` | rola `edupro` i baza `edupro` – tylko dla instalacji lokalnej bez Dockera |
| `01_schematy.sql` | schematy `staging`, `core`, `mart`, `meta` |
| `meta/01_dziennik_ladowan.sql` | dziennik ładowań ETL i wyniki weryfikacji importu |
| `staging/01_system_zapisow.sql` | 5 tabel surowych źródła nr 1 (`staging.sz_*`) |
| `core/01_wymiary.sql` | 8 wymiarów z modelu S01-04 (`core.dim_*`), pola SCD2 |
| `core/02_fakty.sql` | `core.fact_zapisy`, `core.fact_szkolenia` z kluczami obcymi i indeksami |
| `core/03_dane_referencyjne.sql` | kalendarz 2023–2027, 3 formaty szkoleń, lokalizacja techniczna `ONLINE` |
| `utworz_struktury.py` | uruchamia powyższe skrypty w odpowiedniej kolejności |

Loader i weryfikacja: `src/etl/sales/zaladuj_system_zapisow.py`, `src/etl/sales/weryfikuj_import.py`.
Skrypty wymagają tylko **Pythona 3.11+** (biblioteka standardowa) i klienta **psql** – bez instalowania pakietów.

## Uruchomienie krok po kroku (ok. 10 minut)

Wszystkie polecenia wykonujemy w katalogu głównym repozytorium. Na Windowsie – w **PowerShellu**
(zamiast `python` może być potrzebne `py`).

### 1. Konfiguracja połączenia

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
```

Domyślnie: `localhost:5432`, baza `edupro`, użytkownik `edupro`, hasło `edupro_local` (tylko lokalnie – można zmienić w `.env`).

### 2a. Baza w Dockerze (zalecane)

```bash
docker compose up -d
docker compose ps           # status "healthy"
```

Jeżeli na komputerze nie ma programu `psql` (typowe na Windowsie), skrypty same użyją psql z kontenera `db`
(`docker compose exec`). Można to też wymusić w `.env`: `EDUPRO_PSQL=docker compose exec -T db psql -U edupro -d edupro`.

### 2b. Albo lokalna instalacja PostgreSQL 16

```bash
psql -U postgres -f src/warehouse/00_utworz_baze.sql
```

### 3. Utworzenie struktur hurtowni

```bash
python src/warehouse/utworz_struktury.py
```

Oczekiwany wynik: `[OK]` dla 6 skryptów oraz `core 10`, `meta 4`, `staging 5` obiektów. Skrypty są idempotentne.

### 4. Pierwsze ładowanie – system zapisów

```bash
# próbka z repozytorium (do czasu ukończenia generatora S01-07a)
python src/etl/sales/zaladuj_system_zapisow.py --wejscie data/sample/system_zapisow

# docelowo – pełne dane z generatora (domyślny katalog data/generated/system_zapisow)
python src/etl/sales/zaladuj_system_zapisow.py
```

Reguła W09 (zakres historii ≥ 24 mies.) jest informacyjna – ma wynik `INFO` i nie blokuje ładowania,
bo wymóg dotyczy pełnego zbioru z generatora, a nie każdej paczki danych.

Loader sprawdza nagłówki plików, ładuje każdy plik w osobnej transakcji (`TRUNCATE` + `\copy`), zapisuje liczby wierszy i SHA-256 plików w `meta.ladowanie_plik`, a na końcu uruchamia weryfikację. Kod wyjścia `0` = ładowanie i weryfikacja poprawne. Opcja `--raport PLIK.md` zapisuje raport weryfikacji.

### 5. Kontrola wyniku

```sql
SELECT * FROM meta.v_ostatnie_ladowania;                  -- status i liczba błędów weryfikacji
SELECT * FROM meta.weryfikacja_importu
 WHERE id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie);
```

Weryfikację można też powtórzyć samodzielnie: `python src/etl/sales/weryfikuj_import.py`.

## Odstępstwa od dokumentów projektowych

| Dokument | Zapis | Implementacja S01-08 | Uzasadnienie |
|---|---|---|---|
| ADR-002 | połączenie z bazą przez `psycopg` / `SQLAlchemy`, zależności w `requirements.txt` | klient `psql` wywoływany z Pythona (`src/etl/common/psql.py`), ładowanie `\copy` | brak zależności do instalowania (NFR-05), ten sam mechanizm `COPY` co w ADR-002; `requirements.txt` powstanie, gdy pojawią się pierwsze pakiety (generator, testy) |
| ERD (S01-04) | `Dim_Data`: dzień, miesiąc, kwartał, rok | dodatkowo `nazwa_miesiaca`, `dzien_tygodnia`, `czy_weekend` | potrzebne w raportach (osie miesięcy, analiza dni tygodnia – INT-06) |
| ERD (S01-04) | `Fact_Szkolenia.id_prowadzacego` NOT NULL | kolumna dopuszcza NULL | zostanie zastąpiona tabelą pomostową z S01-05 |

## Zakres i dalsze kroki

- S01-08 ładuje źródło nr 1 do `staging` i tworzy puste struktury `core` (z danymi referencyjnymi).
- Transformacja `staging → core` (czyszczenie, pseudonimizacja, SCD2) to zadania S01-09, S01-12, S01-13, S01-14, S01-15, S01-26.
- Widoki `mart` pod Power BI – S01-14, S01-16 i kolejne.
- Tabela pomostowa edycja–prowadzący zostanie dodana po zatwierdzeniu S01-05 (do tego czasu `fact_szkolenia.id_prowadzacego` dopuszcza NULL).
