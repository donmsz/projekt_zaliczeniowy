"""S01-09 | Testy procesu ETL danych sprzedażowych (wymagają działającej bazy z .env).

Uruchomienie (z katalogu głównego repozytorium, po utworz_struktury.py):
    python -m unittest tests/etl/test_etl_sprzedaz.py -v

Uwaga: testy ładują próbkę data/sample/system_zapisow do bazy wskazanej w .env
(nadpisują staging i aktualizują core). Nie uruchamiać na bazie z danymi produkcyjnymi.

Scenariusze (kryteria akceptacji S01-09):
  T1  proces odczytuje dane sprzedażowe – liczności core = liczności plików (kursy: aktualne wersje)
  T2  zamówienia B2B i B2C – oba typy obecne, zapisy przypisane do zamówień, B2B wieloosobowe
  T3  zapisy opłacone i anulowane są rozróżnione zgodnie ze źródłem
  T4  dane trafiają do hurtowni – sumy kwot w core = sumy w plikach
  T5  ponowne uruchomienie – identyczny stan core (klucze, kwoty, statusy)
  T6  zmiana w źródle aktualizuje istniejący wiersz (bez duplikatu)
  T7  błędne dane – weryfikacja zatrzymuje proces, core bez zmian
  T8  RODO – w core nie ma kolumn z danymi osobowymi uczestników ani klientów B2C
  T9  rekord usunięty w źródle znika z core, a po przywróceniu wraca (pełny stan źródła)
"""
from __future__ import annotations

import csv
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "etl"))

from common.psql import psql, wartosc  # noqa: E402
from sales import etl_sprzedaz  # noqa: E402
from sales.zaladuj_system_zapisow import zamknij_ladowanie  # noqa: E402

PROBKA = REPO / "data" / "sample" / "system_zapisow"
STAN_CORE = ("SELECT md5(string_agg(kod_zapisu || '|' || id_zapisu || '|' || kwota_netto || '|' || kwota_zwrotu "
             "|| '|' || status_platnosci || '|' || czy_anulowany, ',' ORDER BY kod_zapisu)) FROM core.fact_zapisy")


def etl(katalog: Path) -> int:
    with redirect_stdout(io.StringIO()):
        id_l, kod = etl_sprzedaz.uruchom(katalog)
        if id_l is not None and kod == 0:
            zamknij_ladowanie(id_l, True, "test")
    return kod


