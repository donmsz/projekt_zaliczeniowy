# Kontrakt danych – źródło S6: koszty edycji

**Wersja:** 1 (S01-11) | **Zadanie:** S01-11 (#31) | **Powiązanie:** R-01, S01-07c (#99), S01-19 (marża)  
**Kod:** [`src/etl/finance/kontrakt.py`](../../src/etl/finance/kontrakt.py) – jedyne źródło prawdy o kolumnach i kategoriach.

Plik `fin_koszty_edycji.csv` **albo** `fin_koszty_edycji.xlsx` (pierwszy arkusz), jeden wiersz na edycję, pełny stan kosztów.

- CSV: UTF-8 (dopuszczalny BOM), separator `,`, kropka dziesiętna. Excel: kwoty jako liczby, data jako data albo tekst `RRRR-MM-DD`.
- Nagłówek dokładnie jak niżej, wszystkie pola wymagane. Kwoty netto w PLN, ≥ 0, do 2 miejsc po przecinku.

| Kolumna | Opis |
|---|---|
| kod_kosztu_edycji | klucz, np. `KOS-00001` |
| kod_edycji | edycja w systemie zapisów – do niej przypisywany jest koszt |
| kod_kursu, kod_formatu | kontrolnie: muszą być zgodne z edycją |
| status_edycji | informacyjnie; w hurtowni obowiązuje status z systemu zapisów |
| data_ksiegowania | data księgowania (dla `planowany`: planowany start edycji) |
| koszt_trenerow, koszt_sali_platformy, koszt_materialow, koszt_cateringu | składniki |
| koszt_calkowity | suma składników |
| status_rozliczenia | `rozliczony`, `w_trakcie`, `planowany`, `odwolany` |

## Kategorie kosztów w hurtowni

| Kategoria (`core` i `mart.fact_szkolenia`) | Źródło |
|---|---|
| `koszt_trenerow` | `koszt_trenerow` |
| `koszt_sal` | `koszt_sali_platformy`, gdy `kod_formatu = STACJ` |
| `koszt_cateringu` | `koszt_cateringu` |
| `koszt_materialow` | `koszt_materialow` |
| `koszt_licencji` | `koszt_sali_platformy`, gdy format to `ONLINE` lub `ELEARN` |

Źródło księguje salę i platformę w jednej kolumnie. Rozdział według formatu jest założeniem projektowym:
szkolenie stacjonarne płaci za salę, zdalne za licencję platformy.

`koszt_szkolenia` = suma pięciu kategorii. `NULL` oznacza brak danych o kosztach, a nie koszt 0 zł.

## Weryfikacja

Reguły K01–K13 opisuje [`weryfikuj_koszty.py`](../../src/etl/finance/weryfikuj_koszty.py), wyniki trafiają do
`meta.weryfikacja_importu`. Jeden błąd zatrzymuje całą paczkę: `core` i `mart` pozostają bez zmian.
Plik, w którym brakuje edycji mających już koszty (np. ucięty), jest odrzucany (K13). Gdy usunięcie jest zamierzone,
służy do tego opcja `--pozwol-usunac`. Przy pierwszym ładowaniu nie ma z czym porównać, dlatego proces wypisuje
ostrzeżenie, jeżeli zrealizowane edycje nie mają kosztów.
Wynik dla próbki: [S01-11-weryfikacja-kosztow.md](../tests/S01-11-weryfikacja-kosztow.md).

## Marża (dla S01-19)

```sql
SELECT e.kod_edycji, s.przychod_netto, s.koszt_szkolenia, s.przychod_netto - s.koszt_szkolenia AS marza
FROM mart.fact_szkolenia s JOIN mart.dim_edycja e USING (id_edycji)
WHERE s.czy_zrealizowana AND s.koszt_szkolenia IS NOT NULL;
```

Koszty `Planowany` to budżet – nie należy ich łączyć z wykonaniem. Koszty marketingu i plan sprzedaży
(`fin_koszty_marketingu`, `fin_plan_sprzedazy`) nie są kosztami edycji i pozostają poza zakresem S01-11.
