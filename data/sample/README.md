# Próbka danych `system_zapisow` (S01-08, S01-09)

Mała, w pełni fikcyjna próbka (ok. 240 KB) eksportu systemu zapisów, zgodna z **wersją 2** kontraktu
[`docs/architecture/kontrakt-system-zapisow.md`](../../docs/architecture/kontrakt-system-zapisow.md).
Służy do testów procesów ETL, zanim generator S01-07a zapisze pełny zbiór do
`data/generated/system_zapisow/` (katalog wyłączony z Git).

| Plik | Wiersze |
|---|---:|
| kursy.csv | 10 |
| edycje.csv | 52 (3 formaty, 2024-12 – 2027-01; zrealizowane, odwołane, planowane) |
| klienci.csv | 128 (8 B2B, 120 B2C) |
| uczestnicy.csv | 198 |
| rabaty.csv | 4 (2 dla B2B, 2 dla B2C; procentowe i kwotowe) |
| zamowienia.csv | 663 (240 B2B wieloosobowych, 423 B2C) |
| zapisy.csv | 1 197 (2024-10 – 2026-12; opłacone, nieopłacone, anulowane) |
| zwroty.csv | 87 (pełne przy odwołaniu/rezygnacji, częściowe przy reklamacji) |

Dane osobowe są syntetyczne (nazwiska typu „Testowa”, adresy `@example.com`).
Próbka nie spełnia wolumenów z S01-07 (300 edycji, 20 000 zapisów) – to zadanie generatora.
