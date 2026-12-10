# Weryfikacja przepływu danych staging → core → mart (ładowanie #1)

- **Data:** 2026-12-09 16:26
- **Silnik:** PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
- **Wynik:** 24/24 reguł spełnionych

## Etapy przetwarzania

| Etap | Status | Czas [s] | Komunikat |
|---|---|---:|---|
| staging | sukces | 0.6 |  |
| weryfikacja_importu | sukces | 1.8 | OK |
| core | sukces | 0.2 |  |
| mart | sukces | 0.1 |  |
| weryfikacja_przeplywu | sukces | 1.9 | OK |

## Reguły

| Kod | Opis | staging | core | mart | Wynik |
|---|---|---:|---:|---:|:---:|
| P01-zapisy | Liczba rekordów: zapisy | 1197 | 1197 | 1197 | ✅ OK |
| P01-zamowienia | Liczba rekordów: zamowienia | 663 | 663 | 663 | ✅ OK |
| P01-edycje | Liczba rekordów: edycje | 52 | 52 | 52 | ✅ OK |
| P01-szkolenia | Liczba rekordów: szkolenia | 52 | 52 | 52 | ✅ OK |
| P01-klienci | Liczba rekordów: klienci | 128 | 128 | 128 | ✅ OK |
| P01-uczestnicy | Liczba rekordów: uczestnicy | 198 | 198 | 198 | ✅ OK |
| P01-kursy | Liczba rekordów: kursy | 10 | 10 | 10 | ✅ OK |
| P01-rabaty | Liczba rabatów (+ rekord techniczny BRAK w core i mart) | 5 | 5 | 5 | ✅ OK |
| P02-kwota_brutto | Suma kwota_brutto [zł] | 2058998.00 | 2058998.00 | 2058998.00 | ✅ OK |
| P02-kwota_rabatu | Suma kwota_rabatu [zł] | 177136.17 | 177136.17 | 177136.17 | ✅ OK |
| P02-kwota_netto | Suma kwota_netto [zł] | 1881861.83 | 1881861.83 | 1881861.83 | ✅ OK |
| P02-kwota_zwrotu | Suma zwrotów [zł] | 92741.31 | 92741.31 | 92741.31 | ✅ OK |
| P03-przychod-netto | Przychód netto = wpłacone netto − zwroty [zł] | 1771820.08 | 1771820.08 | 1771820.08 | ✅ OK |
| P04-zapisy-B2B | Zapisy w zamówieniach B2B | 774 | 774 | 774 | ✅ OK |
| P04-zapisy-B2C | Zapisy w zamówieniach B2C | 423 | 423 | 423 | ✅ OK |
| P05-oplacone | Zapisy opłacone (wpłata wpłynęła) | 1183 | 1183 | 1183 | ✅ OK |
| P05-anulowane | Zapisy anulowane | 65 | 65 | 65 | ✅ OK |
| P05-oczekujace | Zapisy potwierdzone, oczekujące na płatność | 13 | 13 | 13 | ✅ OK |
| P06-klucze-mart | Klucze faktów bez wiersza w wymiarze (15 relacji) | — | 0 (FK) | 0 | ✅ OK |
| P07-zapisy-edycji | Suma zapisów na edycjach = liczba zapisów | 1197 | 1197 | 1197 | ✅ OK |
| P07-uczestnicy | Uczestnicy (zapisy potwierdzone) na edycjach | 1132 | 1132 | 1132 | ✅ OK |
| P07-przychod-edycji | Suma przychodu na edycjach = przychód netto [zł] | 1771820.08 | 1771820.08 | 1771820.08 | ✅ OK |
| P08-rodo | Kolumny z danymi osobowymi uczestników/klientów w core i mart | dozwolone | 0 | 0 | ✅ OK |
| P09-warstwy | Schematy warstw / tabele faktów w mart / tabele wymiarów w mart | 3 schematy | — | 2 fakty, 9 wymiarów | ✅ OK |

## Testy automatyczne (`tests/etl/test_przeplyw_warstw.py`)

| # | Kryterium akceptacji S01-14 | Co sprawdza test | Wynik |
|---|---|---|:---:|
| F1 | Utworzono warstwy Staging, Core i Mart; Mart zawiera tabele faktów i wymiarów | istnieją 3 schematy; w mart są `fact_zapisy`, `fact_szkolenia` i ≥ 5 tabel `dim_*`; żadna tabela mart nie jest pusta | ✅ |
| F2 | Dane przechodzą przez odpowiednie etapy przetwarzania | 5 etapów w kolejności staging → weryfikacja importu → core → mart → weryfikacja przepływu, każdy `sukces` | ✅ |
| F3 | Zweryfikowano poprawność przepływu danych | wszystkie reguły P01–P09 spełnione | ✅ |
| F4 | — (powtarzalność) | ponowne uruchomienie odtwarza identyczny mart (skrót zawartości faktów i wymiaru klienta) | ✅ |
| F5 | — (skuteczność weryfikacji) | ręcznie usunięty wiersz w `mart.fact_zapisy` → P01 i P02 zgłaszają błąd; odświeżenie mart przywraca zgodność | ✅ |
| F6 | — (bezpieczeństwo) | zapis do nieistniejącej edycji → przepływ zatrzymany po weryfikacji importu, core i mart bez zmian (`pominiety`) | ✅ |
| F7 | — (użyteczność gwiazdy) | przychód netto wg formatu i roku: zapytanie na mart = wynik liczony z surowego staging | ✅ |

Razem z testami S01-09 (T1–T8): `python -m unittest discover -s tests/etl -t .` → **Ran 15 tests, OK** (ok. 45 s).

Skrypty SQL warstw: `src/warehouse/staging/`, `src/warehouse/core/`, `src/warehouse/mart/`; opis: [warstwy-hurtowni.md](../architecture/warstwy-hurtowni.md).
