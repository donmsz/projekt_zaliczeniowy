# Weryfikacja importu – źródło `system_zapisow` (ładowanie #1)

> **Uwaga:** raport historyczny dla kontraktu w wersji 1 (S01-08). Od S01-09 obowiązuje kontrakt v2 i nowa próbka – aktualny raport: [S01-09-weryfikacja-importu.md](S01-09-weryfikacja-importu.md).

- **Data weryfikacji:** 2026-12-03 21:41
- **Silnik:** PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
- **Katalog wejściowy:** `data/sample/system_zapisow`
- **Wynik:** 38/38 reguł kontrolnych spełnionych (+ 1 informacyjna)

## Załadowane pliki

| Plik | Tabela staging | Wiersze w pliku | Wiersze załadowane | SHA-256 (12 zn.) |
|---|---|---:|---:|---|
| `kursy.csv` | `staging.sz_kursy` | 10 | 10 | `60bdc7932b50` |
| `edycje.csv` | `staging.sz_edycje` | 48 | 48 | `a2e88e4da096` |
| `klienci.csv` | `staging.sz_klienci` | 128 | 128 | `66c4d443f96a` |
| `uczestnicy.csv` | `staging.sz_uczestnicy` | 198 | 198 | `5c1dd781fe65` |
| `zapisy.csv` | `staging.sz_zapisy` | 1085 | 1085 | `c91b6776b519` |

## Reguły weryfikacji

| Kod | Opis | Oczekiwano | Otrzymano | Wynik |
|---|---|---:|---:|:---:|
| W01-kursy | Liczba wierszy kursy.csv = staging.sz_kursy | 10 | 10 | ✅ OK |
| W01-edycje | Liczba wierszy edycje.csv = staging.sz_edycje | 48 | 48 | ✅ OK |
| W01-klienci | Liczba wierszy klienci.csv = staging.sz_klienci | 128 | 128 | ✅ OK |
| W01-uczestnicy | Liczba wierszy uczestnicy.csv = staging.sz_uczestnicy | 198 | 198 | ✅ OK |
| W01-zapisy | Liczba wierszy zapisy.csv = staging.sz_zapisy | 1085 | 1085 | ✅ OK |
| W02-kwota_brutto | Suma kwota_brutto: zapisy.csv = staging.sz_zapisy | 1865182.50 | 1865182.50 | ✅ OK |
| W02-kwota_rabatu | Suma kwota_rabatu: zapisy.csv = staging.sz_zapisy | 105136.50 | 105136.50 | ✅ OK |
| W02-kwota_netto | Suma kwota_netto: zapisy.csv = staging.sz_zapisy | 1760046.00 | 1760046.00 | ✅ OK |
| W02-kwota_zwrotu | Suma kwota_zwrotu: zapisy.csv = staging.sz_zapisy | 103766.83 | 103766.83 | ✅ OK |
| W02-cena | Suma cena: edycje.csv = staging.sz_edycje | 87909.00 | 87909.00 | ✅ OK |
| W03-kursy | Duplikaty klucza kod_kursu w staging.sz_kursy | 0 | 0 | ✅ OK |
| W04-kursy | Puste wartości klucza kod_kursu w staging.sz_kursy | 0 | 0 | ✅ OK |
| W03-edycje | Duplikaty klucza kod_edycji w staging.sz_edycje | 0 | 0 | ✅ OK |
| W04-edycje | Puste wartości klucza kod_edycji w staging.sz_edycje | 0 | 0 | ✅ OK |
| W03-klienci | Duplikaty klucza kod_klienta w staging.sz_klienci | 0 | 0 | ✅ OK |
| W04-klienci | Puste wartości klucza kod_klienta w staging.sz_klienci | 0 | 0 | ✅ OK |
| W03-uczestnicy | Duplikaty klucza id_uczestnika_zrodlo w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W04-uczestnicy | Puste wartości klucza id_uczestnika_zrodlo w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W03-zapisy | Duplikaty klucza kod_zapisu w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W04-zapisy | Puste wartości klucza kod_zapisu w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W05-edycja-kurs | Edycje bez kursu w katalogu | 0 | 0 | ✅ OK |
| W05-zapis-edycja | Zapisy bez istniejącej edycji | 0 | 0 | ✅ OK |
| W05-zapis-uczestn | Zapisy bez istniejącego uczestnika | 0 | 0 | ✅ OK |
| W05-zapis-klient | Zapisy bez istniejącego klienta | 0 | 0 | ✅ OK |
| W05-uczestn-klient | Uczestnicy bez istniejącego klienta | 0 | 0 | ✅ OK |
| W06-kursy | Niepoprawne daty/liczby w staging.sz_kursy | 0 | 0 | ✅ OK |
| W06-edycje | Niepoprawne daty/liczby w staging.sz_edycje | 0 | 0 | ✅ OK |
| W06-klienci | Niepoprawne daty/liczby w staging.sz_klienci | 0 | 0 | ✅ OK |
| W06-uczestnicy | Niepoprawne daty/liczby w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W06-zapisy | Niepoprawne daty/liczby w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W07-format | Nieznany kod formatu | 0 | 0 | ✅ OK |
| W07-status-edycji | Nieznany status edycji | 0 | 0 | ✅ OK |
| W07-typ-klienta | Nieznany typ klienta | 0 | 0 | ✅ OK |
| W07-status-zapisu | Nieznany status zapisu | 0 | 0 | ✅ OK |
| W07-status-platn | Nieznany status płatności | 0 | 0 | ✅ OK |
| W07-online-lokal | Edycje online/e-learning z lokalizacją inną niż ONLINE | 0 | 0 | ✅ OK |
| W08-netto | kwota_netto = kwota_brutto - kwota_rabatu (niezgodne wiersze) | 0 | 0 | ✅ OK |
| W08-zwrot | kwota_zwrotu <= kwota_netto (niezgodne wiersze) | 0 | 0 | ✅ OK |
| W09-zakres-dat | Zakres dat zapisów 2024-10-03 – 2026-11-28, liczba miesięcy (informacyjnie) | >= 24 (pełny zbiór) | 26 | ℹ️ INFO |

## Test negatywny (czy weryfikacja wykrywa błędy)

Na kopii próbki wprowadzono celowo 3 błędy w `zapisy.csv` i błąd nagłówka w `kursy.csv`, a osobno ograniczono historię zapisów do 6 miesięcy:

| Wprowadzony błąd | Oczekiwana reakcja | Wynik |
|---|---|:---:|
| zduplikowany wiersz zapisu | W03-zapisy = BŁĄD | ✅ wykryto |
| data `2024-13-45` | W06-zapisy = BŁĄD | ✅ wykryto |
| zapis do nieistniejącej edycji | W05-zapis-edycja = BŁĄD | ✅ wykryto |
| zmieniona nazwa kolumny w nagłówku `kursy.csv` | loader odmawia ładowania (kod 2), dane w hurtowni bez zmian | ✅ |
| paczka z 6 miesiącami zapisów (2026-06 – 2026-11) | W09 = INFO (6 mies.), ładowanie kończy się sukcesem | ✅ |

Ładowanie z błędami zostało zapisane w `meta.ladowanie` ze statusem `blad`; ponowne ładowanie poprawnej próbki przywróciło stan „sukces” (ładowanie pełne, idempotentne).
