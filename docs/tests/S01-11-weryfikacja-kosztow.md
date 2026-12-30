# Weryfikacja importu – źródło `finanse` (ładowanie #2)

- **Data weryfikacji:** 2026-12-30 21:22
- **Plik:** `data/sample/finanse/fin_koszty_edycji.csv`
- **Wynik:** 16/16 reguł kontrolnych spełnionych (+ 6 informacyjnych)

| Kod | Opis | Oczekiwano | Otrzymano | Wynik |
|---|---|---:|---:|:---:|
| K01-wiersze | Liczba wierszy pliku = staging.fin_koszty_edycji (> 0) | 52 | 52 | OK |
| K02-puste | Wiersze z pustym polem wymaganym | 0 | 0 | OK |
| K03-klucz | Duplikaty klucza kosztu | 0 | 0 | OK |
| K04-edycja | Edycje z więcej niż jednym wierszem kosztów | 0 | 0 | OK |
| K05-koszt_trenerow | Niepoprawne kwoty w koszt_trenerow | 0 | 0 | OK |
| K05-koszt_sali_platf | Niepoprawne kwoty w koszt_sali_platformy | 0 | 0 | OK |
| K05-koszt_materialow | Niepoprawne kwoty w koszt_materialow | 0 | 0 | OK |
| K05-koszt_cateringu | Niepoprawne kwoty w koszt_cateringu | 0 | 0 | OK |
| K05-koszt_calkowity | Niepoprawne kwoty w koszt_calkowity | 0 | 0 | OK |
| K06-suma | Wiersze, w których suma składników <> koszt_calkowity | 0 | 0 | OK |
| K07-edycja | Koszty edycji nieistniejących w hurtowni | 0 | 0 | OK |
| K08-kurs-format | Kurs lub format niezgodny z edycją | 0 | 0 | OK |
| K09-data | Niepoprawne daty księgowania lub daty spoza kalendarza | 0 | 0 | OK |
| K10-status | Status rozliczenia spoza słownika | 0 | 0 | OK |
| K11-catering | Catering na szkoleniu zdalnym | 0 | 0 | OK |
| K13-utrata | Edycje, które straciłyby koszty (brak ich w pliku) | 0 | 0 | OK |
| K12-bez-kosztow | Edycje w hurtowni bez danych o kosztach | 0 | 0 | INFO |
| K12-koszt_trenerow | Kategoria koszt_trenerow: suma [zł] | > 0 | 195912.86 | INFO |
| K12-koszt_sal | Kategoria koszt_sal: suma [zł] | > 0 | 47840.00 | INFO |
| K12-koszt_cateringu | Kategoria koszt_cateringu: suma [zł] | > 0 | 38105.00 | INFO |
| K12-koszt_materialow | Kategoria koszt_materialow: suma [zł] | > 0 | 100144.00 | INFO |
| K12-koszt_licencji | Kategoria koszt_licencji: suma [zł] | > 0 | 164327.60 | INFO |
