"""S01-14 | Testy przepływu danych przez warstwy staging -> core -> mart (wymagają bazy z .env).

Uruchomienie (z katalogu głównego repozytorium, po utworz_struktury.py):
    python -m unittest tests/etl/test_przeplyw_warstw.py -v

Uwaga: testy ładują próbkę data/sample/system_zapisow do bazy wskazanej w .env.

Scenariusze (kryteria akceptacji S01-14):
  F1  utworzono warstwy staging, core i mart; mart zawiera tabele faktów i wymiarów
  F2  dane przechodzą przez wszystkie etapy w kolejności, każdy etap kończy się sukcesem
  F3  weryfikacja przepływu P01–P09: wszystkie reguły spełnione
  F4  ponowne uruchomienie odtwarza identyczny mart
  F5  weryfikacja wykrywa rozjazd warstw (ręcznie usunięty wiersz w mart), odświeżenie go naprawia
  F6  błąd na wejściu zatrzymuje przepływ – core i mart bez zmian
  F7  zapytanie analityczne na schemacie gwiazdy w mart = wynik liczony ze staging
"""
from __future__ import annotations

import csv
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "etl"))

from common.psql import psql, wartosc  # noqa: E402
import uruchom_przeplyw  # noqa: E402
import weryfikuj_przeplyw  # noqa: E402

PROBKA = REPO / "data" / "sample" / "system_zapisow"
STAN_MART = ("SELECT md5((SELECT string_agg(f::text, ',' ORDER BY id_zapisu) FROM mart.fact_zapisy f) || "
             "(SELECT string_agg(s::text, ',' ORDER BY id_edycji) FROM mart.fact_szkolenia s) || "
             "(SELECT string_agg(d::text, ',' ORDER BY id_klienta) FROM mart.dim_klient d))")


def przeplyw(katalog: Path = PROBKA) -> int:
    with redirect_stdout(io.StringIO()):
        return uruchom_przeplyw.uruchom(katalog)


def etapy_ostatniego() -> list[tuple[str, str]]:
    return [tuple(w.split("|")) for w in psql(
        "SELECT etap, status FROM meta.ladowanie_etap "
        "WHERE id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie) ORDER BY rozpoczeto").splitlines()]


class TestPrzeplywWarstw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert przeplyw() == 0, "przepływ na próbce nie powiódł się"

    @classmethod
    def tearDownClass(cls):
        przeplyw()

    def test_f1_warstwy_i_tabele_mart(self):
        schematy = set(psql("SELECT schema_name FROM information_schema.schemata "
                            "WHERE schema_name IN ('staging', 'core', 'mart')").splitlines())
        self.assertEqual(schematy, {"staging", "core", "mart"})
        tabele = set(psql("SELECT table_name FROM information_schema.tables WHERE table_schema = 'mart' "
                          "AND table_type = 'BASE TABLE'").splitlines())
        self.assertTrue({"fact_zapisy", "fact_szkolenia"} <= tabele)
        self.assertGreaterEqual(len([t for t in tabele if t.startswith("dim_")]), 5)
        for t in tabele:
            with self.subTest(tabela=t):
                self.assertGreater(int(wartosc(f"SELECT count(*) FROM mart.{t}")), 0, f"mart.{t} jest pusta")

    def test_f2_etapy_przetwarzania(self):
        self.assertEqual(etapy_ostatniego(), [("staging", "sukces"), ("weryfikacja_importu", "sukces"), ("core", "sukces"),
                                              ("mart", "sukces"), ("weryfikacja_przeplywu", "sukces")])

    def test_f3_reguly_przeplywu(self):
        with redirect_stdout(io.StringIO()):
            reguly = weryfikuj_przeplyw.sprawdz()
        self.assertGreaterEqual(len(reguly), 20)
        bledne = [(k, s, c, m) for k, _, s, c, m, ok in reguly if not ok]
        self.assertEqual(bledne, [])

    def test_f4_ponowne_uruchomienie(self):
        przed = wartosc(STAN_MART)
        self.assertEqual(przeplyw(), 0)
        self.assertEqual(wartosc(STAN_MART), przed)

    def test_f5_wykrycie_rozjazdu_warstw(self):
        psql("DELETE FROM mart.fact_zapisy WHERE id_zapisu = (SELECT min(id_zapisu) FROM mart.fact_zapisy)")
        with redirect_stdout(io.StringIO()):
            bledne = {k for k, *_, ok in weryfikuj_przeplyw.sprawdz() if not ok}
        self.assertIn("P01-zapisy", bledne)
        self.assertIn("P02-kwota_netto", bledne)
        uruchom_przeplyw.odswiez_mart()
        with redirect_stdout(io.StringIO()):
            self.assertTrue(all(x[-1] for x in weryfikuj_przeplyw.sprawdz()))

    def test_f6_blad_wejscia_nie_zmienia_warstw(self):
        przed = wartosc(STAN_MART)
        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            for p in PROBKA.glob("*.csv"):
                shutil.copy(p, kat / p.name)
            with (kat / "zapisy.csv").open(encoding="utf-8", newline="") as f:
                wiersze = list(csv.DictReader(f))
            wiersze[0]["kod_edycji"] = "ED-NIEISTNIEJE"          # łamie W05
            with (kat / "zapisy.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(wiersze[0]), lineterminator="\n")
                w.writeheader(); w.writerows(wiersze)
            self.assertEqual(przeplyw(kat), 1)
        self.assertEqual(dict(etapy_ostatniego()),
                         {"staging": "sukces", "weryfikacja_importu": "blad", "core": "pominiety", "mart": "pominiety"})
        self.assertEqual(wartosc(STAN_MART), przed)
        # staging zawiera teraz odrzuconą paczkę – przywracamy poprawne dane dla kolejnych testów
        self.assertEqual(przeplyw(), 0)

    def test_f7_zapytanie_na_gwiezdzie(self):
        # przychód netto wg formatu i roku zapisu: schemat gwiazdy w mart vs surowe dane staging
        mart = psql("SELECT f.nazwa_formatu, d.rok, sum(z.przychod_netto) FROM mart.fact_zapisy z "
                    "JOIN mart.dim_format f USING (id_formatu) JOIN mart.dim_data d USING (id_daty) "
                    "GROUP BY 1, 2 ORDER BY 1, 2")
        stg = psql("SELECT f.nazwa_formatu, extract(year FROM z.data_zapisu::date)::int, "
                   "sum(z.kwota_netto::numeric - coalesce(w.s, 0)) "
                   "FROM staging.sz_zapisy z JOIN staging.sz_edycje e USING (kod_edycji) "
                   "JOIN core.dim_format f ON f.kod_formatu = e.kod_formatu "
                   "LEFT JOIN (SELECT kod_zapisu, sum(kwota_zwrotu::numeric) s FROM staging.sz_zwroty GROUP BY 1) w USING (kod_zapisu) "
                   "WHERE coalesce(z.data_platnosci, '') <> '' GROUP BY 1, 2 ORDER BY 1, 2")
        self.assertTrue(mart)
        self.assertEqual(mart, stg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
