# Weryfikacja importu – źródło `system_zapisow` (ładowanie #1)

- **Data weryfikacji:** 2026-12-09 16:17
- **Silnik:** PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
- **Katalog wejściowy:** `data/sample/system_zapisow`
- **Wynik:** 66/66 reguł kontrolnych spełnionych (+ 1 informacyjna)

## Załadowane pliki

| Plik | Tabela staging | Wiersze w pliku | Wiersze załadowane | SHA-256 (12 zn.) |
|---|---|---:|---:|---|
| `kursy.csv` | `staging.sz_kursy` | 10 | 10 | `60bdc7932b50` |
| `edycje.csv` | `staging.sz_edycje` | 52 | 52 | `450a776651e4` |
| `klienci.csv` | `staging.sz_klienci` | 128 | 128 | `0aff089fc253` |
| `uczestnicy.csv` | `staging.sz_uczestnicy` | 198 | 198 | `0bfa133948ba` |
| `rabaty.csv` | `staging.sz_rabaty` | 4 | 4 | `79c50964bd7d` |
| `zamowienia.csv` | `staging.sz_zamowienia` | 663 | 663 | `7fe4dbfb3529` |
| `zapisy.csv` | `staging.sz_zapisy` | 1197 | 1197 | `05a27eebddc6` |
| `zwroty.csv` | `staging.sz_zwroty` | 87 | 87 | `f6c131732270` |

## Reguły weryfikacji

