# Kontrakt danych – źródło nr 1: system zapisów i sprzedaży

**Wersja kontraktu:** 2 (S01-09, 09.12.2026) | **Zadania:** S01-08 (#28), S01-09 (#29) | **Powiązanie:** R-01, S01-07a (#97)  
**Kod w repozytorium:** [`src/etl/sales/kontrakt.py`](../../src/etl/sales/kontrakt.py) – jedyne źródło prawdy o nazwach plików i kolumn.

System zapisów jest pierwszym źródłem ładowanym do hurtowni. Eksportuje 8 plików CSV, które generator danych syntetycznych (S01-07a) zapisuje do `data/generated/system_zapisow/`. Do czasu ukończenia generatora w repozytorium znajduje się niewielka próbka zgodna z tym kontraktem: `data/sample/system_zapisow/`.

## Historia zmian kontraktu

| Wersja | Zadanie | Zmiany |
|---|---|---|
| 1 | S01-08 | 5 plików: kursy, edycje, klienci, uczestnicy, zapisy (zwrot i kanał sprzedaży w `zapisy.csv`) |
| 2 | S01-09 | **nowe pliki:** `zamowienia.csv`, `rabaty.csv`, `zwroty.csv`; **nowe kolumny:** `edycje.miasto`, `zapisy.kod_zamowienia`; **przeniesione:** `kanal_sprzedazy` → `zamowienia.csv`, `kwota_zwrotu` i `data_zwrotu` → `zwroty.csv` (zapis może mieć kilka zwrotów, także częściowych) |

> **Dla generatora (S01-07a, Yurii Patsora):** generator powinien od razu zapisywać pliki w wersji 2. Loader odrzuci plik z nagłówkiem z wersji 1.

## Format plików

- kodowanie **UTF-8** (dopuszczalny BOM), separator `,`, cudzysłów `"`, pierwszy wiersz = nagłówek **dokładnie** jak niżej (loader odrzuca plik z innym nagłówkiem),
- daty w formacie **`RRRR-MM-DD`**, kwoty w PLN z kropką dziesiętną i 2 miejscami po przecinku, bez separatora tysięcy, **bez VAT**,
- pusta wartość = brak danych (NULL), wartości logiczne: `true` / `false`.

## Pliki i kolumny

### `kursy.csv` → `staging.sz_kursy` (klucz: `kod_kursu`)

| Kolumna | Opis | Przykład |
|---|---|---|
| kod_kursu | kod kursu w katalogu | `KRS-003` |
| nazwa_kursu | nazwa handlowa | `Power BI – raportowanie` |
| kategoria | kategoria tematyczna | `Business Intelligence` |
| poziom_trudnosci | podstawowy / średniozaawansowany / zaawansowany | `średniozaawansowany` |
| opis | krótki opis | |
| cena_katalogowa | cena katalogowa netto | `2290.00` |
| czas_trwania_godz | liczba godzin szkoleniowych | `24` |
| data_modyfikacji | data ostatniej zmiany rekordu (podstawa SCD2) | `2024-01-02` |

### `edycje.csv` → `staging.sz_edycje` (klucz: `kod_edycji`)

| Kolumna | Opis | Dozwolone wartości / przykład |
|---|---|---|
| kod_edycji | identyfikator edycji (terminu) | `ED-202503-007` |
| kod_kursu | FK → `kursy.kod_kursu` | |
| kod_formatu | format szkolenia | `STACJ`, `ONLINE`, `ELEARN` |
| kod_lokalizacji | sala / miasto; dla `ONLINE` i `ELEARN` zawsze `ONLINE` | `WAW-01` |
| miasto | miasto sali (puste dla `ONLINE`) – *v2* | `Warszawa` |
| data_rozpoczecia, data_zakonczenia | termin edycji | `2025-03-10` |
| limit_miejsc | pojemność grupy | `16` |
| cena | cena edycji netto | `2290.00` |
| status_edycji | status | `planowana`, `zrealizowana`, `odwolana` |

### `klienci.csv` → `staging.sz_klienci` (klucz: `kod_klienta`)

| Kolumna | Opis | Dozwolone wartości / przykład |
|---|---|---|
| kod_klienta | identyfikator klienta | `KL-B0001`, `KL-C0042` |
| typ_klienta | typ | `B2B`, `B2C` |
| nazwa_firmy, nip | tylko B2B | |
| id_klienta_b2b | identyfikator klienta w CRM (B2B) | `CRM-1001` |
| segment_klienta | segment | `MŚP`, `Korporacja`, `Klient indywidualny` |
| miasto | miasto klienta | |
| data_rejestracji | data założenia konta | |

### `uczestnicy.csv` → `staging.sz_uczestnicy` (klucz: `id_uczestnika_zrodlo`)

Plik zawiera **dane osobowe** (imię, nazwisko, e-mail, telefon). Zgodnie z ADR-004 i NFR-03 pozostają one wyłącznie w warstwie `staging`; do `core.dim_uczestnik` trafia tylko pseudonimizowany `kod_uczestnika` (S01-26). W danych syntetycznych używamy domen `example.com`.

| Kolumna | Opis |
|---|---|
| id_uczestnika_zrodlo | identyfikator uczestnika w systemie zapisów, np. `UCZ-00012` |
| kod_klienta | FK → `klienci.kod_klienta` (dla B2C: klient = uczestnik) |
| imie, nazwisko, email, telefon | dane osobowe |
| data_rejestracji | data rejestracji |

### `rabaty.csv` → `staging.sz_rabaty` (klucz: `kod_rabatu`) – *v2*

| Kolumna | Opis | Dozwolone wartości / przykład |
|---|---|---|
| kod_rabatu | kod rabatu używany w zapisach | `B2B-10`, `PROMO-15` |
| nazwa_rabatu | nazwa | `Rabat umowny dla firm` |
| typ_rabatu | sposób naliczania | `procentowy`, `kwotowy` |
| wartosc_rabatu | procent albo kwota w zł | `10.00`, `200.00` |
| typ_klienta | dla kogo jest rabat | `B2B`, `B2C`, `wszyscy` |
| data_od, data_do | okres obowiązywania (`data_do` pusta = bezterminowo) | |

### `zamowienia.csv` → `staging.sz_zamowienia` (klucz: `kod_zamowienia`) – *v2*

Zamówienie B2B obejmuje zwykle kilku pracowników jednej firmy na tę samą edycję (jedno zamówienie → wiele zapisów). Zamówienie B2C = jeden zapis.

| Kolumna | Opis | Dozwolone wartości / reguła |
|---|---|---|
| kod_zamowienia | identyfikator zamówienia | `ZAM-000123` |
| kod_klienta | FK → `klienci.kod_klienta` (zamawiający i płatnik) | |
| typ_zamowienia | typ | `B2B`, `B2C` – **musi być równy `klienci.typ_klienta`** |
| data_zamowienia | data złożenia | |
| kanal_sprzedazy | kanał | `www`, `telefon`, `e-mail`, `opiekun B2B` |
| liczba_miejsc | liczba zapisów w zamówieniu | **= liczba wierszy `zapisy.csv` z tym kodem** |
| status_zamowienia | status wynikający ze statusów zapisów | `oplacone`, `nieoplacone`, `anulowane` (wszystkie zapisy anulowane), `czesciowo_anulowane` |

### `zapisy.csv` → `staging.sz_zapisy` (klucz: `kod_zapisu`)

| Kolumna | Opis | Dozwolone wartości / reguła |
|---|---|---|
| kod_zapisu | identyfikator zapisu | `ZAP-000123` |
| kod_zamowienia | FK → `zamowienia.kod_zamowienia` – *v2* | |
| kod_edycji | FK → `edycje.kod_edycji` | |
| id_uczestnika_zrodlo | FK → `uczestnicy.id_uczestnika_zrodlo` | |
| kod_klienta | FK → `klienci.kod_klienta` (płatnik) | **= klient zamówienia** |
| data_zapisu | data zapisu (→ `Dim_Data` w `Fact_Zapisy`) | |
| kwota_brutto | cena przed rabatem (bez VAT) | ≥ 0 |
| kod_rabatu, kwota_rabatu | kod ze słownika `rabaty.csv` i wartość rabatu | puste / `0.00` gdy brak; rabat zgodny z typem klienta |
| kwota_netto | po rabacie | **= kwota_brutto − kwota_rabatu** |
| status_platnosci | płatność | `oplacona`, `nieoplacona`, `zwrocona` (= istnieje co najmniej 1 zwrot) |
| data_platnosci | data wpłaty | **pusta wtedy i tylko wtedy, gdy `nieoplacona`** |
| status_zapisu | status | `potwierdzony`, `anulowany` (anulowany nie może być `oplacona` – wpłata musi zostać zwrócona) |
| czy_ukonczono | ukończenie kursu (tylko edycje zrealizowane) | `true`, `false`, puste |

### `zwroty.csv` → `staging.sz_zwroty` (klucz: `kod_zwrotu`) – *v2*

| Kolumna | Opis | Reguła |
|---|---|---|
| kod_zwrotu | identyfikator zwrotu | `ZWR-00042` |
| kod_zapisu | FK → `zapisy.kod_zapisu` | zapis ma status płatności `zwrocona` |
| data_zwrotu | data zwrotu | |
| kwota_zwrotu | kwota zwrotu (pełna lub częściowa) | suma zwrotów zapisu ≤ `kwota_netto` |
| powod_zwrotu | przyczyna | np. `odwołanie edycji`, `rezygnacja uczestnika`, `reklamacja jakości` |

## Reguły weryfikacji importu

Po każdym ładowaniu skrypt `src/etl/sales/weryfikuj_import.py` sprawdza reguły W01–W10 (liczności, sumy kwot, unikalność i kompletność kluczy, integralność powiązań, typy, słowniki, spójność kwot, spójność zamówień i statusów, zakres historii) i zapisuje wyniki w `meta.weryfikacja_importu`. Wyniki: pierwsze ładowanie (v1) – [`S01-08-weryfikacja-importu.md`](../tests/S01-08-weryfikacja-importu.md), kontrakt v2 – [`S01-09-weryfikacja-importu.md`](../tests/S01-09-weryfikacja-importu.md).
