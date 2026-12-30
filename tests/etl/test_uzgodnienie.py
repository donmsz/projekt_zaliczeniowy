"""S01-25 | Testy uzgodnienia hurtowni z systemem źródłowym (wymagają bazy z .env).

Uruchomienie (z katalogu głównego repozytorium, po utworz_struktury.py):
    python -m unittest tests/etl/test_uzgodnienie.py -v

Uwaga: testy ładują próbkę do bazy wskazanej w .env i celowo psują mart (na końcu go odświeżają).

Scenariusze (kryteria akceptacji S01-25):
  U1  zgodne dane: przychód i liczby zapisów równe, brak rozbieżności, wynik zapisany w meta
  U2  różnica kwoty w tolerancji 0,1%: wynik ZGODNE, ale rozbieżny zapis jest zgłoszony
  U3  różnica kwoty powyżej 0,1%: błąd i kod wyjścia 1
  U4  brakujący i nadmiarowy zapis są wskazane z kodem
  U5  błędy, które znoszą się w sumie ogólnej, są wykrywane w podziale na miesiące
  U6  granica tolerancji: dokładnie 0,1% przechodzi, więcej już nie; źródło równe 0
  U8  zapis powtórzony w mart jest liczony tyle razy, ile widzi go raport, i zgłaszany
  U7  raport Markdown dokumentuje wynik; brak plików źródłowych = kod 2
"""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "etl"))

from common.psql import psql, wartosc  # noqa: E402
import uruchom_przeplyw  # noqa: E402
import uzgodnij_ze_zrodlem as uzg  # noqa: E402

PROBKA = REPO / "data" / "sample" / "system_zapisow"


def uzgodnij(*args) -> tuple[int, str]:
    wyjscie = io.StringIO()
    with redirect_stdout(wyjscie), redirect_stderr(wyjscie):
        kod = uzg.uruchom(*(args or (PROBKA,)))
    return kod, wyjscie.getvalue()