| Kod | Opis | Oczekiwano | Otrzymano | Wynik |
|---|---|---:|---:|:---:|
| W01-kursy | Liczba wierszy kursy.csv = staging.sz_kursy | 10 | 10 | ✅ OK |
| W01-edycje | Liczba wierszy edycje.csv = staging.sz_edycje | 52 | 52 | ✅ OK |
| W01-klienci | Liczba wierszy klienci.csv = staging.sz_klienci | 128 | 128 | ✅ OK |
| W01-uczestnicy | Liczba wierszy uczestnicy.csv = staging.sz_uczestnicy | 198 | 198 | ✅ OK |
| W01-rabaty | Liczba wierszy rabaty.csv = staging.sz_rabaty | 4 | 4 | ✅ OK |
| W01-zamowienia | Liczba wierszy zamowienia.csv = staging.sz_zamowienia | 663 | 663 | ✅ OK |
| W01-zapisy | Liczba wierszy zapisy.csv = staging.sz_zapisy | 1197 | 1197 | ✅ OK |
| W01-zwroty | Liczba wierszy zwroty.csv = staging.sz_zwroty | 87 | 87 | ✅ OK |
| W02-kwota_brutto | Suma kwota_brutto: zapisy.csv = staging.sz_zapisy | 2058998.00 | 2058998.00 | ✅ OK |
| W02-kwota_rabatu | Suma kwota_rabatu: zapisy.csv = staging.sz_zapisy | 177136.17 | 177136.17 | ✅ OK |
| W02-kwota_netto | Suma kwota_netto: zapisy.csv = staging.sz_zapisy | 1881861.83 | 1881861.83 | ✅ OK |
| W02-kwota_zwrotu | Suma kwota_zwrotu: zwroty.csv = staging.sz_zwroty | 92741.31 | 92741.31 | ✅ OK |
| W02-cena | Suma cena: edycje.csv = staging.sz_edycje | 93075.50 | 93075.50 | ✅ OK |
| W03-kursy | Duplikaty klucza kod_kursu w staging.sz_kursy | 0 | 0 | ✅ OK |
| W04-kursy | Puste wartości klucza kod_kursu w staging.sz_kursy | 0 | 0 | ✅ OK |
| W03-edycje | Duplikaty klucza kod_edycji w staging.sz_edycje | 0 | 0 | ✅ OK |
| W04-edycje | Puste wartości klucza kod_edycji w staging.sz_edycje | 0 | 0 | ✅ OK |
| W03-klienci | Duplikaty klucza kod_klienta w staging.sz_klienci | 0 | 0 | ✅ OK |
| W04-klienci | Puste wartości klucza kod_klienta w staging.sz_klienci | 0 | 0 | ✅ OK |
| W03-uczestnicy | Duplikaty klucza id_uczestnika_zrodlo w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W04-uczestnicy | Puste wartości klucza id_uczestnika_zrodlo w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W03-rabaty | Duplikaty klucza kod_rabatu w staging.sz_rabaty | 0 | 0 | ✅ OK |
| W04-rabaty | Puste wartości klucza kod_rabatu w staging.sz_rabaty | 0 | 0 | ✅ OK |
| W03-zamowienia | Duplikaty klucza kod_zamowienia w staging.sz_zamowienia | 0 | 0 | ✅ OK |
| W04-zamowienia | Puste wartości klucza kod_zamowienia w staging.sz_zamowienia | 0 | 0 | ✅ OK |
| W03-zapisy | Duplikaty klucza kod_zapisu w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W04-zapisy | Puste wartości klucza kod_zapisu w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W03-zwroty | Duplikaty klucza kod_zwrotu w staging.sz_zwroty | 0 | 0 | ✅ OK |
| W04-zwroty | Puste wartości klucza kod_zwrotu w staging.sz_zwroty | 0 | 0 | ✅ OK |
| W05-edycja-kurs | Edycje bez kursu w katalogu | 0 | 0 | ✅ OK |
| W05-zapis-edycja | Zapisy bez istniejącej edycji | 0 | 0 | ✅ OK |
| W05-zapis-uczestn | Zapisy bez istniejącego uczestnika | 0 | 0 | ✅ OK |
| W05-zapis-klient | Zapisy bez istniejącego klienta | 0 | 0 | ✅ OK |
| W05-uczestn-klient | Uczestnicy bez istniejącego klienta | 0 | 0 | ✅ OK |
| W05-zapis-zamowien | Zapisy bez istniejącego zamówienia | 0 | 0 | ✅ OK |
| W05-zamow-klient | Zamówienia bez istniejącego klienta | 0 | 0 | ✅ OK |
| W05-zwrot-zapis | Zwroty do nieistniejącego zapisu | 0 | 0 | ✅ OK |
| W05-zapis-rabat | Zapisy z kodem rabatu spoza słownika rabaty.csv | 0 | 0 | ✅ OK |
| W06-kursy | Niepoprawne daty/liczby w staging.sz_kursy | 0 | 0 | ✅ OK |
| W06-edycje | Niepoprawne daty/liczby w staging.sz_edycje | 0 | 0 | ✅ OK |
| W06-klienci | Niepoprawne daty/liczby w staging.sz_klienci | 0 | 0 | ✅ OK |
| W06-uczestnicy | Niepoprawne daty/liczby w staging.sz_uczestnicy | 0 | 0 | ✅ OK |
| W06-rabaty | Niepoprawne daty/liczby w staging.sz_rabaty | 0 | 0 | ✅ OK |
| W06-zamowienia | Niepoprawne daty/liczby w staging.sz_zamowienia | 0 | 0 | ✅ OK |
| W06-zapisy | Niepoprawne daty/liczby w staging.sz_zapisy | 0 | 0 | ✅ OK |
| W06-zwroty | Niepoprawne daty/liczby w staging.sz_zwroty | 0 | 0 | ✅ OK |
| W07-format | Nieznany kod formatu | 0 | 0 | ✅ OK |
| W07-status-edycji | Nieznany status edycji | 0 | 0 | ✅ OK |
| W07-typ-klienta | Nieznany typ klienta | 0 | 0 | ✅ OK |
| W07-status-zapisu | Nieznany status zapisu | 0 | 0 | ✅ OK |
| W07-status-platn | Nieznany status płatności | 0 | 0 | ✅ OK |
| W07-typ-zamow | Nieznany typ zamówienia | 0 | 0 | ✅ OK |
| W07-status-zamow | Nieznany status zamówienia | 0 | 0 | ✅ OK |
| W07-typ-rabatu | Nieznany typ rabatu | 0 | 0 | ✅ OK |
| W07-rabat-klient | Nieznany typ klienta w rabacie | 0 | 0 | ✅ OK |
| W07-online-lokal | Edycje online/e-learning z lokalizacją inną niż ONLINE | 0 | 0 | ✅ OK |
| W08-netto | kwota_netto = kwota_brutto - kwota_rabatu (niezgodne wiersze) | 0 | 0 | ✅ OK |
| W08-zwrot | Suma zwrotów zapisu <= kwota_netto (niezgodne zapisy) | 0 | 0 | ✅ OK |
| W10-klient-zamow | Zapis i jego zamówienie mają różnych klientów | 0 | 0 | ✅ OK |
| W10-typ-zamow | Typ zamówienia (B2B/B2C) różny od typu klienta | 0 | 0 | ✅ OK |
| W10-liczba-miejsc | Liczba miejsc w zamówieniu różna od liczby zapisów | 0 | 0 | ✅ OK |
| W10-zwrot-status | Status płatności 'zwrocona' bez zwrotu albo zwrot przy innym statusie | 0 | 0 | ✅ OK |
| W10-anul-platnosc | Zapis anulowany ze statusem 'oplacona' (wpłata bez zwrotu) | 0 | 0 | ✅ OK |
| W10-platnosc-data | Niespójna data płatności: opłacony bez daty albo nieopłacony z datą | 0 | 0 | ✅ OK |
| W10-status-zamow | Status zamówienia niezgodny ze statusami jego zapisów | 0 | 0 | ✅ OK |
| W10-rabat-klient | Rabat przeznaczony dla innego typu klienta | 0 | 0 | ✅ OK |
| W09-zakres-dat | Zakres dat zapisów 2024-10-08 – 2026-12-09, liczba miesięcy (informacyjnie) | >= 24 (pełny zbiór) | 27 | ℹ️ INFO |