def czytaj(katalog: Path, plik: str) -> list[dict]:
    with (katalog / plik).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def zapisz(katalog: Path, plik: str, wiersze: list[dict]) -> None:
    with (katalog / plik).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(wiersze[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(wiersze)


class TestEtlSprzedaz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert etl(PROBKA) == 0, "ładowanie próbki nie powiodło się"
        cls.zapisy = czytaj(PROBKA, "zapisy.csv")
        cls.zamowienia = czytaj(PROBKA, "zamowienia.csv")
        cls.zwroty = czytaj(PROBKA, "zwroty.csv")

    @classmethod
    def tearDownClass(cls):
        etl(PROBKA)  # przywrócenie stanu po testach modyfikujących dane

    def kody_w_core(self, sql_warunek: str) -> set[str]:
        return set(psql(f"SELECT kod_zapisu FROM core.fact_zapisy f WHERE {sql_warunek}").splitlines())

    def test_t1_odczyt_licznosci(self):
        for tabela, plik in [("core.fact_zapisy", "zapisy.csv"), ("core.dim_zamowienie", "zamowienia.csv"),
                             ("core.dim_edycja", "edycje.csv"), ("core.fact_szkolenia", "edycje.csv"),
                             ("core.dim_klient", "klienci.csv"), ("core.dim_uczestnik", "uczestnicy.csv"),
                             ("core.dim_kurs", "kursy.csv")]:
            with self.subTest(tabela=tabela):
                # S01-15: liczność kursów dotyczy tylko aktualnych wersji SCD2.
                warunek = " WHERE czy_aktualny" if tabela == "core.dim_kurs" else ""
                self.assertEqual(int(wartosc(f"SELECT count(*) FROM {tabela}{warunek}")), len(czytaj(PROBKA, plik)))
        # słownik rabatów + rekord techniczny BRAK
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.dim_rabat")), len(czytaj(PROBKA, "rabaty.csv")) + 1)

    def test_t2_zamowienia_b2b_b2c(self):
        typy = dict(w.split("|") for w in psql(
            "SELECT typ_zamowienia, count(*) FROM core.dim_zamowienie GROUP BY 1").splitlines())
        oczek = {t: str(sum(z["typ_zamowienia"] == t for z in self.zamowienia)) for t in ("B2B", "B2C")}
        self.assertEqual(typy, oczek)
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.fact_zapisy WHERE id_zamowienia IS NULL")), 0)
        self.assertGreater(int(wartosc("SELECT max(liczba_miejsc) FROM core.dim_zamowienie WHERE typ_zamowienia = 'B2B'")), 1)
        self.assertEqual(int(wartosc("SELECT max(liczba_miejsc) FROM core.dim_zamowienie WHERE typ_zamowienia = 'B2C'")), 1)
        # typ zamówienia zgodny z typem klienta w faktach
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.fact_zapisy f JOIN core.dim_zamowienie z USING (id_zamowienia) "
                                     "JOIN core.dim_klient k USING (id_klienta) WHERE z.typ_zamowienia <> k.typ_klienta")), 0)

    def test_t3_oplacone_i_anulowane(self):
        anul = {z["kod_zapisu"] for z in self.zapisy if z["status_zapisu"] == "anulowany"}
        opl = {z["kod_zapisu"] for z in self.zapisy if z["data_platnosci"]}
        self.assertTrue(anul and opl)
        self.assertEqual(self.kody_w_core("czy_anulowany"), anul)
        self.assertEqual(self.kody_w_core("czy_oplacony"), opl)
        self.assertEqual(self.kody_w_core("status_platnosci = 'nieoplacona'"),
                         {z["kod_zapisu"] for z in self.zapisy if z["status_platnosci"] == "nieoplacona"})

    def test_t4_sumy_kwot(self):
        for kol in ("kwota_brutto", "kwota_rabatu", "kwota_netto"):
            with self.subTest(kolumna=kol):
                self.assertEqual(Decimal(wartosc(f"SELECT sum({kol}) FROM core.fact_zapisy")),
                                 sum(Decimal(z[kol]) for z in self.zapisy))
        self.assertEqual(Decimal(wartosc("SELECT sum(kwota_zwrotu) FROM core.fact_zapisy")),
                         sum(Decimal(z["kwota_zwrotu"]) for z in self.zwroty))
        self.assertEqual(int(wartosc("SELECT sum(liczba_zwrotow) FROM core.fact_zapisy")), len(self.zwroty))

    def test_t5_ponowne_uruchomienie(self):
        przed = wartosc(STAN_CORE)
        licz_przed = wartosc("SELECT count(*) || '|' || max(id_zapisu) FROM core.fact_zapisy")
        self.assertEqual(etl(PROBKA), 0)
        self.assertEqual(wartosc(STAN_CORE), przed)
        self.assertEqual(wartosc("SELECT count(*) || '|' || max(id_zapisu) FROM core.fact_zapisy"), licz_przed)

    def test_t6_zmiana_w_zrodle(self):
        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            for p in PROBKA.glob("*.csv"):
                shutil.copy(p, kat / p.name)
            zapisy, zamow, zwroty = czytaj(kat, "zapisy.csv"), czytaj(kat, "zamowienia.csv"), czytaj(kat, "zwroty.csv")
            cel = next(z for z in zapisy if z["kod_klienta"].startswith("KL-C")
                       and z["status_zapisu"] == "potwierdzony" and z["status_platnosci"] == "oplacona")
            cel.update(status_zapisu="anulowany", status_platnosci="zwrocona", czy_ukonczono="")
            zwroty.append(dict(kod_zwrotu="ZWR-TEST1", kod_zapisu=cel["kod_zapisu"], data_zwrotu="2026-12-09",
                               kwota_zwrotu=cel["kwota_netto"], powod_zwrotu="rezygnacja uczestnika"))
            for o in zamow:
                if o["kod_zamowienia"] == cel["kod_zamowienia"]:
                    o["status_zamowienia"] = "anulowane"
            zapisz(kat, "zapisy.csv", zapisy); zapisz(kat, "zamowienia.csv", zamow); zapisz(kat, "zwroty.csv", zwroty)

            id_przed = wartosc(f"SELECT id_zapisu FROM core.fact_zapisy WHERE kod_zapisu = '{cel['kod_zapisu']}'")
            self.assertEqual(etl(kat), 0)
            wiersz = wartosc("SELECT id_zapisu || '|' || czy_anulowany || '|' || status_platnosci || '|' || kwota_zwrotu "
                             f"FROM core.fact_zapisy WHERE kod_zapisu = '{cel['kod_zapisu']}'")
            self.assertEqual(wiersz, f"{id_przed}|true|zwrocona|{cel['kwota_netto']}")
            self.assertEqual(int(wartosc("SELECT count(*) FROM core.fact_zapisy")), len(self.zapisy))

    def test_t7_bledne_dane_nie_zmieniaja_core(self):
        przed = wartosc(STAN_CORE)
        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            for p in PROBKA.glob("*.csv"):
                shutil.copy(p, kat / p.name)
            zapisy = czytaj(kat, "zapisy.csv")
            zapisy[0]["kwota_netto"] = "1.00"           # łamie W08 (netto = brutto - rabat)
            zapisy[1]["status_platnosci"] = "zaplacona"  # łamie W07 (słownik)
            zapisz(kat, "zapisy.csv", zapisy)
            self.assertEqual(etl(kat), 1)
        self.assertEqual(wartosc(STAN_CORE), przed)
        etapy = dict(w.split("|") for w in psql(
            "SELECT etap, status FROM meta.ladowanie_etap WHERE id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie)").splitlines())
        self.assertEqual(etapy.get("weryfikacja_importu"), "blad")
        self.assertEqual(etapy.get("core"), "pominiety")

    def test_t8_brak_danych_osobowych_w_core(self):
        # dim_prowadzacy celowo zawiera imię i nazwisko trenera (model S01-04, analiza per trener) – poza zakresem testu
        kolumny = psql("SELECT table_name || '.' || column_name FROM information_schema.columns "
                       "WHERE table_schema = 'core' AND table_name <> 'dim_prowadzacy' "
                       "AND column_name ~ '(imie|nazwisko|email|telefon|nip)'")
        self.assertEqual(kolumny, "")

    def test_t9_usuniecie_w_zrodle(self):
        """Zamówienie usunięte ze źródła znika z core; po przywróceniu wraca (bez ręcznego czyszczenia bazy)."""
        bez_zwrotu = {z["kod_zapisu"] for z in self.zapisy} - {z["kod_zapisu"] for z in self.zwroty}
        cel = next(o for o in self.zamowienia if o["typ_zamowienia"] == "B2C"
                   and any(z["kod_zamowienia"] == o["kod_zamowienia"] and z["kod_zapisu"] in bez_zwrotu
                           for z in self.zapisy))
        with tempfile.TemporaryDirectory() as tmp:
            kat = Path(tmp)
            for p in PROBKA.glob("*.csv"):
                shutil.copy(p, kat / p.name)
            zapisy = [z for z in self.zapisy if z["kod_zamowienia"] != cel["kod_zamowienia"]]
            zapisz(kat, "zapisy.csv", zapisy)
            zapisz(kat, "zamowienia.csv", [o for o in self.zamowienia if o["kod_zamowienia"] != cel["kod_zamowienia"]])
            self.assertEqual(etl(kat), 0)
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.fact_zapisy")), len(zapisy))
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.dim_zamowienie")), len(self.zamowienia) - 1)
        self.assertEqual(wartosc(f"SELECT count(*) FROM core.dim_zamowienie WHERE kod_zamowienia = '{cel['kod_zamowienia']}'"), "0")
        self.assertEqual(Decimal(wartosc("SELECT sum(kwota_netto) FROM core.fact_zapisy")),
                         sum(Decimal(z["kwota_netto"]) for z in zapisy))
        # powrót do pełnej próbki
        self.assertEqual(etl(PROBKA), 0)
        self.assertEqual(int(wartosc("SELECT count(*) FROM core.fact_zapisy")), len(self.zapisy))


if __name__ == "__main__":
    unittest.main(verbosity=2)
