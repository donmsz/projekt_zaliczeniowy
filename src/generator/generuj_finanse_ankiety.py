"""S01-07c (#99) | Generator danych syntetycznych: finanse (S6) i ankiety ewaluacyjne (S5).

Rozszerza generator EduPro Analytics o pliki źródeł S5 i S6 z diagramu Data Lineage:
  * S6 – data/generated/finanse/:
         - fin_koszty_edycji.csv     (koszty bezpośrednie wszystkich edycji -> core.fact_szkolenia.koszt_szkolenia),
         - fin_koszty_marketingu.csv (miesięczne koszty kampanii wg kanału i kategorii kursu),
         - fin_plan_sprzedazy.csv    (miesięczny plan przychodu netto i liczby zapisów wg kursu -> Fact_Plan_Sprzedazy),
  * S5 – data/generated/ankiety/:
         - ank_odpowiedzi.csv        (ankiety ewaluacyjne po zakończonych edycjach: oceny 1–5, NPS 0–10, komentarz).

Skrypt odczytuje wygenerowane wcześniej dane z S1 (system_zapisow/) oraz opcjonalnie S4 (harmonogramowanie/),
dzięki czemu wszystkie identyfikatory edycji, kursów, uczestników, prowadzących oraz okresy są spójne 1:1.

Wymagania: wyłącznie Python 3.10+ (biblioteka standardowa, bez zewnętrznych zależności).

Użycie (z katalogu głównego repozytorium):
    python src/generator/generuj_finanse_ankiety.py
    python src/generator/generuj_finanse_ankiety.py --seed 42 --wejscie data/generated --wyjscie data/generated
"""
from __future__ import annotations

import argparse
import calendar
import csv
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DOMYSLNY_KATALOG = REPO_ROOT / "data" / "generated"
DATA_ODNIESIENIA = date(2026, 12, 10)

# Kontrakty plików wyjściowych (zgodne z docs/architecture/diagrams/Data-Lineage.md)
KOLUMNY_FIN_KOSZTY_EDYCJI = [
    "kod_kosztu_edycji",
    "kod_edycji",
    "kod_kursu",
    "kod_formatu",
    "status_edycji",
    "data_ksiegowania",
    "koszt_trenerow",
    "koszt_sali_platformy",
    "koszt_materialow",
    "koszt_cateringu",
    "koszt_calkowity",
    "status_rozliczenia",
]

KOLUMNY_FIN_KOSZTY_MARKETINGU = [
    "kod_kampanii",
    "rok",
    "miesiac",
    "rok_miesiac",
    "data_ksiegowania",
    "kanal_marketingowy",
    "kategoria",
    "koszt_kampanii",
    "liczba_klikniec",
    "liczba_leadow",
]

KOLUMNY_FIN_PLAN_SPRZEDAZY = [
    "kod_planu",
    "rok",
    "miesiac",
    "rok_miesiac",
    "kod_kursu",
    "kategoria",
    "plan_zapisow",
    "plan_przychodu_netto",
]

KOLUMNY_ANK_ODPOWIEDZI = [
    "kod_ankiety",
    "kod_edycji",
    "kod_kursu",
    "kod_prowadzacego",
    "id_uczestnika_zrodlo",
    "data_ankiety",
    "ocena_ogolna",
    "ocena_trenera",
    "ocena_materialow",
    "ocena_organizacji",
    "nps",
    "kategoria_nps",
    "komentarz",
]

KANALY_MARKETINGOWE: list[tuple[str, Decimal, Decimal]] = [
    # (nazwa_kanalu, udzial_budzetu, sredni_cpc_zl)
    ("Google Ads", Decimal("0.30"), Decimal("4.80")),
    ("LinkedIn Ads", Decimal("0.28"), Decimal("14.50")),
    ("Meta Ads", Decimal("0.16"), Decimal("3.20")),
    ("E-mail marketing", Decimal("0.10"), Decimal("1.40")),
    ("SEO i content", Decimal("0.09"), Decimal("2.10")),
    ("Eventy i webinary", Decimal("0.07"), Decimal("9.50")),
]

