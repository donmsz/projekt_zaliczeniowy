# Próbka danych `finanse` (S01-11)

`fin_koszty_edycji.csv` – koszty 52 edycji z próbki [`system_zapisow`](../system_zapisow), w pełni fikcyjne,
zgodne z [kontraktem S6](../../../docs/architecture/kontrakt-finanse.md). Plik powstał generatorem S01-07c
(`generuj_finanse_ankiety.py --wejscie data/sample`, seed 42).

    python src/etl/uruchom_przeplyw.py --wejscie data/sample/system_zapisow
    python src/etl/finance/etl_finanse.py --wejscie data/sample/finanse
