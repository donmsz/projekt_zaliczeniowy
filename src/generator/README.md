# Generator danych syntetycznych – EduPro Analytics

**Karta Trello:** S01-07a (`#97`) | **Powiązanie:** R-01, ADR-002, ADR-004, [kontrakt v2](../../docs/architecture/kontrakt-system-zapisow.md), [Data Lineage](../../docs/architecture/diagrams/Data-Lineage.md), [SCD2 i Bridge](../../docs/architecture/diagrams/SCD2_Bridge.md)

Moduł generuje w pełni syntetyczny, odtwarzalny (stały `--seed`) zbiór danych szkoleniowych firmy **EduPro** dla trzech źródeł z diagramu Data Lineage:

| Źródło | Katalog wyjściowy (`data/generated/...`) | Pliki | Wiersze (`seed=42`) |
|---|---|---|---:|
| **S1** System zapisów i sprzedaży | `system_zapisow/` | `kursy.csv`, `edycje.csv`, `klienci.csv`, `uczestnicy.csv`, `rabaty.csv`, `zamowienia.csv`, `zapisy.csv`, `zwroty.csv` | 18 / 480 / 6 000 / 9 057 / 6 / 10 613 / 22 000 / 2 115 |
| **S2** CRM (klienci B2B) | `crm/` | `crm_klienci_b2b.csv` | 200 |
| **S4** System harmonogramowania | `harmonogramowanie/` | `hr_prowadzacy.csv`, `hr_sale.csv`, `hr_przydzialy.csv` | 26 / 8 / 583 |

Katalog `data/generated/` jest wyłączony z repozytorium Git (`.gitignore`) – pliki odtwarza się lokalnie w ok. 1–2 sekundy.

## Wymagania i uruchomienie

Wymagany jest wyłącznie **Python 3.10+** (biblioteka standardowa – brak zewnętrznych pakietów do instalowania, zgodnie z `NFR-05`).

Wszystkie polecenia wykonujemy z katalogu głównego repozytorium:

```bash
# Wygenerowanie pełnego zbioru (domyślnie: seed=42, 480 edycji, >= 22 000 zapisów, 36 mies. historii)
python src/generator/generuj_sprzedaz.py

# Opcjonalna konfiguracja parametrów
python src/generator/generuj_sprzedaz.py --seed 42 --edycje 480 --zapisy-min 22000 --wyjscie data/generated