KOMENTARZE_PROMOTOR = [
    "Bardzo praktyczne szkolenie, świetnie przygotowane przykłady biznesowe.",
    "Prowadzący jasno tłumaczył trudne zagadnienia i odpowiadał na wszystkie pytania.",
    "Materiały są kompletne i od razu przydały mi się w codziennej pracy.",
    "Świetne tempo zajęć oraz bardzo dobra organizacja całego kursu.",
    "Zdecydowanie polecam zespołom analitycznym, dużo konkretnych ćwiczeń.",
    "Najlepsze szkolenie branżowe, w jakim brałem udział w tym roku.",
]

KOMENTARZE_PASYWNY = [
    "Kurs merytoryczny, ale przydałoby się więcej ćwiczeń praktycznych na końcu.",
    "Dobra organizacja, chociaż tempo w drugim dniu było dość szybkie.",
    "Materiały w porządku, część tematów była dla mnie już znana.",
    "Szkolenie spełniło podstawowe oczekiwania, trener kompetentny.",
    "Warto rozbudować sekcję z zadaniami z realnych zbiorów danych.",
]

KOMENTARZE_KRYTYK = [
    "Zbyt szybkie tempo zajęć, zabrakło czasu na spokojne omówienie ćwiczeń.",
    "Oczekiwałem bardziej zaawansowanych przykładów dopasowanych do praktyki.",
    "Problemy organizacyjne na starcie obniżyły komfort uczestnictwa.",
    "Materiały wymagałyby aktualizacji i bardziej czytelnych instrukcji krok po kroku.",
]


def _pln(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _fmt_pln(val: Decimal) -> str:
    return f"{_pln(val):.2f}"


def _czytaj_csv(sciezka: Path) -> list[dict[str, str]]:
    with sciezka.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _zapisz_csv(sciezka: Path, kolumny: list[str], wiersze: list[dict[str, str]]) -> None:
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    with sciezka.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=kolumny, lineterminator="\n")
        writer.writeheader()
        writer.writerows(wiersze)


def _ostatni_dzien_miesiaca(rok: int, miesiac: int) -> date:
    ostatni = calendar.monthrange(rok, miesiac)[1]
    return date(rok, miesiac, ostatni)


