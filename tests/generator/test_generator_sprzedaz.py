"""S01-07a (#97) | Testy generatora danych syntetycznych (S1 + S2 CRM + S4 harmonogramowanie).

Testy NIE wymagają Dockera ani bazy PostgreSQL – weryfikują wszystkie kryteria akceptacji
S01-07a oraz pełny zestaw reguł kontraktu v2 (W01–W10), chronologię i uwagi z CR w czystym Pythonie.

Uruchomienie (z katalogu głównego repozytorium):
    python -m unittest tests/generator/test_generator_sprzedaz.py -v

Scenariusze:
  G1  zgodność nazw plików i nagłówków z kontraktem v2 (src/etl/sales/kontrakt.py)
  G2  wolumeny i zakres: >= 300 edycji, >= 20 000 zapisów, >= 24 mies. historii, 3 formaty, B2B i B2C
  G3  klucze, integralność referencyjna, typy, zakres kalendarza (2023–2027) i słowniki (W03–W07)
  G4  spójność finansowa, zamówień, płatności, zwrotów, RODO i chronologii SCD2 (W08, W10)
  G5  spójność źródeł S2 (CRM B2B) i S4 (trenerzy, sale, przydziały M:N) z S1
  G6  odtwarzalność (ten sam seed -> identyczne sumy SHA-256 wszystkich 12 plików)
  G7  minimalny wariant (--edycje 300 --zapisy-min 20000) osiąga cel, a niemożliwy rzuca ValueError
  G8  daty zwrotów <= DATA_ODNIESIENIA oraz daty płatności <= min(data_rozpoczecia, DATA_ODNIESIENIA)
  G9  czy_ukonczono puste dla edycji niezakończonych (data_zakonczenia > DATA_ODNIESIENIA)
  G10 POWROT-200 tylko dla powracających B2C, brak jednoosobowych B2B, brak piku na starcie historii
  G11 3–5 ośrodków w hr_sale.csv oraz brak nazwisk członków zespołu w hr_prowadzacy.csv
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src" / "etl"))
sys.path.insert(0, str(REPO / "src"))

from sales.kontrakt import (  # noqa: E402
    FORMATY,
    PLIKI,
    STATUSY_EDYCJI,
    STATUSY_PLATNOSCI,
    STATUSY_ZAMOWIENIA,
    STATUSY_ZAPISU,
    TYPY_KLIENTA,
    TYPY_KLIENTA_RABATU,
    TYPY_RABATU,
)
from generator.generuj_sprzedaz import (  # noqa: E402
    DATA_ODNIESIENIA,
    KOLUMNY_CRM_B2B,
    KOLUMNY_HR_PROWADZACY,
    KOLUMNY_HR_PRZYDZIALY,
    KOLUMNY_HR_SALE,
    generuj_wszystko,
)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MIN_CAL = date(2023, 1, 1)
MAX_CAL = date(2027, 12, 31)
DATA_ODN_STR = DATA_ODNIESIENIA.isoformat()


def _czytaj(sciezka: Path) -> tuple[list[str], list[dict[str, str]]]:
    with sciezka.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def _sha256(sciezka: Path) -> str:
    return hashlib.sha256(sciezka.read_bytes()).hexdigest()


def _poprawny_nip(nip: str) -> bool:
    if len(nip) != 10 or not nip.isdigit():
        return False
    wagi = (6, 5, 7, 2, 3, 4, 5, 6, 7)
    return sum(int(c) * w for c, w in zip(nip[:9], wagi)) % 11 == int(nip[9])


class TestGeneratorSprzedaz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmpdir.name)
        cls.licznosci = generuj_wszystko(cls.out, seed=42, liczba_edycji=480, zapisy_min=22000)
        cls.s1 = cls.out / "system_zapisow"
        cls.s2 = cls.out / "crm"
        cls.s4 = cls.out / "harmonogramowanie"

        cls.headers: dict[str, list[str]] = {}
        cls.rows: dict[str, list[dict[str, str]]] = {}
        for plik in PLIKI:
            h, r = _czytaj(cls.s1 / plik)
            cls.headers[plik] = h
            cls.rows[plik] = r

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_g1_kontrakt_v2_naglowki(self):
        for plik, (_, kolumny, _) in PLIKI.items():
            with self.subTest(plik=plik):
                self.assertTrue((self.s1 / plik).exists())
                self.assertEqual(self.headers[plik], kolumny)

    def test_g2_wolumeny_i_zakres_historii(self):
        edycje = self.rows["edycje.csv"]
        zapisy = self.rows["zapisy.csv"]
        klienci = self.rows["klienci.csv"]

        self.assertGreaterEqual(len(edycje), 300)
        self.assertGreaterEqual(len(zapisy), 20000)

        # Wszystkie 3 formaty szkoleń i wszystkie 3 statusy edycji
        self.assertEqual({e["kod_formatu"] for e in edycje}, set(FORMATY))
        self.assertEqual({e["status_edycji"] for e in edycje}, set(STATUSY_EDYCJI))

        # Oba typy klientów B2B i B2C
        self.assertEqual({k["typ_klienta"] for k in klienci}, set(TYPY_KLIENTA))

        # Minimum 24 miesiące historii zapisów (wg logiki W09)
        daty_zap = [date.fromisoformat(z["data_zapisu"]) for z in zapisy]
        d_min, d_max = min(daty_zap), max(daty_zap)
        miesiace = (d_max.year - d_min.year) * 12 + (d_max.month - d_min.month) + 1
        self.assertGreaterEqual(miesiace, 24)

    def test_g3_klucze_fk_typy_i_slowniki(self):
        # W03 / W04 – unikalność i niepustość kluczy
        for plik, (_, _, klucz) in PLIKI.items():
            wartosci = [w[klucz] for w in self.rows[plik]]
            self.assertTrue(all(v.strip() for v in wartosci), f"pusty klucz w {plik}")
            self.assertEqual(len(wartosci), len(set(wartosci)), f"duplikat klucza w {plik}")

        kursy_id = {r["kod_kursu"] for r in self.rows["kursy.csv"]}
        edycje_id = {r["kod_edycji"] for r in self.rows["edycje.csv"]}
        klienci_id = {r["kod_klienta"] for r in self.rows["klienci.csv"]}
        ucz_id = {r["id_uczestnika_zrodlo"] for r in self.rows["uczestnicy.csv"]}
        rabaty_id = {r["kod_rabatu"] for r in self.rows["rabaty.csv"]}
        zam_id = {r["kod_zamowienia"] for r in self.rows["zamowienia.csv"]}
        zap_id = {r["kod_zapisu"] for r in self.rows["zapisy.csv"]}

        # W05 – integralność powiązań
        for e in self.rows["edycje.csv"]:
            self.assertIn(e["kod_kursu"], kursy_id)
            self.assertIn(e["kod_formatu"], FORMATY)
            self.assertIn(e["status_edycji"], STATUSY_EDYCJI)
            if e["kod_formatu"] in ("ONLINE", "ELEARN"):
                self.assertEqual(e["kod_lokalizacji"], "ONLINE")
            else:
                self.assertNotEqual(e["kod_lokalizacji"], "ONLINE")
                self.assertTrue(e["miasto"])
            d1 = date.fromisoformat(e["data_rozpoczecia"])
            d2 = date.fromisoformat(e["data_zakonczenia"])
            self.assertTrue(MIN_CAL <= d1 <= d2 <= MAX_CAL)
            self.assertGreater(int(e["limit_miejsc"]), 0)
            self.assertGreaterEqual(Decimal(e["cena"]), 0)

        for u in self.rows["uczestnicy.csv"]:
            self.assertIn(u["kod_klienta"], klienci_id)
            self.assertTrue(u["email"].endswith("@example.com"))

        for o in self.rows["zamowienia.csv"]:
            self.assertIn(o["kod_klienta"], klienci_id)
            self.assertIn(o["typ_zamowienia"], TYPY_KLIENTA)
            self.assertIn(o["status_zamowienia"], STATUSY_ZAMOWIENIA)
            self.assertGreater(int(o["liczba_miejsc"]), 0)

        for r in self.rows["rabaty.csv"]:
            self.assertIn(r["typ_rabatu"], TYPY_RABATU)
            self.assertIn(r["typ_klienta"], TYPY_KLIENTA_RABATU)
            self.assertGreaterEqual(Decimal(r["wartosc_rabatu"]), 0)

        for z in self.rows["zapisy.csv"]:
            self.assertIn(z["kod_zamowienia"], zam_id)
            self.assertIn(z["kod_edycji"], edycje_id)
            self.assertIn(z["id_uczestnika_zrodlo"], ucz_id)
            self.assertIn(z["kod_klienta"], klienci_id)
            if z["kod_rabatu"]:
                self.assertIn(z["kod_rabatu"], rabaty_id)
            self.assertIn(z["status_zapisu"], STATUSY_ZAPISU)
            self.assertIn(z["status_platnosci"], STATUSY_PLATNOSCI)
            for dk in ("data_zapisu", "data_platnosci"):
                if z[dk]:
                    self.assertRegex(z[dk], DATE_RE)
                    d_val = date.fromisoformat(z[dk])
                    self.assertTrue(MIN_CAL <= d_val <= MAX_CAL)

        for w in self.rows["zwroty.csv"]:
            self.assertIn(w["kod_zapisu"], zap_id)
            self.assertRegex(w["data_zwrotu"], DATE_RE)
            d_val = date.fromisoformat(w["data_zwrotu"])
            self.assertTrue(MIN_CAL <= d_val <= MAX_CAL)
            self.assertGreater(Decimal(w["kwota_zwrotu"]), 0)

    def test_g4_spojnosc_finansowa_w10_i_scd2(self):
        kursy = {r["kod_kursu"]: r for r in self.rows["kursy.csv"]}
        edycje = {r["kod_edycji"]: r for r in self.rows["edycje.csv"]}
        klienci = {r["kod_klienta"]: r for r in self.rows["klienci.csv"]}
        rabaty = {r["kod_rabatu"]: r for r in self.rows["rabaty.csv"]}
        zamowienia = {r["kod_zamowienia"]: r for r in self.rows["zamowienia.csv"]}
        zapisy = self.rows["zapisy.csv"]
        zwroty = self.rows["zwroty.csv"]

        # Poprawność NIP dla wszystkich B2B i brak NIP/nazwy firmy dla B2C (RODO)
        for k in klienci.values():
            if k["typ_klienta"] == "B2B":
                self.assertTrue(_poprawny_nip(k["nip"]), f"niepoprawny NIP: {k['nip']}")
                self.assertTrue(k["nazwa_firmy"])
                self.assertTrue(k["id_klienta_b2b"])
            else:
                self.assertEqual(k["nazwa_firmy"], "")
                self.assertEqual(k["nip"], "")
                self.assertEqual(k["id_klienta_b2b"], "")

        zwroty_sum: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        zwroty_cnt: Counter[str] = Counter()
        for w in zwroty:
            zwroty_sum[w["kod_zapisu"]] += Decimal(w["kwota_zwrotu"])
            zwroty_cnt[w["kod_zapisu"]] += 1

        # Istnieją także zapisy z wielokrotnym (częściowym) zwrotem
        self.assertTrue(any(cnt > 1 for cnt in zwroty_cnt.values()))

        zapisy_w_zam: dict[str, list[dict[str, str]]] = defaultdict(list)
        pary_ed_ucz: set[tuple[str, str]] = set()

        for z in zapisy:
            kod_zap = z["kod_zapisu"]
            zam = zamowienia[z["kod_zamowienia"]]
            kl = klienci[z["kod_klienta"]]
            ed = edycje[z["kod_edycji"]]
            kr = kursy[ed["kod_kursu"]]
            zapisy_w_zam[z["kod_zamowienia"]].append(z)

            # Brak duplikatów tego samego uczestnika na tej samej edycji
            para = (z["kod_edycji"], z["id_uczestnika_zrodlo"])
            self.assertNotIn(para, pary_ed_ucz)
            pary_ed_ucz.add(para)

            # W08-netto i W08-zwrot
            brutto = Decimal(z["kwota_brutto"])
            rabat = Decimal(z["kwota_rabatu"])
            netto = Decimal(z["kwota_netto"])
            self.assertGreaterEqual(brutto, 0)
            self.assertGreaterEqual(rabat, 0)
            self.assertGreaterEqual(netto, 0)
            self.assertEqual(netto, brutto - rabat)
            self.assertLessEqual(zwroty_sum[kod_zap], netto)

            # W10-klient-zamow i W10-typ-zamow
            self.assertEqual(z["kod_klienta"], zam["kod_klienta"])
            self.assertEqual(zam["typ_zamowienia"], kl["typ_klienta"])

            # W10-zwrot-status
            self.assertEqual(z["status_platnosci"] == "zwrocona", zwroty_cnt[kod_zap] > 0)

            # W10-anul-platnosc
            self.assertFalse(z["status_zapisu"] == "anulowany" and z["status_platnosci"] == "oplacona")

            # W10-platnosc-data
            self.assertEqual(z["status_platnosci"] == "nieoplacona", z["data_platnosci"] == "")

            # W10-rabat-klient
            if z["kod_rabatu"]:
                r_info = rabaty[z["kod_rabatu"]]
                self.assertIn(r_info["typ_klienta"], ("wszyscy", kl["typ_klienta"]))

            # Chronologia pod SCD2: kurs i klient istnieją przed datą zapisu; data_zapisu <= data_rozpoczecia
            self.assertLessEqual(kr["data_modyfikacji"], z["data_zapisu"])
            self.assertLessEqual(kl["data_rejestracji"], z["data_zapisu"])
            self.assertLessEqual(z["data_zapisu"], ed["data_rozpoczecia"])

        # W10-liczba-miejsc i W10-status-zamow
        statusy_zam_obecne: set[str] = set()
        for kod_zam, zam in zamowienia.items():
            zp = zapisy_w_zam[kod_zam]
            self.assertEqual(int(zam["liczba_miejsc"]), len(zp))
            if zam["typ_zamowienia"] == "B2C":
                self.assertEqual(len(zp), 1)
            wsz_anul = all(x["status_zapisu"] == "anulowany" for x in zp)
            jakis_anul = any(x["status_zapisu"] == "anulowany" for x in zp)
            jakis_nieopl = any(x["status_platnosci"] == "nieoplacona" for x in zp)
            oczek = (
                "anulowane" if wsz_anul
                else ("czesciowo_anulowane" if jakis_anul else ("nieoplacone" if jakis_nieopl else "oplacone"))
            )
            self.assertEqual(zam["status_zamowienia"], oczek)
            statusy_zam_obecne.add(zam["status_zamowienia"])
        self.assertEqual(statusy_zam_obecne, set(STATUSY_ZAMOWIENIA))

    def test_g5_zrodla_s2_crm_i_s4_harmonogramowanie(self):
        h_crm, crm = _czytaj(self.s2 / "crm_klienci_b2b.csv")
        h_trn, trn = _czytaj(self.s4 / "hr_prowadzacy.csv")
        h_sal, sal = _czytaj(self.s4 / "hr_sale.csv")
        h_prz, prz = _czytaj(self.s4 / "hr_przydzialy.csv")

        self.assertEqual(h_crm, KOLUMNY_CRM_B2B)
        self.assertEqual(h_trn, KOLUMNY_HR_PROWADZACY)
        self.assertEqual(h_sal, KOLUMNY_HR_SALE)
        self.assertEqual(h_prz, KOLUMNY_HR_PRZYDZIALY)

        # S2: 1:1 z klientami B2B z S1
        b2b_s1 = {k["id_klienta_b2b"]: k for k in self.rows["klienci.csv"] if k["typ_klienta"] == "B2B"}
        self.assertEqual({c["id_klienta_b2b"] for c in crm}, set(b2b_s1))
        for c in crm:
            k = b2b_s1[c["id_klienta_b2b"]]
            self.assertEqual(c["kod_klienta"], k["kod_klienta"])
            self.assertEqual(c["nip"], k["nip"])
            self.assertEqual(c["nazwa_firmy"], k["nazwa_firmy"])

        # S4 sale: każda sala fizyczna z edycji istnieje w hr_sale z tym samym miastem
        sale_map = {s["kod_lokalizacji"]: s["miasto"] for s in sal}
        for e in self.rows["edycje.csv"]:
            if e["kod_formatu"] == "STACJ":
                self.assertIn(e["kod_lokalizacji"], sale_map)
                self.assertEqual(e["miasto"], sale_map[e["kod_lokalizacji"]])

        # S4 przydziały: klucz złożony (kod_edycji, kod_prowadzacego) unikalny, relacja M:N obecna
        edycje_id = {e["kod_edycji"] for e in self.rows["edycje.csv"]}
        trn_id = {t["kod_prowadzacego"] for t in trn}
        pary = set()
        na_edycje: Counter[str] = Counter()
        for p in prz:
            self.assertIn(p["kod_edycji"], edycje_id)
            self.assertIn(p["kod_prowadzacego"], trn_id)
            self.assertIn(p["rola_prowadzacego"], ("Główny trener", "Współprowadzący"))
            self.assertGreater(int(p["liczba_godzin"]), 0)
            para = (p["kod_edycji"], p["kod_prowadzacego"])
            self.assertNotIn(para, pary)
            pary.add(para)
            na_edycje[p["kod_edycji"]] += 1

        self.assertEqual(set(na_edycje), edycje_id)
        self.assertTrue(any(cnt > 1 for cnt in na_edycje.values()), "brak edycji wielotrenerskich (M:N)")

    def test_g6_odtwarzalnosc_sha256(self):
        with tempfile.TemporaryDirectory() as tmp2:
            out2 = Path(tmp2)
            generuj_wszystko(out2, seed=42, liczba_edycji=480, zapisy_min=22000)
            for rel in self.licznosci:
                with self.subTest(plik=rel):
                    self.assertEqual(_sha256(self.out / rel), _sha256(out2 / rel))

    def test_g7_wariant_minimalny_i_blad_pojemnosci(self):
        with tempfile.TemporaryDirectory() as tmp_min:
            licznosci = generuj_wszystko(Path(tmp_min), seed=42, liczba_edycji=300, zapisy_min=20000)
            self.assertEqual(licznosci["system_zapisow/edycje.csv"], 300)
            self.assertGreaterEqual(licznosci["system_zapisow/zapisy.csv"], 20000)

        with tempfile.TemporaryDirectory() as tmp_imp:
            with self.assertRaises(ValueError):
                generuj_wszystko(Path(tmp_imp), seed=42, liczba_edycji=300, zapisy_min=200000)

    def test_g8_daty_zwrotow_i_platnosci(self):
        edycje = {e["kod_edycji"]: e for e in self.rows["edycje.csv"]}
        zapisy = {z["kod_zapisu"]: z for z in self.rows["zapisy.csv"]}

        for z in zapisy.values():
            self.assertLessEqual(z["data_zapisu"], DATA_ODN_STR)
            if z["data_platnosci"]:
                d_start = edycje[z["kod_edycji"]]["data_rozpoczecia"]
                self.assertGreaterEqual(z["data_platnosci"], z["data_zapisu"])
                self.assertLessEqual(z["data_platnosci"], min(d_start, DATA_ODN_STR))

        for w in self.rows["zwroty.csv"]:
            z = zapisy[w["kod_zapisu"]]
            self.assertLessEqual(w["data_zwrotu"], DATA_ODN_STR)
            self.assertGreaterEqual(w["data_zwrotu"], z["data_platnosci"])

    def test_g9_czy_ukonczono_tylko_po_zakonczeniu_edycji(self):
        edycje = {e["kod_edycji"]: e for e in self.rows["edycje.csv"]}
        ma_trwajace = False
        for z in self.rows["zapisy.csv"]:
            ed = edycje[z["kod_edycji"]]
            if ed["status_edycji"] == "zrealizowana" and ed["data_zakonczenia"] > DATA_ODN_STR:
                ma_trwajace = True
                self.assertEqual(z["czy_ukonczono"], "")
            elif ed["status_edycji"] in ("planowana", "odwolana") or z["status_zapisu"] == "anulowany":
                self.assertEqual(z["czy_ukonczono"], "")
            else:
                self.assertIn(z["czy_ukonczono"], ("true", "false"))
        self.assertTrue(ma_trwajace, "oczekiwano również trwających edycji na dzień odniesienia")

    def test_g10_powrot200_grupy_b2b_i_brak_piku_startowego(self):
        # POWROT-200 wyłącznie dla uczestników B2C z wcześniejszym zapisem
        min_data_ucz: dict[str, str] = {}
        for z in self.rows["zapisy.csv"]:
            u, d = z["id_uczestnika_zrodlo"], z["data_zapisu"]
            if u not in min_data_ucz or d < min_data_ucz[u]:
                min_data_ucz[u] = d

        powroty = [z for z in self.rows["zapisy.csv"] if z["kod_rabatu"] == "POWROT-200"]
        self.assertGreater(len(powroty), 0)
        for z in powroty:
            self.assertGreater(z["data_zapisu"], min_data_ucz[z["id_uczestnika_zrodlo"]])

        # Brak jednoosobowych zamówień B2B
        for o in self.rows["zamowienia.csv"]:
            if o["typ_zamowienia"] == "B2B":
                self.assertGreaterEqual(int(o["liczba_miejsc"]), 2)

        # Brak sztucznego piku na jednym dniu (np. kumulacja 2024-01-02)
        dzienne = Counter(z["data_zapisu"] for z in self.rows["zapisy.csv"])
        self.assertLess(max(dzienne.values()), 150)

    def test_g11_osrodki_i_fikcyjni_trenerzy(self):
        _, sal = _czytaj(self.s4 / "hr_sale.csv")
        _, trn = _czytaj(self.s4 / "hr_prowadzacy.csv")

        miasta = {s["miasto"] for s in sal}
        self.assertTrue(3 <= len(miasta) <= 5, f"oczekiwano 3–5 ośrodków, jest {len(miasta)}: {miasta}")

        nazwiska_zespolu = {"szymański", "patsora", "pocentek", "zbylut", "rojewski"}
        for t in trn:
            nazw = t["nazwisko"].lower()
            for zabronione in nazwiska_zespolu:
                self.assertNotIn(zabronione, nazw)


if __name__ == "__main__":
    unittest.main(verbosity=2)