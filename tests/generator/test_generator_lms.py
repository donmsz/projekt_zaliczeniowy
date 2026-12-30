"""Kontrola S01-07b na pełnych danych, bez nadpisywania plików użytkownika."""
import json
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from src.generator.generuj_sprzedaz import DATA_ODNIESIENIA, generuj_wszystko
from src.generator.generuj_lms import generuj, wczytaj


class TestLMS(unittest.TestCase):
    def test_pelny_plik(self):
        with TemporaryDirectory() as katalog:
            root = Path(katalog)
            generuj_wszystko(root)
            plik, liczby = generuj(root)
            folder = root / "system_zapisow"
            osoby = {u["id_uczestnika_zrodlo"] for u in wczytaj(folder, "uczestnicy")}
            edycje = {e["kod_edycji"]: e for e in wczytaj(folder, "edycje")}
            zapisy = {z["kod_zapisu"]: z for z in wczytaj(folder, "zapisy")}
            zakonczone = set()
            widziane = set()
            poprzedni = {}
            n = sum(liczby.values())
            self.assertGreaterEqual(n, 500_000)
            self.assertEqual(set(liczby), {"logowanie", "czas_nauki", "postep_modulu",
                                           "wynik_quizu", "ukonczenie"})
            # Jeden obiekt w wierszu, bez wczytywania całej tablicy do pamięci.
            with plik.open(encoding="utf-8") as f:
                self.assertEqual(next(f).strip(), "[")
                for i in range(1, n + 1):
                    linia = next(f).strip()
                    self.assertEqual(linia.endswith(","), i < n)
                    r = json.loads(linia.removesuffix(","))
                    self.assertEqual(r["id_zdarzenia"], i)
                    k = r["kod_zapisu"]
                    z = zapisy[k]
                    e = edycje[z["kod_edycji"]]
                    self.assertEqual(r["kod_edycji"], z["kod_edycji"])
                    self.assertEqual(r["id_uczestnika_zrodlo"], z["id_uczestnika_zrodlo"])
                    self.assertIn(r["id_uczestnika_zrodlo"], osoby)
                    self.assertIn(e["kod_formatu"], ("ONLINE", "ELEARN"))
                    self.assertEqual(z["status_zapisu"], "potwierdzony")
                    t = datetime.fromisoformat(r["czas_utc"])
                    dzien = t.date().isoformat()
                    self.assertLessEqual(max(e["data_rozpoczecia"], z["data_zapisu"]), dzien)
                    self.assertLessEqual(dzien, min(e["data_zakonczenia"], DATA_ODNIESIENIA.isoformat()))
                    if k in poprzedni:
                        self.assertGreater(t, poprzedni[k])
                    poprzedni[k] = t
                    widziane.add(k)
                    self.assertNotIn(k, zakonczone)
                    if r["typ"] == "ukonczenie":
                        zakonczone.add(k)
                self.assertEqual(f.read().strip(), "]")
            self.assertEqual(zakonczone, {k for k in widziane if zapisy[k]["czy_ukonczono"] == "true"})


if __name__ == "__main__":
    unittest.main()
