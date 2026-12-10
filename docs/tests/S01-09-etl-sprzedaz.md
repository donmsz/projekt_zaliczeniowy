# Testy procesu ETL danych sprzedażowych (S01-09)

**Karta Trello:** S01-09 (#29) | **Powiązanie:** R-01 | **Data testów:** 09.12.2026 | **Środowisko:** PostgreSQL 16.15, Python 3.13, próbka `data/sample/system_zapisow` (kontrakt v2)

## Uruchomienie

```bash
python src/warehouse/utworz_struktury.py
python src/etl/sales/etl_sprzedaz.py --wejscie data/sample/system_zapisow --raport docs/tests/S01-09-weryfikacja-importu.md
python -m unittest tests/etl/test_etl_sprzedaz.py -v
```

Czas pełnego procesu (8 plików → staging → 67 reguł weryfikacji → core): **ok. 3 s**.

## Wynik procesu

Weryfikacja importu: **66/66 reguł kontrolnych spełnionych** (+1 informacyjna) – szczegóły w [S01-09-weryfikacja-importu.md](S01-09-weryfikacja-importu.md).

| Tabela core | Wiersze | Źródło |
|---|---:|---|
| `dim_kurs` | 10 | kursy.csv |
| `dim_edycja` / `fact_szkolenia` | 52 / 52 | edycje.csv |
| `dim_klient` | 128 | klienci.csv |
| `dim_uczestnik` | 198 | uczestnicy.csv (tylko pseudonim) |
| `dim_lokalizacja` | 5 | edycje.csv (4 sale) + rekord `ONLINE` |
| `dim_rabat` | 5 | rabaty.csv (4) + rekord `BRAK` |
| `dim_zamowienie` | 663 | zamowienia.csv |
| `fact_zapisy` | 1 197 | zapisy.csv + zwroty.csv |

Sprzedaż w core według typu zamówienia:

| Typ | Zamówienia | Zapisy | Opłacone | Anulowane | Oczekujące na płatność | Netto [zł] | Zwroty [zł] |
|---|---:|---:|---:|---:|---:|---:|---:|
| B2B | 240 | 774 | 763 | 42 | 11 | 1 175 514,57 | 52 982,91 |
| B2C | 423 | 423 | 420 | 23 | 2 | 706 347,26 | 39 758,40 |

„Opłacone” = wpłata zarejestrowana (`czy_oplacony`), także gdy później nastąpił zwrot; „anulowane” = `czy_anulowany`. Zapis anulowany przed wpłatą liczy się tylko jako anulowany.

## Testy automatyczne (`tests/etl/test_etl_sprzedaz.py`)

| # | Kryterium akceptacji | Co sprawdza test | Wynik |
|---|---|---|:---:|
| T1 | Proces poprawnie odczytuje dane sprzedażowe | liczności 8 tabel core = liczności plików (rabaty + rekord BRAK) | ✅ |
| T2 | Uwzględnia zamówienia B2B i B2C | liczba zamówień B2B/B2C = plik; każdy zapis ma zamówienie; B2B wieloosobowe, B2C jednoosobowe; typ zamówienia = typ klienta | ✅ |
| T3 | Rozróżnia zapisy opłacone i anulowane | zbiory kodów `czy_oplacony`, `czy_anulowany`, `nieoplacona` w core = zbiory z pliku | ✅ |
| T4 | Dane trafiają do hurtowni | sumy `kwota_brutto`, `kwota_rabatu`, `kwota_netto`, `kwota_zwrotu` i liczba zwrotów w core = sumy w plikach (co do grosza) | ✅ |
| T5 | Proces można uruchomić ponownie | drugie uruchomienie: identyczny skrót stanu `fact_zapisy` (klucze, kwoty, statusy), ta sama liczba wierszy i max klucz | ✅ |
| T6 | — (aktualizacja przy ponownym uruchomieniu) | anulowanie zapisu z pełnym zwrotem w źródle → ten sam wiersz (ten sam `id_zapisu`) zmienia status i kwotę zwrotu, brak duplikatu | ✅ |
| T7 | — (bezpieczeństwo ponownego uruchomienia) | błędne dane (W07, W08) → kod 1, etap `core` = `pominiety`, stan core bez zmian | ✅ |
| T8 | — (NFR-03) | w core brak kolumn imię/nazwisko/e-mail/telefon/NIP poza `dim_prowadzacy` (trenerzy – zgodnie z ERD) | ✅ |

```
Ran 8 tests in 17.4s
OK
```

## Ograniczenia (świadome, z przypisaniem do kolejnych zadań)

- Rekordy usunięte ze źródła pozostają w core – ładowanie przyrostowe i obsługa usunięć: S01-29.
- Wymiary kurs/klient/lokalizacja aktualizowane jak SCD1 (wersja aktualna) – historia zmian SCD2: S01-15.
- `kod_uczestnika` = SHA-256 identyfikatora z systemu zapisów (bez soli) – docelowa pseudonimizacja i wspólny ID z CRM/LMS: S01-26, S01-12.
- Błędne rekordy zatrzymują cały proces (core bez zmian) zamiast trafiać do rejestru odrzuceń: S01-13.
- Testy na próbce (~1,2 tys. zapisów); test wolumenowy na danych z generatora (≥ 20 tys. zapisów) – po S01-07a.
