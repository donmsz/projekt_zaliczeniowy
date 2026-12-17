"""S01-07c (#99) | Testy generatora danych finansowych (S6) i ankiet ewaluacyjnych (S5).

Testy NIE wymagają Dockera ani bazy PostgreSQL. Scenariusze F1–F6 działają na próbce S1
z repozytorium (`data/sample/system_zapisow/`) w katalogu tymczasowym, a F7 weryfikuje
integrację z pełnym generatorem `generuj_sprzedaz.py` (plan vs wykonanie i marża wg formatu).

Uruchomienie (z katalogu głównego repozytorium):
    python -m unittest tests/generator/test_generator_finanse_ankiety.py -v

Scenariusze:
  F1  zgodność nazw plików i nagłówków S5/S6 ze specyfikacją Data Lineage
  F2  koszty bezpośrednie: 1 wiersz na każdą edycję, poprawna suma składowych i spójność ze statusem
  F3  koszty marketingu: pokrycie okresów i kategorii, kwoty > 0, daty <= DATA_ODNIESIENIA
  F4  plan sprzedaży: wyłącznie miesiące z aktywnymi edycjami kursu, relacja plan/wykonanie w 85–115%
  F5  ankiety ewaluacyjne: wyłącznie zakończone zrealizowane edycje i potwierdzeni uczestnicy, skale 1–5 i NPS 0–10
  F6  odtwarzalność (ten sam seed -> identyczne sumy SHA-256) oraz obsługa braku plików S1
  F7  pełny zbiór z `generuj_sprzedaz.py`: roczny plan vs wykonanie w 85–115% oraz wiarygodna marża wg formatu
"""
from __future__ import annotations

import csv
import hashlib
import shutil
import statistics
import sys
import tempfile
import unittest
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from generator.generuj_finanse_ankiety import (  # noqa: E402
    DATA_ODNIESIENIA,
    KANALY_MARKETINGOWE,
    KOLUMNY_ANK_ODPOWIEDZI,
    KOLUMNY_FIN_KOSZTY_EDYCJI,
    KOLUMNY_FIN_KOSZTY_MARKETINGU,
    KOLUMNY_FIN_PLAN_SPRZEDAZY,
    generuj_finanse_i_ankiety,
)

DATA_ODN_STR = DATA_ODNIESIENIA.isoformat()
MIN_CAL = date(2023, 1, 1)
MAX_CAL = date(2027, 12, 31)


def _czytaj(sciezka: Path) -> tuple[list[str], list[dict[str, str]]]:
    with sciezka.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def _sha256(sciezka: Path) -> str:
    return hashlib.sha256(sciezka.read_bytes()).hexdigest()


