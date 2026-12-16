"""S01-15 | Test integracyjny SCD2 dla core.dim_kurs.

UWAGA: ETL nadpisuje staging i aktualizuje core. Tylko osobna baza testowa.
Wymaga EDUPRO_SCD2_TEST=1 oraz bazy edupro_test.
Uruchomienie: python -m unittest tests.etl.test_scd2 -v
"""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from uuid import uuid4

from tests.etl.test_etl_sprzedaz import PROBKA, czytaj, etl, zapisz
from common.psql import literal, psql, wartosc


class TestScd2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("EDUPRO_SCD2_TEST") != "1":
            raise unittest.SkipTest("Wymagana jawna zgoda na test w osobnej bazie")
        if wartosc("SELECT current_database()") != "edupro_test":
            raise RuntimeError("Test SCD2 dozwolony tylko w bazie edupro_test")

    def test_historia_kursu(self):
        kod = "KRS-TEST-" + uuid4().hex[:12]
        filtr = f"kod_kursu = {literal(kod)}"

        def wersje():
            return [w.split("|") for w in psql(
                "SELECT id_kursu, poziom_trudnosci, wazny_od, wazny_do, czy_aktualny "
                f"FROM core.dim_kurs WHERE {filtr} ORDER BY wazny_od, id_kursu"
            ).splitlines()]

        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            for plik in PROBKA.glob("*.csv"):
                shutil.copy(plik, kat / plik.name)
            kursy = czytaj(kat, "kursy.csv")
            edycje = czytaj(kat, "edycje.csv")
            zapisy = czytaj(kat, "zapisy.csv")
            # Wybieramy edycję z zapisem wcześniejszym niż start szkolenia.
            edycja, zapis = next(
                (e, z) for e in edycje for z in zapisy
                if e["kod_edycji"] == z["kod_edycji"]
                and "1900-01-01" < z["data_zapisu"] < e["data_rozpoczecia"] <= date.today().isoformat()
            )
            kod_edycji = literal(edycja["kod_edycji"])
            kod_zapisu = literal(zapis["kod_zapisu"])
            granica = edycja["data_rozpoczecia"]
            wzor = next(k for k in kursy if k["kod_kursu"] == edycja["kod_kursu"])
            kurs = dict(wzor, kod_kursu=kod, poziom_trudnosci="podstawowy",
                        data_modyfikacji="1900-01-01")
            kursy.append(kurs)
            edycja["kod_kursu"] = kod
            zapisz(kat, "kursy.csv", kursy)
            zapisz(kat, "edycje.csv", edycje)
            try:
                # SCD2-01: pierwsza wersja.
                self.assertEqual(etl(kat), 0)
                pierwsza = wersje()
                self.assertEqual(len(pierwsza), 1)
                stara = pierwsza[0]
                self.assertEqual(stara[1:], ["podstawowy", "1900-01-01 00:00:00",
                                            "9999-12-31 00:00:00", "t"])

                # SCD2-02/03/04/05: zmiana, historia, jedna aktualna wersja, daty.
                kurs.update(poziom_trudnosci="zaawansowany", data_modyfikacji=granica)
                zapisz(kat, "kursy.csv", kursy)
                self.assertEqual(etl(kat), 0)
                po_zmianie = wersje()
                self.assertEqual(len(po_zmianie), 2)
                stara_po, nowa = po_zmianie
                self.assertEqual(stara_po[:3], stara[:3])
                self.assertNotEqual(stara_po[0], nowa[0])
                self.assertEqual(stara_po[4], "f")
                self.assertEqual(nowa[1], "zaawansowany")
                self.assertEqual(nowa[3:], ["9999-12-31 00:00:00", "t"])
                self.assertEqual(stara_po[3], nowa[2])
                self.assertEqual(nowa[2], granica + " 00:00:00")
                self.assertLess(stara_po[2], stara_po[3])

                # SCD2-06: identyczne dane nie tworzą kolejnej wersji.
                self.assertEqual(etl(kat), 0)
                self.assertEqual(wersje(), po_zmianie)

                # SCD2-07: zapis przed zmianą, szkolenie na granicy zmiany.
                self.assertEqual(wartosc(
                    "SELECT id_kursu FROM core.fact_zapisy "
                    f"WHERE kod_zapisu = {kod_zapisu}"
                ), stara_po[0])
                self.assertEqual(wartosc(
                    "SELECT f.id_kursu FROM core.fact_szkolenia f "
                    "JOIN core.dim_edycja e USING (id_edycji) "
                    f"WHERE e.kod_edycji = {kod_edycji}"
                ), nowa[0])

                # SCD2-08: usunięcie kursu nie usuwa jego historii.
                # Przywracamy oryginalną edycję, aby zachować integralność źródła.
                shutil.copy(PROBKA / "edycje.csv", kat / "edycje.csv")
                zapisz(kat, "kursy.csv", [k for k in kursy if k["kod_kursu"] != kod])
                self.assertEqual(etl(kat), 0)
                po_usunieciu = wersje()
                self.assertEqual(len(po_usunieciu), 2)
                self.assertEqual(po_usunieciu[0], stara_po)
                self.assertEqual(po_usunieciu[1][:3], nowa[:3])
                self.assertEqual(po_usunieciu[1][4], "f")
                self.assertLess(po_usunieciu[1][2], po_usunieciu[1][3])
                self.assertLess(po_usunieciu[1][3], nowa[3])
            finally:
                # Przywraca próbkę, ale zgodnie z SCD2 zachowuje historię testową.
                self.assertEqual(etl(PROBKA), 0, "Nie udało się przywrócić próbki")


if __name__ == "__main__":
    unittest.main(verbosity=2)