def _generuj_koszty_edycji(
    rng: random.Random,
    kursy_by_kod: dict[str, dict[str, str]],
    edycje: list[dict[str, str]],
    uczestnicy_na_edycji: dict[str, int],
    przydzialy_na_edycji: dict[str, list[dict[str, str]]],
    stawki_trenerow: dict[str, Decimal],
    koszty_sal: dict[str, Decimal],
) -> list[dict[str, str]]:
    """Wyznacza koszty bezpośrednie dla każdej edycji (zrealizowanej, planowanej i odwołanej)."""
    wiersze: list[dict[str, str]] = []

    for nr, ed in enumerate(edycje, start=1):
        kod_ed = ed["kod_edycji"]
        kod_kursu = ed["kod_kursu"]
        kod_formatu = ed["kod_formatu"]
        status = ed["status_edycji"]
        d_start = date.fromisoformat(ed["data_rozpoczecia"])
        d_koniec = date.fromisoformat(ed["data_zakonczenia"])
        dni_trwania = max(1, (d_koniec - d_start).days + 1)
        godz_kursu = int(kursy_by_kod[kod_kursu]["czas_trwania_godz"])
        liczba_ucz = uczestnicy_na_edycji.get(kod_ed, 0)

        # 1. Koszt trenerów na podstawie rzeczywistych przydziałów (S4) albo katalogowego czasu kursu
        przydzialy = przydzialy_na_edycji.get(kod_ed, [])
        if przydzialy:
            bazowy_trener = sum(
                Decimal(p["liczba_godzin"]) * stawki_trenerow.get(p["kod_prowadzacego"], Decimal("260.00"))
                for p in przydzialy
            )
        else:
            godz_ef = godz_kursu if kod_formatu != "ELEARN" else max(2, godz_kursu // 4)
            bazowy_trener = Decimal(godz_ef) * Decimal("260.00")

        # 2. Koszt sali lub platformy w zależności od formatu
        if kod_formatu == "STACJ":
            koszt_dnia = koszty_sal.get(ed["kod_lokalizacji"], Decimal("1150.00"))
            bazowa_sala = koszt_dnia * Decimal(dni_trwania)
            bazowe_mat = Decimal(liczba_ucz) * Decimal(str(rng.randint(55, 85)))
            bazowy_catering = Decimal(liczba_ucz) * Decimal(dni_trwania) * Decimal(str(rng.randint(65, 95)))
        elif kod_formatu == "ONLINE":
            bazowa_sala = Decimal(dni_trwania) * Decimal(str(rng.randint(220, 340)))
            bazowe_mat = Decimal(liczba_ucz) * Decimal(str(rng.randint(25, 45)))
            bazowy_catering = Decimal("0.00")
        else:  # ELEARN
            bazowa_sala = Decimal(str(rng.randint(650, 1150))) + Decimal(liczba_ucz) * Decimal("18.00")
            bazowe_mat = Decimal(liczba_ucz) * Decimal(str(rng.randint(15, 28)))
            bazowy_catering = Decimal("0.00")

        # Korekta pod status edycji
        if status == "odwolana":
            # Koszt przygotowania i opłaty manipulacyjnej za odwołaną rezerwację
            k_trener = _pln(bazowy_trener * Decimal("0.15"))
            k_sala = _pln(bazowa_sala * Decimal("0.20"))
            k_mat = Decimal("0.00")
            k_cat = Decimal("0.00")
            status_rozl = "odwolany"
            d_ksieg = min(d_start, DATA_ODNIESIENIA)
        elif status == "planowana":
            # Budżet planowany (koszty jeszcze niezaksięgowane w pełni)
            k_trener = _pln(bazowy_trener)
            k_sala = _pln(bazowa_sala)
            k_mat = _pln(bazowe_mat)
            k_cat = _pln(bazowy_catering)
            status_rozl = "planowany"
            d_ksieg = d_start
        else:
            # Zrealizowana – niewielkie naturalne odchylenie realizacyjne +-5%
            odch = Decimal(str(round(rng.uniform(0.95, 1.05), 3)))
            k_trener = _pln(bazowy_trener * odch)
            k_sala = _pln(bazowa_sala)
            k_mat = _pln(bazowe_mat)
            k_cat = _pln(bazowy_catering)
            status_rozl = "rozliczony" if d_koniec <= DATA_ODNIESIENIA else "w_trakcie"
            d_ksieg = min(d_koniec, DATA_ODNIESIENIA)

        k_suma = _pln(k_trener + k_sala + k_mat + k_cat)
        wiersze.append({
            "kod_kosztu_edycji": f"KOS-{nr:05d}",
            "kod_edycji": kod_ed,
            "kod_kursu": kod_kursu,
            "kod_formatu": kod_formatu,
            "status_edycji": status,
            "data_ksiegowania": d_ksieg.isoformat(),
            "koszt_trenerow": _fmt_pln(k_trener),
            "koszt_sali_platformy": _fmt_pln(k_sala),
            "koszt_materialow": _fmt_pln(k_mat),
            "koszt_cateringu": _fmt_pln(k_cat),
            "koszt_calkowity": _fmt_pln(k_suma),
            "status_rozliczenia": status_rozl,
        })

    return wiersze


def _generuj_koszty_marketingu(
    rng: random.Random,
    kursy: list[dict[str, str]],
    edycje_by_kod: dict[str, dict[str, str]],
    zapisy: list[dict[str, str]],
    zwroty_na_zapis: dict[str, Decimal],
) -> list[dict[str, str]]:
    """Generuje miesięczne koszty kampanii marketingowych wg kanału i kategorii kursu."""
    kategorie = sorted({k["kategoria"] for k in kursy})
    kurs_kat = {k["kod_kursu"]: k["kategoria"] for k in kursy}

    # Przychód netto wg (rok, miesiac, kategoria) – pozwala skalować budżet marketingowy realistycznie (ok. 8–12% przychodu)
    przychod_kat_mies: dict[tuple[int, int, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
    okresy_zapisow: set[tuple[int, int]] = set()
    for z in zapisy:
        d = date.fromisoformat(z["data_zapisu"])
        okresy_zapisow.add((d.year, d.month))
        if z["data_platnosci"]:
            kat = kurs_kat[edycje_by_kod[z["kod_edycji"]]["kod_kursu"]]
            netto = Decimal(z["kwota_netto"]) - zwroty_na_zapis.get(z["kod_zapisu"], Decimal("0.00"))
            przychod_kat_mies[(d.year, d.month, kat)] += netto

    wiersze: list[dict[str, str]] = []
    nr = 0
    for rok, mies in sorted(okresy_zapisow):
        d_ksieg = min(_ostatni_dzien_miesiaca(rok, mies), DATA_ODNIESIENIA)
        rok_mies = f"{rok:04d}-{mies:02d}"
        for kat in kategorie:
            przychod = przychod_kat_mies.get((rok, mies, kat), Decimal("0.00"))
            # Bazowy budżet: ~9.5% przychodu kategorii (min. 1 800 zł dla miesięcy rozruchowych/niskich)
            wsp_mkt = Decimal(str(round(rng.uniform(0.08, 0.115), 3)))
            budzet_kat = max(Decimal("1800.00"), przychod * wsp_mkt)
            for kanal, udzial, cpc in KANALY_MARKETINGOWE:
                nr += 1
                mnoznik = Decimal(str(round(rng.uniform(0.85, 1.15), 3)))
                koszt = _pln(budzet_kat * udzial * mnoznik)
                klikniecia = max(15, int((koszt / cpc).to_integral_value(rounding=ROUND_HALF_UP)))
                conv_lead = Decimal(str(round(rng.uniform(0.045, 0.095), 4)))
                leady = max(1, int((Decimal(klikniecia) * conv_lead).to_integral_value(rounding=ROUND_HALF_UP)))

                wiersze.append({
                    "kod_kampanii": f"MKT-{rok:04d}{mies:02d}-{nr:04d}",
                    "rok": str(rok),
                    "miesiac": str(mies),
                    "rok_miesiac": rok_mies,
                    "data_ksiegowania": d_ksieg.isoformat(),
                    "kanal_marketingowy": kanal,
                    "kategoria": kat,
                    "koszt_kampanii": _fmt_pln(koszt),
                    "liczba_klikniec": str(klikniecia),
                    "liczba_leadow": str(leady),
                })

    return wiersze


def _generuj_plan_sprzedazy(
    rng: random.Random,
    kursy: list[dict[str, str]],
    edycje: list[dict[str, str]],
    edycje_by_kod: dict[str, dict[str, str]],
    zapisy: list[dict[str, str]],
    zwroty_na_zapis: dict[str, Decimal],
) -> list[dict[str, str]]:
    """Generuje plan sprzedaży na ziarnie kurs × miesiąc (Fact_Plan_Sprzedazy) dla wszystkich okresów edycji."""
    # Okresy wynikające z dat rozpoczęcia edycji (pokrywa cały horyzont 2024-01 .. 2027-02)
    okresy: set[tuple[int, int]] = set()
    for ed in edycje:
        d = date.fromisoformat(ed["data_rozpoczecia"])
        okresy.add((d.year, d.month))

    # Faktyczne wykonania na poziomie (rok, mies, kod_kursu) wg daty rozpoczęcia edycji + średnia per kurs
    wyk_zapisy: dict[tuple[int, int, str], int] = defaultdict(int)
    wyk_przychod: dict[tuple[int, int, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
    kurs_sr_zapisy: dict[str, list[int]] = defaultdict(list)

    for z in zapisy:
        if z["status_zapisu"] == "anulowany":
            continue
        ed = edycje_by_kod[z["kod_edycji"]]
        d = date.fromisoformat(ed["data_rozpoczecia"])
        klucz = (d.year, d.month, ed["kod_kursu"])
        wyk_zapisy[klucz] += 1
        if z["data_platnosci"]:
            netto = Decimal(z["kwota_netto"]) - zwroty_na_zapis.get(z["kod_zapisu"], Decimal("0.00"))
        else:
            # Dla edycji planowanych (jeszcze nieopłaconych) uwzględniamy zakontraktowaną kwotę netto
            netto = Decimal(z["kwota_netto"])
        wyk_przychod[klucz] += netto

    for (_, _, kod_k), ile in wyk_zapisy.items():
        kurs_sr_zapisy[kod_k].append(ile)

    wiersze: list[dict[str, str]] = []
    nr = 0
    for rok, mies in sorted(okresy):
        rok_mies = f"{rok:04d}-{mies:02d}"
        for kurs in kursy:
            nr += 1
            kod_k = kurs["kod_kursu"]
            cena_kat = Decimal(kurs["cena_katalogowa"])
            klucz = (rok, mies, kod_k)

            faktyczne_zap = wyk_zapisy.get(klucz, 0)
            faktyczny_przych = wyk_przychod.get(klucz, Decimal("0.00"))

            if faktyczne_zap > 0:
                # Realistyczny plan z odchyleniem od -12% do +15% względem wykonania
                wsp_zap = rng.uniform(0.88, 1.14)
                wsp_przych = Decimal(str(round(rng.uniform(0.88, 1.15), 3)))
                plan_zap = max(5, int(round(faktyczne_zap * wsp_zap)))
                plan_przych = _pln(max(Decimal("5000.00"), faktyczny_przych * wsp_przych))
            else:
                # Miesiąc bez zaplanowanej edycji tego kursu – mały konserwatywny plan bazowy
                sr_z = kurs_sr_zapisy.get(kod_k, [12])
                plan_zap = max(4, int(round((sum(sr_z) / len(sr_z)) * rng.uniform(0.25, 0.45))))
                plan_przych = _pln(Decimal(plan_zap) * cena_kat * Decimal("0.82"))

            wiersze.append({
                "kod_planu": f"PLN-{rok:04d}{mies:02d}-{nr:04d}",
                "rok": str(rok),
                "miesiac": str(mies),
                "rok_miesiac": rok_mies,
                "kod_kursu": kod_k,
                "kategoria": kurs["kategoria"],
                "plan_zapisow": str(plan_zap),
                "plan_przychodu_netto": _fmt_pln(plan_przych),
            })

    return wiersze


def _generuj_ankiety(
    rng: random.Random,
    edycje_by_kod: dict[str, dict[str, str]],
    zapisy: list[dict[str, str]],
    glowny_trener_edycji: dict[str, str],
) -> list[dict[str, str]]:
    """Generuje ankiety ewaluacyjne (oceny 1–5 i NPS 0–10) dla zakończonych, zrealizowanych edycji."""
    # Jakość bazowa poszczególnych trenerów (deterministyczne, delikatne zróżnicowanie pod raport jakości S01-31)
    trenerzy = sorted({t for t in glowny_trener_edycji.values() if t})
    jakosc_trenera = {t: rng.uniform(-0.25, 0.35) for t in trenerzy}

    wiersze: list[dict[str, str]] = []
    nr = 0

    for z in zapisy:
        if z["status_zapisu"] != "potwierdzony":
            continue
        ed = edycje_by_kod[z["kod_edycji"]]
        if ed["status_edycji"] != "zrealizowana":
            continue
        d_koniec = date.fromisoformat(ed["data_zakonczenia"])
        if d_koniec > DATA_ODNIESIENIA:
            continue

        # Realistyczny wskaźnik zwrotu ankiet wg formatu (wyższy na stacjonarnych niż e-learningu)
        fmt = ed["kod_formatu"]
        p_odp = 0.62 if fmt == "STACJ" else (0.50 if fmt == "ONLINE" else 0.34)
        if z["czy_ukonczono"] == "false":
            p_odp *= 0.45
        if rng.random() > p_odp:
            continue

        kod_ed = ed["kod_edycji"]
        kod_trn = glowny_trener_edycji.get(kod_ed, "")
        bonus_trn = jakosc_trenera.get(kod_trn, 0.0)

        # Data wypełnienia ankiety: 0–14 dni po zakończeniu kursu, ale <= DATA_ODNIESIENIA
        max_dni = min(14, (DATA_ODNIESIENIA - d_koniec).days)
        d_ank = d_koniec + timedelta(days=rng.randint(0, max(0, max_dni)))

        # Bazowa satysfakcja (uczestnicy po częściowym zwrocie/reklamacji oceniają wyraźnie niżej)
        if z["status_platnosci"] == "zwrocona":
            bazowa = rng.gauss(2.6, 0.7)
        elif z["czy_ukonczono"] == "true":
            bazowa = rng.gauss(4.35 + bonus_trn, 0.65)
        else:
            bazowa = rng.gauss(3.55 + bonus_trn, 0.80)

        def _ocena(przesuniecie: float = 0.0) -> int:
            v = int(round(bazowa + przesuniecie + rng.gauss(0.0, 0.45)))
            return max(1, min(5, v))

        oc_ogolna = _ocena(0.0)
        oc_trenera = _ocena(0.15)
        oc_mat = _ocena(-0.05)
        oc_org = _ocena(0.05)

        # NPS (0–10) silnie skorelowany z oceną ogólną
        if oc_ogolna == 5:
            nps = rng.choices([8, 9, 10], weights=[0.12, 0.43, 0.45])[0]
        elif oc_ogolna == 4:
            nps = rng.choices([7, 8, 9, 10], weights=[0.22, 0.43, 0.27, 0.08])[0]
        elif oc_ogolna == 3:
            nps = rng.choices([5, 6, 7, 8], weights=[0.20, 0.35, 0.32, 0.13])[0]
        elif oc_ogolna == 2:
            nps = rng.choices([2, 3, 4, 5], weights=[0.20, 0.35, 0.30, 0.15])[0]
        else:
            nps = rng.choices([0, 1, 2, 3], weights=[0.30, 0.30, 0.25, 0.15])[0]

        if nps >= 9:
            kat_nps = "Promotor"
            komentarz = rng.choice(KOMENTARZE_PROMOTOR) if rng.random() < 0.65 else ""
        elif nps >= 7:
            kat_nps = "Pasywny"
            komentarz = rng.choice(KOMENTARZE_PASYWNY) if rng.random() < 0.55 else ""
        else:
            kat_nps = "Krytyk"
            komentarz = rng.choice(KOMENTARZE_KRYTYK) if rng.random() < 0.80 else ""

        nr += 1
        wiersze.append({
            "kod_ankiety": f"ANK-{nr:06d}",
            "kod_edycji": kod_ed,
            "kod_kursu": ed["kod_kursu"],
            "kod_prowadzacego": kod_trn,
            "id_uczestnika_zrodlo": z["id_uczestnika_zrodlo"],
            "data_ankiety": d_ank.isoformat(),
            "ocena_ogolna": str(oc_ogolna),
            "ocena_trenera": str(oc_trenera),
            "ocena_materialow": str(oc_mat),
            "ocena_organizacji": str(oc_org),
            "nps": str(nps),
            "kategoria_nps": kat_nps,
            "komentarz": komentarz,
        })

    return wiersze


def generuj_finanse_i_ankiety(
    katalog_wejscia: Path = DOMYSLNY_KATALOG,
    katalog_wyjscia: Path | None = None,
    seed: int = 42,
) -> dict[str, int]:
    """Generuje pliki CSV dla S6 (finanse/) i S5 (ankiety/) na podstawie danych S1 (+ opcjonalnie S4).

    Zwraca słownik {sciezka_wzgledna: liczba_wierszy}.
    """
    if katalog_wyjscia is None:
        katalog_wyjscia = katalog_wejscia

    kat_s1 = katalog_wejscia / "system_zapisow"
    wymagane_s1 = ("kursy.csv", "edycje.csv", "zapisy.csv", "zwroty.csv")
    brakujace = [p for p in wymagane_s1 if not (kat_s1 / p).exists()]
    if brakujace:
        raise FileNotFoundError(
            f"Brak plików źródłowych S1 w {kat_s1}: {', '.join(brakujace)}. "
            f"Najpierw uruchom: python src/generator/generuj_sprzedaz.py"
        )

    kursy = _czytaj_csv(kat_s1 / "kursy.csv")
    edycje = _czytaj_csv(kat_s1 / "edycje.csv")
    zapisy = _czytaj_csv(kat_s1 / "zapisy.csv")
    zwroty = _czytaj_csv(kat_s1 / "zwroty.csv")

    kursy_by_kod = {k["kod_kursu"]: k for k in kursy}
    edycje_by_kod = {e["kod_edycji"]: e for e in edycje}

    uczestnicy_na_edycji: dict[str, int] = defaultdict(int)
    for z in zapisy:
        if z["status_zapisu"] != "anulowany":
            uczestnicy_na_edycji[z["kod_edycji"]] += 1

    zwroty_na_zapis: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for w in zwroty:
        zwroty_na_zapis[w["kod_zapisu"]] += Decimal(w["kwota_zwrotu"])

    # Opcjonalny odczyt S4 (harmonogramowanie) – jeśli obecny, używamy rzeczywistych stawek, sal i głównych trenerów
    kat_s4 = katalog_wejscia / "harmonogramowanie"
    przydzialy_na_edycji: dict[str, list[dict[str, str]]] = defaultdict(list)
    glowny_trener_edycji: dict[str, str] = {}
    stawki_trenerow: dict[str, Decimal] = {}
    koszty_sal: dict[str, Decimal] = {}

    if (kat_s4 / "hr_prowadzacy.csv").exists():
        for t in _czytaj_csv(kat_s4 / "hr_prowadzacy.csv"):
            stawki_trenerow[t["kod_prowadzacego"]] = Decimal(t["stawka_godz"])
    if (kat_s4 / "hr_sale.csv").exists():
        for s in _czytaj_csv(kat_s4 / "hr_sale.csv"):
            koszty_sal[s["kod_lokalizacji"]] = Decimal(s["koszt_dnia"])
    if (kat_s4 / "hr_przydzialy.csv").exists():
        for p in _czytaj_csv(kat_s4 / "hr_przydzialy.csv"):
            przydzialy_na_edycji[p["kod_edycji"]].append(p)
            if p["rola_prowadzacego"] == "Główny trener" or p["kod_edycji"] not in glowny_trener_edycji:
                glowny_trener_edycji[p["kod_edycji"]] = p["kod_prowadzacego"]

    rng = random.Random(seed)
    koszty_edycji = _generuj_koszty_edycji(
        rng, kursy_by_kod, edycje, uczestnicy_na_edycji, przydzialy_na_edycji, stawki_trenerow, koszty_sal
    )
    koszty_marketingu = _generuj_koszty_marketingu(rng, kursy, edycje_by_kod, zapisy, zwroty_na_zapis)
    plan_sprzedazy = _generuj_plan_sprzedazy(rng, kursy, edycje, edycje_by_kod, zapisy, zwroty_na_zapis)
    ankiety = _generuj_ankiety(rng, edycje_by_kod, zapisy, glowny_trener_edycji)

    kat_fin = katalog_wyjscia / "finanse"
    kat_ank = katalog_wyjscia / "ankiety"

    _zapisz_csv(kat_fin / "fin_koszty_edycji.csv", KOLUMNY_FIN_KOSZTY_EDYCJI, koszty_edycji)
    _zapisz_csv(kat_fin / "fin_koszty_marketingu.csv", KOLUMNY_FIN_KOSZTY_MARKETINGU, koszty_marketingu)
    _zapisz_csv(kat_fin / "fin_plan_sprzedazy.csv", KOLUMNY_FIN_PLAN_SPRZEDAZY, plan_sprzedazy)
    _zapisz_csv(kat_ank / "ank_odpowiedzi.csv", KOLUMNY_ANK_ODPOWIEDZI, ankiety)

    return {
        "finanse/fin_koszty_edycji.csv": len(koszty_edycji),
        "finanse/fin_koszty_marketingu.csv": len(koszty_marketingu),
        "finanse/fin_plan_sprzedazy.csv": len(plan_sprzedazy),
        "ankiety/ank_odpowiedzi.csv": len(ankiety),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--wejscie",
        type=Path,
        default=DOMYSLNY_KATALOG,
        help=f"katalog bazowy ze źródłami S1/S4 (domyślnie {DOMYSLNY_KATALOG.relative_to(REPO_ROOT)})",
    )
    parser.add_argument(
        "--wyjscie",
        type=Path,
        default=None,
        help="katalog bazowy na pliki S5/S6 (domyślnie ten sam co --wejscie)",
    )
    parser.add_argument("--seed", type=int, default=42, help="ziarno generatora dla odtwarzalności (domyślnie 42)")
    args = parser.parse_args()

    wejscie = args.wejscie.resolve()
    wyjscie = args.wyjscie.resolve() if args.wyjscie else wejscie
    licznosci = generuj_finanse_i_ankiety(wejscie, wyjscie, seed=args.seed)

    print(f"Wygenerowano finanse (S6) i ankiety (S5) (seed={args.seed}) w: {wyjscie}")
    for plik, liczba in licznosci.items():
        print(f"  {plik:<42} {liczba:>8} wierszy")
    return 0


if __name__ == "__main__":
    sys.exit(main())