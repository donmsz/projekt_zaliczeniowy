# Próbka danych `system_zapisow` (S01-08)

Mała, w pełni fikcyjna próbka (ok. 180 KB) eksportu systemu zapisów, zgodna z kontraktem
[`docs/architecture/kontrakt-system-zapisow.md`](../../docs/architecture/kontrakt-system-zapisow.md).
Służy do pierwszego ładowania i testów loadera, zanim generator S01-07a zapisze pełny zbiór do
`data/generated/system_zapisow/` (katalog wyłączony z Git).

| Plik | Wiersze |
|---|---:|
| kursy.csv | 10 |
| edycje.csv | 48 (3 formaty, 2024-12 – 2026-12) |
| klienci.csv | 128 (8 B2B, 120 B2C) |
| uczestnicy.csv | 198 |
| zapisy.csv | 1 085 (zapisy 2024-10 – 2026-11, rabaty, zwroty, anulacje) |

Dane osobowe są syntetyczne (nazwiska typu „Testowa”, adresy `@example.com`).
Próbka nie spełnia wolumenów z S01-07 (300 edycji, 20 000 zapisów) – to zadanie generatora.