def _przygotuj_wejscie_z_probki(katalog: Path) -> None:
    """Kopiuje próbkę S1 z repozytorium i tworzy pasujące miniaturowe pliki S4."""
    zrodlo_s1 = REPO / "data" / "sample" / "system_zapisow"
    cel_s1 = katalog / "system_zapisow"
    shutil.copytree(zrodlo_s1, cel_s1)

    _, edycje = _czytaj(cel_s1 / "edycje.csv")
    cel_s4 = katalog / "harmonogramowanie"
    cel_s4.mkdir(parents=True, exist_ok=True)

    with (cel_s4 / "hr_prowadzacy.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["kod_prowadzacego", "imie", "nazwisko", "specjalizacja", "typ_umowy", "stawka_godz", "miasto", "data_zatrudnienia", "czy_aktywny"])
        w.writerow(["TRN-001", "Marek", "Kowalski", "Analiza danych", "B2B", "260.00", "Warszawa", "2021-03-01", "true"])
        w.writerow(["TRN-002", "Anna", "Nowakowska", "Business Intelligence", "B2B", "280.00", "Kraków", "2022-01-15", "true"])

    with (cel_s4 / "hr_sale.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["kod_lokalizacji", "nazwa_sali", "miasto", "kraj", "adres", "pojemnosc", "koszt_dnia"])
        for kod, miasto in (("WAW-01", "Warszawa"), ("KRK-01", "Kraków"), ("WRO-01", "Wrocław"), ("GDA-01", "Gdańsk")):
            w.writerow([kod, f"Sala {miasto}", miasto, "Polska", f"ul. Przykładowa 1, {miasto}", "18", "1200.00"])

    with (cel_s4 / "hr_przydzialy.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["kod_edycji", "kod_prowadzacego", "rola_prowadzacego", "liczba_godzin"])
        for i, ed in enumerate(edycje):
            trn = "TRN-001" if i % 2 == 0 else "TRN-002"
            w.writerow([ed["kod_edycji"], trn, "Główny trener", "16"])


class TestGeneratorFinanseAnkiety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmpdir.name)
        _przygotuj_wejscie_z_probki(cls.root)
        cls.licznosci = generuj_finanse_i_ankiety(cls.root, cls.root, seed=42)

        _, cls.kursy = _czytaj(cls.root / "system_zapisow" / "kursy.csv")
        _, cls.edycje = _czytaj(cls.root / "system_zapisow" / "edycje.csv")
        _, cls.zapisy = _czytaj(cls.root / "system_zapisow" / "zapisy.csv")
        _, cls.zwroty = _czytaj(cls.root / "system_zapisow" / "zwroty.csv")
        _, cls.przydzialy = _czytaj(cls.root / "harmonogramowanie" / "hr_przydzialy.csv")

        cls.h_kosz, cls.kosz = _czytaj(cls.root / "finanse" / "fin_koszty_edycji.csv")
        cls.h_mkt, cls.mkt = _czytaj(cls.root / "finanse" / "fin_koszty_marketingu.csv")
        cls.h_pln, cls.pln = _czytaj(cls.root / "finanse" / "fin_plan_sprzedazy.csv")
        cls.h_ank, cls.ank = _czytaj(cls.root / "ankiety" / "ank_odpowiedzi.csv")

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_f1_naglowki_i_istnienie_plikow(self):
        self.assertEqual(self.h_kosz, KOLUMNY_FIN_KOSZTY_EDYCJI)
        self.assertEqual(self.h_mkt, KOLUMNY_FIN_KOSZTY_MARKETINGU)
        self.assertEqual(self.h_pln, KOLUMNY_FIN_PLAN_SPRZEDAZY)
        self.assertEqual(self.h_ank, KOLUMNY_ANK_ODPOWIEDZI)

    def test_f2_koszty_edycji_kompletnosc_i_sumy(self):
        edycje_by_kod = {e["kod_edycji"]: e for e in self.edycje}
        self.assertEqual(len(self.kosz), len(self.edycje))
        self.assertEqual({k["kod_edycji"] for k in self.kosz}, set(edycje_by_kod))

        kody = [k["kod_kosztu_edycji"] for k in self.kosz]
        self.assertEqual(len(kody), len(set(kody)))

        for w in self.kosz:
            ed = edycje_by_kod[w["kod_edycji"]]
            self.assertEqual(w["kod_kursu"], ed["kod_kursu"])
            self.assertEqual(w["kod_formatu"], ed["kod_formatu"])
            self.assertEqual(w["status_edycji"], ed["status_edycji"])

            k_tr = Decimal(w["koszt_trenerow"])
            k_sa = Decimal(w["koszt_sali_platformy"])
            k_ma = Decimal(w["koszt_materialow"])
            k_ca = Decimal(w["koszt_cateringu"])
            k_sum = Decimal(w["koszt_calkowity"])

            self.assertGreaterEqual(k_tr, 0)
            self.assertGreaterEqual(k_sa, 0)
            self.assertGreaterEqual(k_ma, 0)
            self.assertGreaterEqual(k_ca, 0)
            self.assertEqual(k_sum, k_tr + k_sa + k_ma + k_ca)

            # Catering wyłącznie dla szkoleń stacjonarnych nieodwołanych
            if w["kod_formatu"] != "STACJ" or w["status_edycji"] == "odwolana":
                self.assertEqual(k_ca, Decimal("0.00"))

            d_ks = date.fromisoformat(w["data_ksiegowania"])
            self.assertTrue(MIN_CAL <= d_ks <= MAX_CAL)
            if w["status_edycji"] != "planowana":
                self.assertLessEqual(d_ks, DATA_ODNIESIENIA)

    def test_f3_koszty_marketingu(self):
        kategorie = {k["kategoria"] for k in self.kursy}
        kanaly = {k[0] for k in KANALY_MARKETINGOWE}
        okresy_zap = {z["data_zapisu"][:7] for z in self.zapisy}

        self.assertEqual(len(self.mkt), len(okresy_zap) * len(kategorie) * len(kanaly))
        self.assertEqual({m["rok_miesiac"] for m in self.mkt}, okresy_zap)
        self.assertEqual({m["kategoria"] for m in self.mkt}, kategorie)
        self.assertEqual({m["kanal_marketingowy"] for m in self.mkt}, kanaly)

        kody = [m["kod_kampanii"] for m in self.mkt]
        self.assertEqual(len(kody), len(set(kody)))

        for m in self.mkt:
            self.assertGreater(Decimal(m["koszt_kampanii"]), 0)
            self.assertGreater(int(m["liczba_klikniec"]), 0)
            self.assertGreater(int(m["liczba_leadow"]), 0)
            self.assertLessEqual(int(m["liczba_leadow"]), int(m["liczba_klikniec"]))
            self.assertLessEqual(m["data_ksiegowania"], DATA_ODN_STR)

    def test_f4_plan_sprzedazy(self):
        edycje_by_kod = {e["kod_edycji"]: e for e in self.edycje}
        zwr_map: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for w in self.zwroty:
            zwr_map[w["kod_zapisu"]] += Decimal(w["kwota_zwrotu"])

        aktywne_pary: set[tuple[str, str]] = set()
        suma_wykonania = Decimal("0.00")
        for z in self.zapisy:
            if z["status_zapisu"] == "anulowany":
                continue
            ed = edycje_by_kod[z["kod_edycji"]]
            aktywne_pary.add((ed["data_rozpoczecia"][:7], ed["kod_kursu"]))
            kw = (
                Decimal(z["kwota_netto"]) - zwr_map[z["kod_zapisu"]]
                if z["data_platnosci"]
                else Decimal(z["kwota_netto"])
            )
            suma_wykonania += kw

        pary_planu = {(p["rok_miesiac"], p["kod_kursu"]) for p in self.pln}
        self.assertEqual(len(pary_planu), len(self.pln))
        self.assertEqual(pary_planu, aktywne_pary)

        suma_planu = Decimal("0.00")
        for p in self.pln:
            self.assertGreater(int(p["plan_zapisow"]), 0)
            kw_p = Decimal(p["plan_przychodu_netto"])
            self.assertGreater(kw_p, 0)
            suma_planu += kw_p

        relacja = suma_planu / suma_wykonania
        self.assertTrue(Decimal("0.85") <= relacja <= Decimal("1.15"), f"plan/wykonanie={relacja:.3f}")

    def test_f5_ankiety_ewaluacyjne(self):
        self.assertGreater(len(self.ank), 0)
        edycje_by_kod = {e["kod_edycji"]: e for e in self.edycje}
        potw_pary = {
            (z["kod_edycji"], z["id_uczestnika_zrodlo"])
            for z in self.zapisy
            if z["status_zapisu"] == "potwierdzony"
        }
        trenerzy_id = {p["kod_prowadzacego"] for p in self.przydzialy}

        kody = set()
        pary_ed_ucz = set()
        for a in self.ank:
            self.assertNotIn(a["kod_ankiety"], kody)
            kody.add(a["kod_ankiety"])

            para = (a["kod_edycji"], a["id_uczestnika_zrodlo"])
            self.assertIn(para, potw_pary)
            self.assertNotIn(para, pary_ed_ucz)
            pary_ed_ucz.add(para)

            ed = edycje_by_kod[a["kod_edycji"]]
            self.assertEqual(ed["status_edycji"], "zrealizowana")
            self.assertLessEqual(ed["data_zakonczenia"], DATA_ODN_STR)
            self.assertEqual(a["kod_kursu"], ed["kod_kursu"])
            self.assertIn(a["kod_prowadzacego"], trenerzy_id)

            # Data ankiety po zakończeniu edycji i nie w przyszłości
            self.assertGreaterEqual(a["data_ankiety"], ed["data_zakonczenia"])
            self.assertLessEqual(a["data_ankiety"], DATA_ODN_STR)

            for kol in ("ocena_ogolna", "ocena_trenera", "ocena_materialow", "ocena_organizacji"):
                self.assertTrue(1 <= int(a[kol]) <= 5)

            nps = int(a["nps"])
            self.assertTrue(0 <= nps <= 10)
            oczek_kat = "Promotor" if nps >= 9 else ("Pasywny" if nps >= 7 else "Krytyk")
            self.assertEqual(a["kategoria_nps"], oczek_kat)

    def test_f6_odtwarzalnosc_i_blad_braku_s1(self):
        with tempfile.TemporaryDirectory() as tmp2:
            out2 = Path(tmp2)
            generuj_finanse_i_ankiety(self.root, out2, seed=42)
            for rel in self.licznosci:
                with self.subTest(plik=rel):
                    self.assertEqual(_sha256(self.root / rel), _sha256(out2 / rel))

        with tempfile.TemporaryDirectory() as pusty:
            with self.assertRaises(FileNotFoundError):
                generuj_finanse_i_ankiety(Path(pusty))

    def test_f7_pelny_zbior_plan_i_marza(self):
        from generator.generuj_sprzedaz import generuj_wszystko

        with tempfile.TemporaryDirectory() as tmp_full:
            kat = Path(tmp_full)
            generuj_wszystko(kat, seed=42, liczba_edycji=480, zapisy_min=22000)
            generuj_finanse_i_ankiety(kat, kat, seed=42)

            _, edycje = _czytaj(kat / "system_zapisow" / "edycje.csv")
            _, zapisy = _czytaj(kat / "system_zapisow" / "zapisy.csv")
            _, zwroty = _czytaj(kat / "system_zapisow" / "zwroty.csv")
            _, koszty = _czytaj(kat / "finanse" / "fin_koszty_edycji.csv")
            _, plan = _czytaj(kat / "finanse" / "fin_plan_sprzedazy.csv")

            ed_map = {e["kod_edycji"]: e for e in edycje}
            zwr_map: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
            for w in zwroty:
                zwr_map[w["kod_zapisu"]] += Decimal(w["kwota_zwrotu"])

            wyk_rok: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
            ed_rev: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
            for z in zapisy:
                ed = ed_map[z["kod_edycji"]]
                if z["status_zapisu"] != "anulowany":
                    kw = (
                        Decimal(z["kwota_netto"]) - zwr_map[z["kod_zapisu"]]
                        if z["data_platnosci"]
                        else Decimal(z["kwota_netto"])
                    )
                    wyk_rok[int(ed["data_rozpoczecia"][:4])] += kw
                if z["data_platnosci"]:
                    ed_rev[z["kod_edycji"]] += Decimal(z["kwota_netto"]) - zwr_map[z["kod_zapisu"]]

            pln_rok: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
            for p in plan:
                pln_rok[int(p["rok"])] += Decimal(p["plan_przychodu_netto"])

            # W każdym roku plan mieści się w przedziale 85–115% wykonania
            for rok in (2024, 2025, 2026):
                rel = pln_rok[rok] / wyk_rok[rok]
                self.assertTrue(
                    Decimal("0.85") <= rel <= Decimal("1.15"),
                    f"Rok {rok}: plan/wykonanie={rel:.3f}",
                )

            # Wiarygodna mediana marży na zrealizowanych edycjach (w tym ELEARN < 88%)
            koszt_map = {k["kod_edycji"]: Decimal(k["koszt_calkowity"]) for k in koszty}
            marze_fmt: dict[str, list[float]] = defaultdict(list)
            for kod, ed in ed_map.items():
                if ed["status_edycji"] == "zrealizowana" and ed_rev[kod] > 0:
                    m = float((ed_rev[kod] - koszt_map[kod]) / ed_rev[kod])
                    marze_fmt[ed["kod_formatu"]].append(m)

            self.assertTrue(0.30 <= statistics.median(marze_fmt["STACJ"]) <= 0.75)
            self.assertTrue(0.65 <= statistics.median(marze_fmt["ONLINE"]) <= 0.92)
            self.assertTrue(0.55 <= statistics.median(marze_fmt["ELEARN"]) <= 0.88)


if __name__ == "__main__":
    unittest.main(verbosity=2)