"""S01-11 | Testy ETL danych finansowych (wymagają działającej bazy z .env).

Uruchomienie (z katalogu głównego repozytorium, po utworz_struktury.py):
    python -m unittest tests/etl/test_etl_finanse.py -v

Uwaga: testy ładują próbki z data/sample do bazy wskazanej w .env (nadpisują dane).

Scenariusze (kryteria akceptacji S01-11):
  K1  proces odczytuje plik CSV – koszty w mart = koszty w pliku
  K2  plik Excel z tymi samymi danymi daje identyczny wynik
  K3  rozpoznane jest 5 kategorii: trenerzy, sale, catering, materiały, licencje
  K4  koszty są przypisane do właściwych edycji
  K5  każda niepoprawna wartość jest wykrywana właściwą regułą, a core i mart zostają bez zmian
  K6  dane wystarczają do wyliczenia marży; koszty przetrwają ponowne ładowanie sprzedaży
  K7  plik, w którym brakuje edycji z kosztami (np. ucięty), jest odrzucany; za jawną zgodą koszty są usuwane
  K8  brak pliku, zły nagłówek i uszkodzony Excel kończą się kodem 2 bez rejestracji ładowania
"""
from __future__ import annotations

import csv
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
from finance import etl_finanse  # noqa: E402
from finance.kontrakt import KOLUMNY, SKLADNIKI  # noqa: E402
import uruchom_przeplyw  # noqa: E402

SPRZEDAZ = REPO / "data" / "sample" / "system_zapisow"
PROBKA = REPO / "data" / "sample" / "finanse" / "fin_koszty_edycji.csv"
# teksty wpisane w komórkach (inlineStr) oraz we wspólnej tabeli (sharedStrings) – tak zapisuje Microsoft Excel
EXCELE = [REPO / "tests" / "etl" / "dane" / n for n in ("fin_koszty_edycji.xlsx", "fin_koszty_edycji_excel.xlsx")]
KOSZTY_MART = ("SELECT e.kod_edycji, s.koszt_trenerow, s.koszt_sal, s.koszt_cateringu, s.koszt_materialow, "
               "s.koszt_licencji, s.koszt_szkolenia, s.status_kosztow "
               "FROM mart.fact_szkolenia s JOIN mart.dim_edycja e USING (id_edycji) ORDER BY 1")


def cicho(funkcja, *args):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return funkcja(*args)


def etl(sciezka: Path = PROBKA, *args) -> int:
    return cicho(etl_finanse.uruchom, sciezka, *args)


