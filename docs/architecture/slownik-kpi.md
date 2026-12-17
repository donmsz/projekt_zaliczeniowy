# Słownik biznesowy KPI – EduPro

## S01-16 – KPI przychodów i liczby zapisów

| KPI | Definicja | Sposób obliczania | Jednostka |
|---|---|---|---|
| Przychód netto | Przychód po uwzględnieniu rabatów i zwrotów | SUM(przychod_netto) | PLN |
| Liczba opłaconych zapisów | Liczba zapisów, dla których wpłynęła płatność | COUNTROWS przy czy_oplacony = TRUE | szt. |
| Wartość rabatów | Suma rabatów opłaconych zapisów | SUM(kwota_rabatu) przy czy_oplacony = TRUE | PLN |
| Wartość zwrotów | Łączna wartość zwróconych środków | SUM(kwota_zwrotu) | PLN |

## Źródło danych

Hurtownia PostgreSQL, tabela mart.fact_zapisy.
Miary zaimplementowano w języku DAX w Power BI.

## Zasady biznesowe

- Nieopłacone zapisy nie generują przychodu.
- Zwroty pomniejszają przychód netto.
- Zwrócone zapisy pozostają w liczbie opłaconych zapisów, jeżeli wcześniej wpłynęła płatność.
- Filtrowanie okresu odbywa się według daty zapisu.
- Model umożliwia analizę według kursu, formatu, okresu, klienta i kanału sprzedaży.

## Weryfikacja na danych przykładowych

| KPI | Wynik |
|---|---:|
| Przychód netto | 1 771 820,08 PLN |
| Liczba opłaconych zapisów | 1183 |
| Wartość rabatów | 175 131,11 PLN |
| Wartość zwrotów | 92 741,31 PLN |

Wyniki uzyskane w Power BI są zgodne z danymi hurtowni.
