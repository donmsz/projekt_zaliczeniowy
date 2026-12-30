# Hurtownia danych EduPro – konfiguracja i procesy ładowania

**Karty Trello:** S01-08 (#28) konfiguracja i pierwsze ładowanie, S01-09 (#29) ETL danych sprzedażowych, S01-14 (#34) warstwy staging/core/mart | **Powiązanie:** R-01, ADR-001, ADR-002, ADR-004 | **Silnik:** PostgreSQL 16

## Co zawiera ten katalog

| Plik | Zawartość |
|---|---|
| `00_utworz_baze.sql` | rola `edupro` i baza `edupro` – tylko dla instalacji lokalnej bez Dockera |
| `01_schematy.sql` | schematy `staging`, `core`, `mart`, `meta` |
| `meta/01_dziennik_ladowan.sql` | dziennik ładowań ETL i wyniki weryfikacji importu |
| `meta/02_etapy_ladowania.sql` | etapy każdego ładowania (staging → weryfikacja → core) – S01-09 |
| `staging/01_system_zapisow.sql` | 8 tabel surowych źródła nr 1 (`staging.sz_*`), kontrakt v2; odtwarzane przy każdym uruchomieniu |
| `staging/02_finanse.sql` | tabela surowa źródła S6 (`staging.fin_koszty_edycji`) – S01-11 |
| `core/01_wymiary.sql` | 8 wymiarów z modelu S01-04 (`core.dim_*`), pola SCD2 |
| `core/02_fakty.sql` | `core.fact_zapisy`, `core.fact_szkolenia` z kluczami obcymi i indeksami |
| `core/03_dane_referencyjne.sql` | kalendarz 2023–2027, 3 formaty szkoleń, lokalizacja techniczna `ONLINE` |
| `core/04_rozszerzenie_sprzedazy.sql` | `dim_zamowienie`, `dim_rabat`, nowe kolumny `fact_zapisy` i `dim_klient` – S01-09 |
| `core/05_rozszerzenie_finanse.sql` | koszty edycji w 5 kategoriach w `fact_szkolenia` – S01-11 |
| `core/10_zasil_z_systemu_zapisow.sql` | transformacja staging → core (UPSERT) – uruchamiana przez ETL, nie przez `utworz_struktury.py` |
| `core/11_zasil_z_finansow.sql` | transformacja kosztów staging → core – uruchamiana przez ETL finansów – S01-11 |
| `meta/03_weryfikacja_przeplywu.sql` | wyniki weryfikacji przepływu staging → core → mart – S01-14 |
| `mart/01_struktury.sql` | 9 tabel wymiarów i 2 tabele faktów dla Power BI (schemat gwiazdy) – S01-14 |
| `mart/20_odswiez_mart.sql` | pełne odświeżenie mart z core w jednej transakcji – uruchamiane przez przepływ |
| `utworz_struktury.py` | tworzy struktury wszystkich warstw w odpowiedniej kolejności |

Opis warstw, ich zasad i weryfikacji: [docs/architecture/warstwy-hurtowni.md](../../docs/architecture/warstwy-hurtowni.md).

Procesy (katalog `src/etl/sales/`):

| Skrypt | Zakres |
|---|---|
| `../uruchom_przeplyw.py` | **S01-14** – pełny przepływ: pliki → staging → core → mart + weryfikacja przepływu (**zalecane**) |
| `../weryfikuj_przeplyw.py` | reguły P01–P09 – zgodność trzech warstw (wywoływane automatycznie) |
| `etl_sprzedaz.py` | S01-09 – pliki → staging → weryfikacja importu → core (bez mart) |
| `zaladuj_system_zapisow.py` | S01-08 – tylko pliki → staging + weryfikacja |
| `weryfikuj_import.py` | reguły W01–W10 (wywoływane automatycznie, można też ręcznie) |
| `kontrakt.py` | nazwy plików i kolumn (kontrakt v2) |
| `../finance/etl_finanse.py` | **S01-11** – koszty edycji (CSV/Excel) → staging → weryfikacja K01–K13 → core → mart |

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

Oczekiwany wynik: `[OK]` dla każdego skryptu i liczba obiektów w schematach `core`, `mart`, `meta`, `staging`. Skrypty są idempotentne.

> **Masz bazę z S01-08?** Uruchom ten krok ponownie po pobraniu zmian. Tabele `staging` zostaną odtworzone w wersji 2 kontraktu, a `core` dostanie nowe tabele i kolumny (`ADD COLUMN IF NOT EXISTS`) – bez utraty danych.

### 4. Przepływ staging → core → mart (S01-14)

```bash
python src/etl/uruchom_przeplyw.py --wejscie data/sample/system_zapisow
```

Uruchamia 5 etapów: staging → weryfikacja importu → core → mart → weryfikacja przepływu (P01–P09). Każdy zapisuje status, czas i liczności w `meta.ladowanie_etap`. Opcje `--raport-importu PLIK.md` i `--raport-przeplywu PLIK.md` zapisują raporty. Szczegóły: [warstwy-hurtowni.md](../../docs/architecture/warstwy-hurtowni.md).

#### Sam proces ETL sprzedaży do core (S01-09)

```bash
# próbka z repozytorium (do czasu ukończenia generatora S01-07a)
python src/etl/sales/etl_sprzedaz.py --wejscie data/sample/system_zapisow

# docelowo – pełne dane z generatora (domyślny katalog data/generated/system_zapisow)
python src/etl/sales/etl_sprzedaz.py
```

Proces zapisuje każdy etap w `meta.ladowanie_etap`. Gdy weryfikacja importu wykryje błąd, etap `core` jest pomijany i **hurtownia (core) pozostaje bez zmian**. Staging zawiera pełny stan źródła, dlatego rekordy, których nie ma już w plikach (np. po przejściu z próbki na dane z generatora), są usuwane z core w tej samej transakcji (krok 10 skryptu `core/10_zasil_z_systemu_zapisow.sql`). Na końcu wypisuje liczności tabel core i rozbicie sprzedaży B2B/B2C na zapisy opłacone, anulowane i oczekujące na płatność.

**Ponowne uruchomienie** jest bezpieczne: staging ładuje się od nowa, a core aktualizuje się po kluczach biznesowych (`INSERT … ON CONFLICT DO UPDATE`). Na tych samych danych wynik jest identyczny (te same klucze, kwoty i statusy), a zmiana w źródle (np. anulowanie zapisu i zwrot) aktualizuje istniejący wiersz zamiast tworzyć nowy. Ładowanie przyrostowe obejmuje S01-29.

Samo ładowanie do staging (bez core) – jak w S01-08: `python src/etl/sales/zaladuj_system_zapisow.py --wejscie …`.

Reguła W09 (zakres historii ≥ 24 mies.) jest informacyjna – ma wynik `INFO` i nie blokuje ładowania,
bo wymóg dotyczy pełnego zbioru z generatora, a nie każdej paczki danych.

Loader sprawdza nagłówki plików, ładuje każdy plik w osobnej transakcji (`TRUNCATE` + `\copy`), zapisuje liczby wierszy i SHA-256 plików w `meta.ladowanie_plik`, a na końcu uruchamia weryfikację. Kod wyjścia `0` = ładowanie i weryfikacja poprawne. Opcja `--raport PLIK.md` zapisuje raport weryfikacji.

#### Koszty edycji (S01-11)

```bash
python src/etl/finance/etl_finanse.py --wejscie data/sample/finanse     # katalog albo plik .csv / .xlsx
```

Uruchamiać **po** załadowaniu sprzedaży, bo koszty są przypisywane do istniejących edycji. Kolejne ładowania
sprzedaży nie kasują kosztów. Opis pliku, kategorii i reguł: [kontrakt-finanse.md](../../docs/architecture/kontrakt-finanse.md).

### 5. Kontrola wyniku

```sql
SELECT * FROM meta.v_ostatnie_ladowania;                  -- status i liczba błędów weryfikacji
SELECT * FROM meta.v_przebieg_ostatniego_ladowania;       -- etapy, czasy, liczności warstw
SELECT * FROM meta.weryfikacja_przeplywu                   -- staging | core | mart obok siebie
 WHERE id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie);
SELECT * FROM meta.weryfikacja_importu
 WHERE id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie);
```

Weryfikację można też powtórzyć samodzielnie: `python src/etl/sales/weryfikuj_import.py`.

### 6. Testy automatyczne

```bash
python -m unittest discover -s tests/etl -t . -v       # ETL sprzedaży (T), przepływ warstw (F), koszty (K), SCD2
```

Testy ładują próbkę do bazy z `.env` – nie uruchamiać na bazie z danymi, których nie chcemy nadpisać.

## Odstępstwa od dokumentów projektowych

| Dokument | Zapis | Implementacja S01-08 | Uzasadnienie |
|---|---|---|---|
| ADR-002 | połączenie z bazą przez `psycopg` / `SQLAlchemy`, zależności w `requirements.txt` | klient `psql` wywoływany z Pythona (`src/etl/common/psql.py`), ładowanie `\copy` | brak zależności do instalowania (NFR-05), ten sam mechanizm `COPY` co w ADR-002; `requirements.txt` powstanie, gdy pojawią się pierwsze pakiety (generator, testy) |
| ERD (S01-04) | `Dim_Data`: dzień, miesiąc, kwartał, rok | dodatkowo `nazwa_miesiaca`, `dzien_tygodnia`, `czy_weekend` | potrzebne w raportach (osie miesięcy, analiza dni tygodnia – INT-06) |
| ERD (S01-04) | `Fact_Szkolenia.id_prowadzacego` NOT NULL | kolumna dopuszcza NULL | zostanie zastąpiona tabelą pomostową z S01-05 |
| ERD (S01-04) | brak zamówień i rabatów w modelu | **S01-09:** `Dim_Zamowienie` (typ B2B/B2C, kanał, liczba miejsc, status) i `Dim_Rabat` (+ rekord `BRAK`) | wymaganie S01-09: zamówienia B2B/B2C, rabaty; kanał sprzedaży potrzebny w KPI S01-16 |
| ERD (S01-04) | `Fact_Zapisy`: kwoty, status zapisu, ukończenie | **S01-09:** dodatkowo `id_zamowienia`, `id_rabatu`, `id_daty_platnosci`, `id_daty_zwrotu`, `status_platnosci`, `czy_oplacony`, `czy_anulowany`, `liczba_zwrotow`, kolumny audytu | rozróżnienie zapisów opłaconych i anulowanych, zwroty częściowe i wielokrotne |
| ERD (S01-04) | `Dim_Klient` bez nazwy | **S01-09:** `nazwa_firmy` (tylko B2B), `miasto` | analiza klientów korporacyjnych (S01-30); nazwa firmy nie jest daną osobową, dla B2C pole pozostaje puste |
| S01-26 | pseudonimizacja uczestników | **S01-09 (tymczasowo):** `kod_uczestnika` = SHA-256 identyfikatora źródłowego | do core nie trafiają imię, nazwisko, e-mail ani telefon; docelowy schemat (sól, wspólny ID między źródłami) – S01-26, S01-12 |
| S01-15 | SCD2 dla kursu, klienta, lokalizacji | **S01-09:** aktualizacja wersji aktualnej (jak SCD1) | wersjonowanie historii zmian – S01-15 |

## Zakres i dalsze kroki

- S01-08 ładuje źródło nr 1 do `staging` i tworzy struktury `core` (z danymi referencyjnymi).
- S01-09 zasila `core` danymi sprzedażowymi: kursy, edycje, klienci, uczestnicy (pseudonim), rabaty, zamówienia, zapisy ze zwrotami, szkolenia.
- Dalsze transformacje: czyszczenie i rejestr odrzuceń (S01-13), wspólny ID uczestnika (S01-12), SCD2 (S01-15), pseudonimizacja docelowa (S01-26), ładowanie przyrostowe (S01-29).
- S01-14 dodaje warstwę `mart` (tabele faktów i wymiarów) i weryfikację przepływu; widoki KPI na tabelach mart – S01-16 i kolejne.
- Tabela pomostowa edycja–prowadzący zostanie dodana po zatwierdzeniu S01-05 (do tego czasu `fact_szkolenia.id_prowadzacego` dopuszcza NULL).