class TestEtlFinanse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert cicho(uruchom_przeplyw.uruchom, SPRZEDAZ) == 0, "ładowanie sprzedaży nie powiodło się"
        with PROBKA.open(encoding="utf-8", newline="") as f:
            cls.wiersze = list(csv.DictReader(f))

    def setUp(self):
        self.assertEqual(etl(), 0)

    def zaladuj_zmienione(self, wiersze: list[dict], *args) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            plik = Path(tmp) / "fin_koszty_edycji.csv"
            with plik.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=KOLUMNY)
                w.writeheader()
                w.writerows(wiersze)
            return etl(plik, *args)

    def test_k1_csv(self):
        self.assertEqual(int(wartosc("SELECT count(koszt_szkolenia) FROM mart.fact_szkolenia")), len(self.wiersze))
        self.assertEqual(Decimal(wartosc("SELECT sum(koszt_szkolenia) FROM mart.fact_szkolenia")),
                         sum(Decimal(w["koszt_calkowity"]) for w in self.wiersze))

    def test_k2_excel(self):
        z_csv = psql(KOSZTY_MART)
        for plik in EXCELE:
            with self.subTest(plik=plik.name):
                self.assertEqual(etl_finanse.czytaj_plik(plik)[0][5], self.wiersze[0]["data_ksiegowania"])
                psql("UPDATE core.fact_szkolenia SET koszt_szkolenia = 0")
                self.assertEqual(etl(plik), 0)
                self.assertEqual(psql(KOSZTY_MART), z_csv)

    def test_k3_kategorie(self):
        sumy = [Decimal(x) for x in psql(
            "SELECT sum(koszt_trenerow), sum(koszt_sal), sum(koszt_cateringu), sum(koszt_materialow), "
            "sum(koszt_licencji) FROM mart.fact_szkolenia").split("|")]
        self.assertTrue(all(s > 0 for s in sumy), sumy)
        sala = sum(Decimal(w["koszt_sali_platformy"]) for w in self.wiersze if w["kod_formatu"] == "STACJ")
        platforma = sum(Decimal(w["koszt_sali_platformy"]) for w in self.wiersze if w["kod_formatu"] != "STACJ")
        self.assertEqual((sumy[1], sumy[4]), (sala, platforma))

    def test_k4_przypisanie_do_edycji(self):
        w_mart = {w.split("|")[0]: Decimal(w.split("|")[6]) for w in psql(KOSZTY_MART).splitlines()}
        self.assertEqual(w_mart, {w["kod_edycji"]: Decimal(w["koszt_calkowity"]) for w in self.wiersze})

    def test_k5_niepoprawne_wartosci(self):
        zdalna = next(i for i, w in enumerate(self.wiersze) if w["kod_formatu"] != "STACJ")
        przypadki = [
            ("K02-puste", 0, {"koszt_materialow": ""}),
            ("K03-klucz", 0, {"kod_kosztu_edycji": self.wiersze[1]["kod_kosztu_edycji"]}),
            ("K04-edycja", 0, {"kod_edycji": self.wiersze[1]["kod_edycji"]}),
            ("K05-koszt_trenerow", 0, {"koszt_trenerow": "-100.00"}),
            ("K05-koszt_trenerow", 0, {"koszt_trenerow": "1 200,50"}),
            ("K05-koszt_trenerow", 0, {"koszt_trenerow": "NaN"}),
            ("K05-koszt_trenerow", 0, {"koszt_trenerow": "10.005"}),
            ("K06-suma", 0, {"koszt_calkowity": "1.00"}),
            ("K06-suma", 0, {"koszt_calkowity": "999999.00"}),
            ("K07-edycja", 0, {"kod_edycji": "ED-NIEISTNIEJE"}),
            ("K08-kurs-format", 0, {"kod_kursu": "KRS-INNY"}),
            ("K08-kurs-format", zdalna, {"kod_formatu": "ELEARN" if self.wiersze[zdalna]["kod_formatu"] == "ONLINE" else "ONLINE"}),
            ("K09-data", 0, {"data_ksiegowania": "2025-02-30"}),
            ("K09-data", 0, {"data_ksiegowania": "1999-01-01"}),
            ("K10-status", 0, {"status_rozliczenia": "zaplacony"}),
            ("K11-catering", zdalna, {"koszt_cateringu": "50.00"}),
        ]
        przed = psql(KOSZTY_MART)
        for regula, nr, zmiana in przypadki:
            with self.subTest(regula=regula, zmiana=zmiana):
                wiersze = [dict(w) for w in self.wiersze]
                wiersze[nr].update(zmiana)
                self.assertEqual(self.zaladuj_zmienione(wiersze), 1)
                bledy = psql("SELECT kod_reguly, otrzymano FROM meta.weryfikacja_importu WHERE wynik = 'BLAD' AND id_ladowania = "
                             "(SELECT max(id_ladowania) FROM meta.ladowanie)").splitlines()
                otrzymano = dict(b.split("|", 1) for b in bledy)
                self.assertIn(regula, otrzymano)
                kod = wiersze[nr]["kod_kosztu_edycji" if regula == "K03-klucz" else "kod_edycji"]
                self.assertIn(kod, otrzymano[regula])             # komunikat wskazuje błędny wiersz
        self.assertEqual(self.zaladuj_zmienione([]), 1)      # sam nagłówek
        self.assertEqual(psql(KOSZTY_MART), przed)
        cicho(uruchom_przeplyw.odswiez_mart)                 # core także bez zmian
        self.assertEqual(psql(KOSZTY_MART), przed)

    def test_k6_marza(self):
        przed = psql(KOSZTY_MART)
        self.assertEqual(cicho(uruchom_przeplyw.uruchom, SPRZEDAZ), 0)
        self.assertEqual(psql(KOSZTY_MART), przed)
        braki = wartosc("SELECT count(*) FROM mart.fact_szkolenia WHERE czy_zrealizowana "
                        "AND (przychod_netto - koszt_szkolenia) IS NULL")
        self.assertEqual(braki, "0")
        self.assertEqual(wartosc("SELECT count(*) FROM mart.fact_szkolenia s JOIN mart.dim_edycja e USING (id_edycji) "
                                 "WHERE (e.status_edycji = 'Planowana') <> (s.status_kosztow = 'Planowany')"), "0")

    def test_k7_usuniecie_w_zrodle(self):
        przed = psql(KOSZTY_MART)
        for wiersze in (self.wiersze[:2], self.wiersze[1:]):          # ucięty plik i jeden brakujący wiersz
            self.assertEqual(self.zaladuj_zmienione(wiersze), 1)
            self.assertEqual(wartosc("SELECT wynik FROM meta.weryfikacja_importu WHERE kod_reguly = 'K13-utrata' "
                                     "AND id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie)"), "BLAD")
        cicho(uruchom_przeplyw.odswiez_mart)
        self.assertEqual(psql(KOSZTY_MART), przed)
        self.assertEqual(self.zaladuj_zmienione(self.wiersze[1:], None, True), 0)
        self.assertEqual(psql(KOSZTY_MART.replace("ORDER BY", "WHERE s.koszt_szkolenia IS NULL ORDER BY")),
                         self.wiersze[0]["kod_edycji"] + "|" * (len(SKLADNIKI) + 3))

    def test_k8_zly_plik(self):
        przed = wartosc("SELECT max(id_ladowania) FROM meta.ladowanie")
        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            self.assertEqual(etl(kat), 2)
            (kat / "fin_koszty_edycji.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            self.assertEqual(etl(kat), 2)
            (kat / "fin_koszty_edycji.xlsx").write_bytes(b"to nie jest zip")
            self.assertEqual(etl(kat), 2)                                    # dwa pliki naraz
            self.assertEqual(etl(kat / "fin_koszty_edycji.xlsx"), 2)         # uszkodzony Excel
        self.assertEqual(wartosc("SELECT max(id_ladowania) FROM meta.ladowanie"), przed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