class TestUzgodnienie(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with redirect_stdout(io.StringIO()):
            assert uruchom_przeplyw.uruchom(PROBKA) == 0, "przepływ na próbce nie powiódł się"

    def setUp(self):
        self.addCleanup(uruchom_przeplyw.odswiez_mart)

    def test_u1_zgodne(self):
        kod, tekst = uzgodnij()
        self.assertEqual(kod, 0, tekst)
        self.assertEqual(psql("SELECT count(*) FROM meta.v_ostatnie_uzgodnienie WHERE wynik <> 'OK' OR roznica <> 0"), "0")
        # wartości wzorcowe ze słownika KPI (S01-16)
        self.assertEqual(psql("SELECT miara, hurtownia FROM meta.v_ostatnie_uzgodnienie WHERE zakres = 'ogolem' ORDER BY 1"),
                         "liczba_oplaconych|1183.00\nliczba_zapisow|1197.00\nprzychod_netto|1771820.08")

    def test_u2_roznica_w_tolerancji(self):
        kod_z = wartosc("SELECT max(kod_zapisu) FROM mart.fact_zapisy WHERE czy_oplacony")
        psql(f"UPDATE mart.fact_zapisy SET przychod_netto = przychod_netto + 1 WHERE kod_zapisu = '{kod_z}'")
        kod, tekst = uzgodnij()
        self.assertEqual(kod, 0, tekst)
        self.assertIn(f"[UWAGA] {kod_z}: przychód", tekst)
        self.assertEqual(psql("SELECT klucz, roznica FROM meta.v_ostatnie_uzgodnienie WHERE wynik = 'UWAGA'"), f"{kod_z}|1.00")

    def test_u3_roznica_powyzej_tolerancji(self):
        psql("UPDATE mart.fact_zapisy SET przychod_netto = przychod_netto * 1.002")
        kod, tekst = uzgodnij()
        self.assertEqual(kod, 1)
        self.assertIn("NIEZGODNE", tekst)
        self.assertEqual(wartosc("SELECT wynik FROM meta.v_ostatnie_uzgodnienie "
                                 "WHERE zakres = 'ogolem' AND miara = 'przychod_netto'"), "BLAD")

    def test_u4_brak_i_nadmiar(self):
        usuniety, zmieniony = psql("SELECT kod_zapisu FROM mart.fact_zapisy ORDER BY kod_zapisu LIMIT 2").splitlines()
        psql(f"DELETE FROM mart.fact_zapisy WHERE kod_zapisu = '{usuniety}'",
             f"UPDATE mart.fact_zapisy SET kod_zapisu = 'ZAP-OBCY' WHERE kod_zapisu = '{zmieniony}'")
        kod, tekst = uzgodnij()
        self.assertEqual(kod, 1)
        self.assertIn(f"{usuniety}: brak w hurtowni", tekst)
        self.assertIn("ZAP-OBCY: nadmiarowy w hurtowni", tekst)

    def test_u5_znoszace_sie_bledy(self):
        pary = psql("SELECT min(f.id_zapisu) FROM mart.fact_zapisy f JOIN mart.dim_data d USING (id_daty) "
                    "WHERE f.przychod_netto > 500 GROUP BY d.rok_miesiac ORDER BY 1 LIMIT 2").splitlines()
        psql(f"UPDATE mart.fact_zapisy SET przychod_netto = przychod_netto + 500 WHERE id_zapisu = {pary[0]}",
             f"UPDATE mart.fact_zapisy SET przychod_netto = przychod_netto - 500 WHERE id_zapisu = {pary[1]}")
        self.assertEqual(uzgodnij()[0], 1)
        self.assertEqual(wartosc("SELECT count(*) FROM meta.v_ostatnie_uzgodnienie WHERE zakres = 'ogolem' AND wynik = 'BLAD'"), "0")
        self.assertEqual(wartosc("SELECT count(*) FROM meta.v_ostatnie_uzgodnienie WHERE zakres = 'miesiac' AND wynik = 'BLAD'"), "2")

    def test_u6_granica_tolerancji(self):
        def wynik(zrodlo: str, hurtownia: str) -> str:
            a, b = ({"Z1": uzg.Zapis(Decimal(v), True, "2026-01", "K")} for v in (zrodlo, hurtownia))
            return next(p.wynik for p in uzg.porownaj(a, b) if p.zakres == "ogolem" and p.miara == "przychod_netto")
        self.assertEqual(wynik("1000.00", "1001.00"), "OK")
        self.assertEqual(wynik("1000.00", "999.00"), "OK")
        self.assertEqual(wynik("1000.00", "1001.01"), "BLAD")
        self.assertEqual(wynik("0", "0.01"), "BLAD")
        self.assertTrue(all(p.wynik != "OK" for p in uzg.porownaj({"Z1": uzg.Zapis(Decimal(1), True, "2026-01", "K")}, {})))

    def test_u8_powtorzone_zapisy(self):
        kolumny = psql("SELECT string_agg(column_name, ', ' ORDER BY ordinal_position) FROM information_schema.columns "
                       "WHERE table_schema = 'mart' AND table_name = 'fact_zapisy' AND column_name <> 'id_zapisu'")
        kopia = (f"INSERT INTO mart.fact_zapisy (id_zapisu, {kolumny}) "
                 f"SELECT id_zapisu + 1000000, {kolumny} FROM mart.fact_zapisy")
        jeden = wartosc("SELECT min(kod_zapisu) FROM mart.fact_zapisy WHERE przychod_netto > 0")
        psql(f"{kopia} WHERE kod_zapisu = '{jeden}'")
        self.assertIn(f"{jeden} #2: powtórzony w hurtowni", uzgodnij()[1])
        uruchom_przeplyw.odswiez_mart()
        psql(kopia)
        self.assertEqual(uzgodnij()[0], 1)
        self.assertEqual(psql("SELECT miara, hurtownia FROM meta.v_ostatnie_uzgodnienie WHERE zakres = 'ogolem' ORDER BY 1"),
                         "liczba_oplaconych|2366.00\nliczba_zapisow|2394.00\nprzychod_netto|3543640.16")

    def test_u7_raport_i_brak_plikow(self):
        with tempfile.TemporaryDirectory() as tmp:
            raport = Path(tmp) / "raport.md"
            self.assertEqual(uzgodnij(PROBKA, raport)[0], 0)
            tresc = raport.read_text(encoding="utf-8")
            self.assertIn("✅ ZGODNE", tresc)
            self.assertIn("1 771 820.08", tresc)
            self.assertEqual(uzgodnij(Path(tmp))[0], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
