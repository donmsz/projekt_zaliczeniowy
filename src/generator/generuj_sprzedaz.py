"""S01-07a (#97) | Generator danych syntetycznych: system zapisów (S1), CRM B2B (S2) i harmonogramowanie (S4).

Generuje spójny, odtwarzalny (stały seed) pełny zbiór danych syntetycznych firmy EduPro:
  * S1 – data/generated/system_zapisow/ (8 plików CSV, 100% zgodnych z kontraktem v2 z src/etl/sales/kontrakt.py):
         kursy.csv, edycje.csv, klienci.csv, uczestnicy.csv, rabaty.csv, zamowienia.csv, zapisy.csv, zwroty.csv,
  * S2 – data/generated/crm/crm_klienci_b2b.csv (dane CRM klientów korporacyjnych, powiązane po id_klienta_b2b),
  * S4 – data/generated/harmonogramowanie/ (hr_prowadzacy.csv, hr_sale.csv, hr_przydzialy.csv – pod Bridge_Edycja_Prowadzacy).

Wymagania: wyłącznie Python 3.10+ (biblioteka standardowa, bez zewnętrznych zależności).

Użycie (z katalogu głównego repozytorium):
    python src/generator/generuj_sprzedaz.py
    python src/generator/generuj_sprzedaz.py --seed 42 --edycje 480 --zapisy-min 22000
    python src/generator/generuj_sprzedaz.py --wyjscie data/generated
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src" / "etl"))
sys.path.insert(0, str(REPO_ROOT / "src"))

from sales.kontrakt import PLIKI  # noqa: E402
from generator.slowniki import (  # noqa: E402
    FIRMY_BRANZE_NAZWY,
    FIRMY_PREFIKSY,
    FORMY_PRAWNE,
    IMIONA_M,
    IMIONA_Z,
    KURSY,
    MIASTA,
    NAZWISKA,
    OPIEKUNOWIE_B2B,
    PROWADZACY,
    RABATY,
    SALE,
    generuj_nip,
    zenska_forma_nazwiska,
)

DOMYSLNE_WYJSCIE = REPO_ROOT / "data" / "generated"
DATA_ODNIESIENIA = date(2026, 12, 10)
DATA_MIN_KALENDARZ = date(2023, 1, 1)
DATA_MIN_ZAPIS = date(2023, 1, 2)
DATA_MAX_KALENDARZ = date(2027, 12, 31)

# Kontrakty dodatkowych źródeł (S2 CRM, S4 harmonogramowanie – wg Data-Lineage.md i SCD2_Bridge.md)
KOLUMNY_CRM_B2B = [
    "id_klienta_b2b", "kod_klienta", "nazwa_firmy", "nip", "branza",
    "wielkosc_firmy", "segment_klienta", "miasto", "opiekun_b2b",
    "data_pozyskania", "status_umowy",
]
KOLUMNY_HR_PROWADZACY = [
    "kod_prowadzacego", "imie", "nazwisko", "specjalizacja", "typ_umowy",
    "stawka_godz", "miasto", "data_zatrudnienia", "czy_aktywny",
]
KOLUMNY_HR_SALE = [
    "kod_lokalizacji", "nazwa_sali", "miasto", "kraj", "adres", "pojemnosc", "koszt_dnia",
]
KOLUMNY_HR_PRZYDZIALY = [
    "kod_edycji", "kod_prowadzacego", "rola_prowadzacego", "liczba_godzin",
]

# Sezonowość miesięczna (wyższy popyt Q1 i Q4, niższy w wakacje)
WAGI_MIESIECY = {
    1: 1.05, 2: 1.18, 3: 1.22, 4: 1.05, 5: 1.02, 6: 0.92,
    7: 0.68, 8: 0.72, 9: 1.10, 10: 1.25, 11: 1.22, 12: 0.85,
}
WAGI_LAT = {2024: 0.88, 2025: 1.00, 2026: 1.14, 2027: 1.15}


def _pln(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _fmt_pln(val: Decimal) -> str:
    return f"{_pln(val):.2f}"


def _clamp_date(d: date, low: date = DATA_MIN_KALENDARZ, high: date = DATA_MAX_KALENDARZ) -> date:
    if d < low:
        return low
    if d > high:
        return high
    return d


def _zapisz_csv(sciezka: Path, kolumny: list[str], wiersze: list[dict[str, str]]) -> None:
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    with sciezka.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=kolumny, lineterminator="\n")
        writer.writeheader()
        writer.writerows(wiersze)


def _generuj_kursy() -> list[dict[str, str]]:
    wiersze = []
    for kod, nazwa, kat, poz, cena, godz, data_mod in KURSY:
        wiersze.append({
            "kod_kursu": kod,
            "nazwa_kursu": nazwa,
            "kategoria": kat,
            "poziom_trudnosci": poz,
            "opis": f"Kurs {nazwa.lower()} – program autorski EduPro",
            "cena_katalogowa": cena,
            "czas_trwania_godz": str(godz),
            "data_modyfikacji": data_mod,
        })
    return wiersze


def _generuj_rabaty() -> list[dict[str, str]]:
    return [
        {
            "kod_rabatu": kod,
            "nazwa_rabatu": nazwa,
            "typ_rabatu": typ,
            "wartosc_rabatu": wart,
            "typ_klienta": klient,
            "data_od": d_od,
            "data_do": d_do,
        }
        for kod, nazwa, typ, wart, klient, d_od, d_do in RABATY
    ]


def _generuj_sale_i_prowadzacych() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    hr_sale = [
        {
            "kod_lokalizacji": kod,
            "nazwa_sali": nazwa,
            "miasto": miasto,
            "kraj": kraj,
            "adres": adres,
            "pojemnosc": str(poj),
            "koszt_dnia": koszt,
        }
        for kod, nazwa, miasto, kraj, adres, poj, koszt in SALE
    ]
    hr_prowadzacy = [
        {
            "kod_prowadzacego": kod,
            "imie": imie,
            "nazwisko": nazw,
            "specjalizacja": spec,
            "typ_umowy": umowa,
            "stawka_godz": stawka,
            "miasto": miasto,
            "data_zatrudnienia": zatrud,
            "czy_aktywny": "true",
        }
        for kod, imie, nazw, spec, umowa, stawka, miasto, zatrud in PROWADZACY
    ]
    return hr_sale, hr_prowadzacy


def _generuj_klientow_i_uczestnikow(
    rng: random.Random,
    liczba_b2b: int = 200,
    liczba_b2c: int = 5800,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], dict[str, list[str]]]:
    """Tworzy klientów B2B/B2C, rekordy CRM B2B (S2) oraz uczestników."""
    klienci: list[dict[str, str]] = []
    crm_b2b: list[dict[str, str]] = []
    uczestnicy: list[dict[str, str]] = []
    uczestnicy_klienta: dict[str, list[str]] = {}

    uzyte_nipy: set[str] = set()
    uzyte_nazwy: set[str] = set()
    ucz_nr = 0

    def _losuj_osobe() -> tuple[str, str]:
        if rng.random() < 0.5:
            imie = rng.choice(IMIONA_Z)
            nazwisko = zenska_forma_nazwiska(rng.choice(NAZWISKA))
        else:
            imie = rng.choice(IMIONA_M)
            nazwisko = rng.choice(NAZWISKA)
        return imie, nazwisko

    def _losuj_tel(nr: int) -> str:
        srodek = (nr // 1000) % 900 + 100
        koniec = rng.randint(100, 999)
        return f"+48 500 {srodek:03d} {koniec:03d}"

    # Klienci B2B (KL-B0001 .. KL-B0200)
    for i in range(1, liczba_b2b + 1):
        kod_kl = f"KL-B{i:04d}"
        id_crm = f"CRM-{1000 + i}"
        while True:
            pref = rng.choice(FIRMY_PREFIKSY)
            suf, branza = rng.choice(FIRMY_BRANZE_NAZWY)
            forma = rng.choice(FORMY_PRAWNE)
            nazwa = f"{pref} {suf} {forma}"
            if nazwa not in uzyte_nazwy:
                uzyte_nazwy.add(nazwa)
                break
        nip = generuj_nip(rng, uzyte_nipy)
        segment = "Korporacja" if rng.random() < 0.35 else "MŚP"
        wielkosc = "250+" if segment == "Korporacja" else rng.choice(["10-49", "50-249"])
        miasto = rng.choice(MIASTA)
        data_rej = date(2023, 3, 1) + timedelta(days=rng.randint(0, 240))
        data_rej_str = data_rej.isoformat()

        klienci.append({
            "kod_klienta": kod_kl,
            "typ_klienta": "B2B",
            "nazwa_firmy": nazwa,
            "nip": nip,
            "id_klienta_b2b": id_crm,
            "segment_klienta": segment,
            "miasto": miasto,
            "data_rejestracji": data_rej_str,
        })
        crm_b2b.append({
            "id_klienta_b2b": id_crm,
            "kod_klienta": kod_kl,
            "nazwa_firmy": nazwa,
            "nip": nip,
            "branza": branza,
            "wielkosc_firmy": wielkosc,
            "segment_klienta": segment,
            "miasto": miasto,
            "opiekun_b2b": rng.choice(OPIEKUNOWIE_B2B),
            "data_pozyskania": data_rej_str,
            "status_umowy": rng.choices(["aktywna", "ramowa", "wygasla"], weights=[0.55, 0.37, 0.08])[0],
        })

        liczba_prac = rng.randint(14, 34) if segment == "Korporacja" else rng.randint(8, 18)
        lista_ucz: list[str] = []
        for _ in range(liczba_prac):
            ucz_nr += 1
            id_ucz = f"UCZ-{ucz_nr:05d}"
            imie, nazwisko = _losuj_osobe()
            d_ucz = _clamp_date(data_rej + timedelta(days=rng.randint(0, 60)), DATA_MIN_KALENDARZ, date(2023, 11, 1))
            uczestnicy.append({
                "id_uczestnika_zrodlo": id_ucz,
                "kod_klienta": kod_kl,
                "imie": imie,
                "nazwisko": nazwisko,
                "email": f"uczestnik{ucz_nr:05d}@example.com",
                "telefon": _losuj_tel(ucz_nr),
                "data_rejestracji": d_ucz.isoformat(),
            })
            lista_ucz.append(id_ucz)
        uczestnicy_klienta[kod_kl] = lista_ucz

    # Klienci B2C (KL-C0001 .. KL-C5800) – 1 klient = 1 uczestnik
    for i in range(1, liczba_b2c + 1):
        kod_kl = f"KL-C{i:04d}"
        miasto = rng.choice(MIASTA)
        data_rej = date(2023, 6, 1) + timedelta(days=rng.randint(0, 950))
        data_rej_str = data_rej.isoformat()

        klienci.append({
            "kod_klienta": kod_kl,
            "typ_klienta": "B2C",
            "nazwa_firmy": "",
            "nip": "",
            "id_klienta_b2b": "",
            "segment_klienta": "Klient indywidualny",
            "miasto": miasto,
            "data_rejestracji": data_rej_str,
        })
        ucz_nr += 1
        id_ucz = f"UCZ-{ucz_nr:05d}"
        imie, nazwisko = _losuj_osobe()
        uczestnicy.append({
            "id_uczestnika_zrodlo": id_ucz,
            "kod_klienta": kod_kl,
            "imie": imie,
            "nazwisko": nazwisko,
            "email": f"uczestnik{ucz_nr:05d}@example.com",
            "telefon": _losuj_tel(ucz_nr),
            "data_rejestracji": data_rej_str,
        })
        uczestnicy_klienta[kod_kl] = [id_ucz]

    return klienci, crm_b2b, uczestnicy, uczestnicy_klienta


def _generuj_edycje_i_przydzialy(
    rng: random.Random,
    kursy: list[dict[str, str]],
    liczba_edycji: int,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Tworzy min. 300 edycji w horyzoncie >= 36 mies. (2024-01 .. 2027-02) oraz przydziały trenerów (S4)."""
    kurs_by_kod = {k["kod_kursu"]: k for k in kursy}
    trenerzy_wg_kat: dict[str, list[str]] = {}
    for kod, _, _, spec, *_ in PROWADZACY:
        trenerzy_wg_kat.setdefault(spec, []).append(kod)

    # 38 miesięcy: 2024-01 .. 2027-02 (w tym 35 miesięcy historycznych i 3 planowane)
    miesiace: list[tuple[int, int]] = []
    for rok in (2024, 2025, 2026):
        for m in range(1, 13):
            miesiace.append((rok, m))
    miesiace.extend([(2027, 1), (2027, 2)])

    # Rozkład liczby edycji na miesiące z sezonowością i wzrostem YoY
    wagi = [WAGI_MIESIECY[m] * WAGI_LAT[r] for r, m in miesiace]
    suma_wag = sum(wagi)
    liczby_w_mies = [max(4, round(liczba_edycji * w / suma_wag)) for w in wagi]
    roznica = liczba_edycji - sum(liczby_w_mies)
    idx = 0
    while roznica != 0:
        krok = 1 if roznica > 0 else -1
        if liczby_w_mies[idx] + krok >= 4:
            liczby_w_mies[idx] += krok
            roznica -= krok
        idx = (idx + 1) % len(liczby_w_mies)

    edycje_surowe: list[tuple[date, dict[str, str], str]] = []
    for (rok, mies), ile in zip(miesiace, liczby_w_mies):
        # Stratyfikowany przydział formatów w miesiącu: gwarantuje obecność 3 formatów i spójny trend YoY
        ile_elearn = max(1, round(ile * 0.28))
        ile_stacj = max(1, round(ile * 0.33))
        ile_online = max(1, ile - ile_elearn - ile_stacj)
        formaty_mies = ["ELEARN"] * ile_elearn + ["STACJ"] * ile_stacj + ["ONLINE"] * ile_online
        while len(formaty_mies) > ile:
            formaty_mies.pop()
        while len(formaty_mies) < ile:
            formaty_mies.append("ONLINE")
        rng.shuffle(formaty_mies)

        for kod_formatu in formaty_mies:
            kurs = rng.choice(kursy)
            kod_kursu = kurs["kod_kursu"]
            cena_kat = Decimal(kurs["cena_katalogowa"])
            godz = int(kurs["czas_trwania_godz"])

            dzien = rng.randint(2, 26)
            d_start = date(rok, mies, dzien)

            if kod_formatu == "STACJ":
                sala = rng.choice(SALE)
                kod_lok, _, miasto, _, _, poj, _ = sala
                limit_miejsc = poj
                dni_trwania = max(1, (godz + 7) // 8)
                d_koniec = d_start + timedelta(days=dni_trwania - 1)
                mnoznik_ceny = Decimal(str(rng.choice(["1.00", "1.00", "1.05"])))
            elif kod_formatu == "ONLINE":
                kod_lok = "ONLINE"
                miasto = ""
                limit_miejsc = rng.choice([30, 36, 40, 48])
                dni_trwania = max(1, (godz + 7) // 8)
                d_koniec = d_start + timedelta(days=dni_trwania - 1)
                mnoznik_ceny = Decimal(str(rng.choice(["0.90", "0.95", "1.00"])))
            else:
                kod_lok = "ONLINE"
                miasto = ""
                limit_miejsc = rng.choice([150, 180, 220, 260])
                d_koniec = d_start + timedelta(days=30)
                mnoznik_ceny = Decimal(str(rng.choice(["0.70", "0.75", "0.80"])))

            cena = _pln(cena_kat * mnoznik_ceny)
            if d_start > DATA_ODNIESIENIA:
                status_edycji = "planowana"
            else:
                # Ok. 7% edycji stacjonarnych i 6% online zostaje odwołanych (e-learning rzadziej: 2%)
                p_odw = 0.075 if kod_formatu == "STACJ" else (0.06 if kod_formatu == "ONLINE" else 0.02)
                status_edycji = "odwolana" if rng.random() < p_odw else "zrealizowana"

            edycje_surowe.append((
                d_start,
                {
                    "kod_edycji": "",  # nadane po posortowaniu chronologicznym
                    "kod_kursu": kod_kursu,
                    "kod_formatu": kod_formatu,
                    "kod_lokalizacji": kod_lok,
                    "miasto": miasto,
                    "data_rozpoczecia": d_start.isoformat(),
                    "data_zakonczenia": d_koniec.isoformat(),
                    "limit_miejsc": str(limit_miejsc),
                    "cena": _fmt_pln(cena),
                    "status_edycji": status_edycji,
                },
                kurs_by_kod[kod_kursu]["kategoria"],
            ))

    edycje_surowe.sort(key=lambda x: (x[0], x[1]["kod_kursu"], x[1]["kod_formatu"]))

    edycje: list[dict[str, str]] = []
    przydzialy: list[dict[str, str]] = []
    for nr, (d_start, ed, kategoria) in enumerate(edycje_surowe, start=1):
        kod_edycji = f"ED-{d_start:%Y%m}-{nr:03d}"
        ed["kod_edycji"] = kod_edycji
        edycje.append(ed)

        pula = trenerzy_wg_kat[kategoria]
        godz = int(kurs_by_kod[ed["kod_kursu"]]["czas_trwania_godz"])
        glowny = rng.choice(pula)
        # Ok. 30% edycji stacjonarnych/online ma współprowadzącego (relacja M:N pod Bridge_Edycja_Prowadzacy)
        czy_wspol = ed["kod_formatu"] in ("STACJ", "ONLINE") and len(pula) >= 2 and rng.random() < 0.30
        if czy_wspol:
            wspol = rng.choice([t for t in pula if t != glowny])
            godz_glowny = max(2, int(round(godz * 0.65)))
            godz_wspol = max(2, godz - godz_glowny)
            przydzialy.append({
                "kod_edycji": kod_edycji,
                "kod_prowadzacego": glowny,
                "rola_prowadzacego": "Główny trener",
                "liczba_godzin": str(godz_glowny),
            })
            przydzialy.append({
                "kod_edycji": kod_edycji,
                "kod_prowadzacego": wspol,
                "rola_prowadzacego": "Współprowadzący",
                "liczba_godzin": str(godz_wspol),
            })
        else:
            godz_trener = godz if ed["kod_formatu"] != "ELEARN" else max(2, godz // 4)
            przydzialy.append({
                "kod_edycji": kod_edycji,
                "kod_prowadzacego": glowny,
                "rola_prowadzacego": "Główny trener",
                "liczba_godzin": str(godz_trener),
            })

    return edycje, przydzialy


def _wybierz_rabat(
    rng: random.Random,
    typ_klienta: str,
    segment_klienta: str,
    liczba_miejsc: int,
    data_zapisu: date,
    kwota_brutto: Decimal,
    rabaty_info: dict[str, dict[str, str]],
    czy_powracajacy_b2c: bool = False,
) -> tuple[str, Decimal]:
    """Dobiera dopuszczalny kod rabatu zgodny z regułami W08 i W10-rabat-klient."""
    kandydaci: list[str] = []
    if typ_klienta == "B2B":
        if liczba_miejsc >= 5:
            kandydaci.append("GRUPA-15")
        if segment_klienta == "Korporacja":
            kandydaci.append("KORPO-20")
        kandydaci.append("B2B-10")
        if rng.random() < 0.15:
            kandydaci.append("EARLY-100")
        szansa_rabatu = 0.68
    else:
        kandydaci.extend(["PROMO-15", "EARLY-100"])
        if czy_powracajacy_b2c:
            kandydaci.append("POWROT-200")
        szansa_rabatu = 0.32

    if rng.random() > szansa_rabatu:
        return "", Decimal("0.00")

    dozwolone = []
    for kod in kandydaci:
        r = rabaty_info[kod]
        d_od = date.fromisoformat(r["data_od"])
        d_do = date.fromisoformat(r["data_do"]) if r["data_do"] else DATA_MAX_KALENDARZ
        if d_od <= data_zapisu <= d_do and r["typ_klienta"] in (typ_klienta, "wszyscy"):
            dozwolone.append(kod)
    if not dozwolone:
        return "", Decimal("0.00")

    kod_rabatu = dozwolone[0] if typ_klienta == "B2B" and rng.random() < 0.7 else rng.choice(dozwolone)
    r = rabaty_info[kod_rabatu]
    wart = Decimal(r["wartosc_rabatu"])
    if r["typ_rabatu"] == "procentowy":
        kwota_rab = _pln(kwota_brutto * wart / Decimal("100"))
    else:
        kwota_rab = min(wart, _pln(kwota_brutto * Decimal("0.50")))
    return kod_rabatu, _pln(kwota_rab)


def _generuj_zamowienia_zapisy_zwroty(
    rng: random.Random,
    edycje: list[dict[str, str]],
    klienci: list[dict[str, str]],
    uczestnicy_klienta: dict[str, list[str]],
    rabaty: list[dict[str, str]],
    zapisy_min: int,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Generuje zamówienia B2B/B2C, zapisy i zwroty w 100% zgodne z regułami W01–W10."""
    klienci_b2b = [k for k in klienci if k["typ_klienta"] == "B2B"]
    klienci_b2c = [k for k in klienci if k["typ_klienta"] == "B2C"]
    rabaty_info = {r["kod_rabatu"]: r for r in rabaty}

    zamowienia: list[dict[str, str]] = []
    zapisy: list[dict[str, str]] = []
    zwroty: list[dict[str, str]] = []

    zam_nr = 0
    zap_nr = 0
    zwr_nr = 0

    # Śledzenie najwcześniejszej daty zapisu uczestnika B2C (dla rabatu POWROT-200)
    pierwszy_zapis_ucz: dict[str, date] = {}

    # Sprawdzenie, czy łączna pojemność edycji w ogóle pozwala osiągnąć zapisy_min
    laczna_pojemnosc = sum(int(ed["limit_miejsc"]) for ed in edycje)
    if laczna_pojemnosc < zapisy_min:
        raise ValueError(
            f"Nie da się wygenerować {zapisy_min} zapisów przy {len(edycje)} edycjach "
            f"(łączny limit miejsc: {laczna_pojemnosc}). Zwiększ --edycje lub zmniejsz --zapisy-min."
        )

    # Wyznaczamy docelową liczbę zapisów na każdą edycję przy realistycznym fill rate
    cele_edycji: list[int] = []
    for ed in edycje:
        limit_m = int(ed["limit_miejsc"])
        status = ed["status_edycji"]
        if status == "odwolana":
            wyp = rng.uniform(0.18, 0.35)
        elif status == "planowana":
            wyp = rng.uniform(0.35, 0.65)
        else:
            wyp = rng.uniform(0.65, 0.94)
        cele_edycji.append(max(4, min(limit_m, int(round(limit_m * wyp)))))

    # Jeśli pierwsza estymacja nie osiąga zapisy_min, dopychamy najpierw zrealizowane, potem planowane edycje
    suma_celow = sum(cele_edycji)
    if suma_celow < zapisy_min:
        brak = zapisy_min - suma_celow
        for statusy_dop in (("zrealizowana",), ("planowana", "odwolana")):
            if brak <= 0:
                break
            indeksy_luzne = [
                i for i, ed in enumerate(edycje)
                if ed["status_edycji"] in statusy_dop and int(ed["limit_miejsc"]) > cele_edycji[i]
            ]
            while brak > 0 and indeksy_luzne:
                for i in list(indeksy_luzne):
                    if brak <= 0:
                        break
                    if cele_edycji[i] < int(edycje[i]["limit_miejsc"]):
                        cele_edycji[i] += 1
                        brak -= 1
                    else:
                        indeksy_luzne.remove(i)

    for ed, cel_zapisow in zip(edycje, cele_edycji):
        kod_edycji = ed["kod_edycji"]
        kod_formatu = ed["kod_formatu"]
        status_edycji = ed["status_edycji"]
        d_start = date.fromisoformat(ed["data_rozpoczecia"])
        d_koniec = date.fromisoformat(ed["data_zakonczenia"])
        cena_brutto = Decimal(ed["cena"])

        uzyci_uczestnicy: set[str] = set()
        wygenerowane_dla_ed = 0

        # Udział B2B jest wyższy w szkoleniach stacjonarnych i online niż w e-learningu
        p_b2b = 0.42 if kod_formatu == "STACJ" else (0.35 if kod_formatu == "ONLINE" else 0.25)

        proby = 0
        while wygenerowane_dla_ed < cel_zapisow and proby < cel_zapisow * 6:
            proby += 1
            zostalo = cel_zapisow - wygenerowane_dla_ed
            czy_b2b = zostalo >= 2 and rng.random() < p_b2b

            if czy_b2b:
                klient = rng.choice(klienci_b2b)
                dostepni = [u for u in uczestnicy_klienta[klient["kod_klienta"]] if u not in uzyci_uczestnicy]
                if len(dostepni) < 2:
                    continue
                ile_miejsc = min(len(dostepni), zostalo, rng.randint(2, 8))
                wybrani = rng.sample(dostepni, ile_miejsc)
                typ_zam = "B2B"
                kanal = rng.choices(["opiekun B2B", "e-mail", "telefon"], weights=[0.78, 0.14, 0.08])[0]
            else:
                klient = rng.choice(klienci_b2c)
                ucz = uczestnicy_klienta[klient["kod_klienta"]][0]
                if ucz in uzyci_uczestnicy:
                    continue
                wybrani = [ucz]
                ile_miejsc = 1
                typ_zam = "B2C"
                kanal = rng.choices(["www", "e-mail", "telefon"], weights=[0.72, 0.18, 0.10])[0]

            # Data zamówienia / zapisu: 5–58 dni przed rozpoczęciem edycji, ale <= DATA_ODNIESIENIA
            # (bez sztucznego przycinania na 2024-01-02 – przedsprzedaż z XI–XII 2023 trafia naturalnie do 2023)
            dni_przed = rng.randint(5, 58)
            d_zam = d_start - timedelta(days=dni_przed)
            if d_zam > DATA_ODNIESIENIA:
                d_zam = DATA_ODNIESIENIA - timedelta(days=rng.randint(1, 25))
            d_zam = _clamp_date(d_zam, DATA_MIN_ZAPIS, min(d_start, DATA_ODNIESIENIA))

            czy_powracajacy_b2c = (
                typ_zam == "B2C"
                and wybrani[0] in pierwszy_zapis_ucz
                and pierwszy_zapis_ucz[wybrani[0]] < d_zam
            )

            kod_rabatu, kwota_rabatu = _wybierz_rabat(
                rng, typ_zam, klient["segment_klienta"], ile_miejsc, d_zam, cena_brutto, rabaty_info,
                czy_powracajacy_b2c=czy_powracajacy_b2c,
            )
            kwota_netto = _pln(cena_brutto - kwota_rabatu)

            zam_nr += 1
            kod_zam = f"ZAM-{zam_nr:06d}"

            # Czy zamówienie jest nieopłacone (głównie edycje planowane)
            zam_nieoplacone = (
                (status_edycji == "planowana" and rng.random() < 0.18)
                or (status_edycji == "odwolana" and rng.random() < 0.08)
            )

            zapisy_zam: list[dict[str, str]] = []
            for id_ucz in wybrani:
                uzyci_uczestnicy.add(id_ucz)
                if id_ucz not in pierwszy_zapis_ucz or d_zam < pierwszy_zapis_ucz[id_ucz]:
                    pierwszy_zapis_ucz[id_ucz] = d_zam

                zap_nr += 1
                kod_zap = f"ZAP-{zap_nr:06d}"

                # Data płatności zawsze >= data_zapisu i <= min(data_rozpoczecia, DATA_ODNIESIENIA)
                d_platn_date = _clamp_date(
                    d_zam + timedelta(days=rng.randint(0, 10)),
                    d_zam,
                    min(d_start, DATA_ODNIESIENIA),
                )
                czy_ukonczono = ""
                zwroty_zap: list[tuple[date, Decimal, str]] = []

                if status_edycji == "odwolana":
                    status_zapisu = "anulowany"
                    if zam_nieoplacone:
                        status_platnosci = "nieoplacona"
                        data_platnosci = ""
                    else:
                        status_platnosci = "zwrocona"
                        data_platnosci = d_platn_date.isoformat()
                        d_zwr = _clamp_date(
                            max(d_platn_date, d_start - timedelta(days=rng.randint(1, 7))),
                            d_platn_date,
                            DATA_ODNIESIENIA,
                        )
                        zwroty_zap.append((d_zwr, kwota_netto, "odwołanie edycji"))
                elif status_edycji == "planowana":
                    if zam_nieoplacone:
                        status_platnosci = "nieoplacona"
                        data_platnosci = ""
                        status_zapisu = "anulowany" if rng.random() < 0.10 else "potwierdzony"
                    else:
                        d_zwr_kand = d_platn_date + timedelta(days=rng.randint(1, 10))
                        if rng.random() < 0.04 and d_zwr_kand <= DATA_ODNIESIENIA:
                            status_zapisu = "anulowany"
                            status_platnosci = "zwrocona"
                            data_platnosci = d_platn_date.isoformat()
                            zwroty_zap.append((d_zwr_kand, kwota_netto, "rezygnacja uczestnika"))
                        else:
                            status_zapisu = "potwierdzony"
                            status_platnosci = "oplacona"
                            data_platnosci = d_platn_date.isoformat()
                else:  # zrealizowana
                    edycja_zakonczona = d_koniec <= DATA_ODNIESIENIA
                    los = rng.random()
                    if los < 0.055:
                        # Anulacja przed startem kursu + zwrot 80% lub 100%
                        status_zapisu = "anulowany"
                        status_platnosci = "zwrocona"
                        data_platnosci = d_platn_date.isoformat()
                        d_zwr = _clamp_date(
                            max(d_platn_date, d_start - timedelta(days=rng.randint(0, 6))),
                            d_platn_date,
                            DATA_ODNIESIENIA,
                        )
                        proc_zwr = Decimal("1.00") if rng.random() < 0.65 else Decimal("0.80")
                        zwroty_zap.append((d_zwr, _pln(kwota_netto * proc_zwr), "rezygnacja uczestnika"))
                    elif los < 0.080:
                        # Zapis potwierdzony; reklamacja jakości tylko jeśli data zwrotu <= DATA_ODNIESIENIA
                        status_zapisu = "potwierdzony"
                        data_platnosci = d_platn_date.isoformat()
                        if edycja_zakonczona:
                            p_uk = 0.78 if kod_formatu == "STACJ" else (0.72 if kod_formatu == "ONLINE" else 0.58)
                            czy_ukonczono = "true" if rng.random() < p_uk else "false"
                        d_zwr1 = max(d_platn_date, d_koniec + timedelta(days=rng.randint(2, 14)))
                        if d_zwr1 <= DATA_ODNIESIENIA:
                            status_platnosci = "zwrocona"
                            if rng.random() < 0.12 and kwota_netto >= Decimal("200.00"):
                                d_zwr2 = d_zwr1 + timedelta(days=rng.randint(2, 7))
                                if d_zwr2 <= DATA_ODNIESIENIA:
                                    # Dwa częściowe zwroty (testuje agregację liczba_zwrotow > 1 w core)
                                    cz1 = _pln(kwota_netto * Decimal("0.15"))
                                    cz2 = _pln(kwota_netto * Decimal("0.10"))
                                    zwroty_zap.append((d_zwr1, cz1, "reklamacja jakości"))
                                    zwroty_zap.append((d_zwr2, cz2, "korekta rozliczenia"))
                                else:
                                    proc_rek = Decimal(str(rng.choice(["0.20", "0.25", "0.30"])))
                                    zwroty_zap.append((d_zwr1, _pln(kwota_netto * proc_rek), "reklamacja jakości"))
                            else:
                                proc_rek = Decimal(str(rng.choice(["0.20", "0.25", "0.30"])))
                                zwroty_zap.append((d_zwr1, _pln(kwota_netto * proc_rek), "reklamacja jakości"))
                        else:
                            status_platnosci = "oplacona"
                    else:
                        status_zapisu = "potwierdzony"
                        status_platnosci = "oplacona"
                        data_platnosci = d_platn_date.isoformat()
                        if edycja_zakonczona:
                            p_uk = 0.86 if kod_formatu == "STACJ" else (0.78 if kod_formatu == "ONLINE" else 0.62)
                            czy_ukonczono = "true" if rng.random() < p_uk else "false"

                wiersz_zap = {
                    "kod_zapisu": kod_zap,
                    "kod_zamowienia": kod_zam,
                    "kod_edycji": kod_edycji,
                    "id_uczestnika_zrodlo": id_ucz,
                    "kod_klienta": klient["kod_klienta"],
                    "data_zapisu": d_zam.isoformat(),
                    "kwota_brutto": _fmt_pln(cena_brutto),
                    "kod_rabatu": kod_rabatu,
                    "kwota_rabatu": _fmt_pln(kwota_rabatu),
                    "kwota_netto": _fmt_pln(kwota_netto),
                    "status_platnosci": status_platnosci,
                    "data_platnosci": data_platnosci,
                    "status_zapisu": status_zapisu,
                    "czy_ukonczono": czy_ukonczono,
                }
                zapisy_zam.append(wiersz_zap)
                zapisy.append(wiersz_zap)

                for d_zwr, kw_zwr, powod in zwroty_zap:
                    zwr_nr += 1
                    zwroty.append({
                        "kod_zwrotu": f"ZWR-{zwr_nr:05d}",
                        "kod_zapisu": kod_zap,
                        "data_zwrotu": d_zwr.isoformat(),
                        "kwota_zwrotu": _fmt_pln(kw_zwr),
                        "powod_zwrotu": powod,
                    })

            # Wyznaczenie statusu zamówienia dokładnie wg reguły W10-status-zamow
            if all(z["status_zapisu"] == "anulowany" for z in zapisy_zam):
                status_zam = "anulowane"
            elif any(z["status_zapisu"] == "anulowany" for z in zapisy_zam):
                status_zam = "czesciowo_anulowane"
            elif any(z["status_platnosci"] == "nieoplacona" for z in zapisy_zam):
                status_zam = "nieoplacone"
            else:
                status_zam = "oplacone"

            zamowienia.append({
                "kod_zamowienia": kod_zam,
                "kod_klienta": klient["kod_klienta"],
                "typ_zamowienia": typ_zam,
                "data_zamowienia": d_zam.isoformat(),
                "kanal_sprzedazy": kanal,
                "liczba_miejsc": str(len(zapisy_zam)),
                "status_zamowienia": status_zam,
            })
            wygenerowane_dla_ed += len(zapisy_zam)

    if len(zapisy) < zapisy_min:
        raise ValueError(
            f"Wygenerowano tylko {len(zapisy)} zapisów przy wymaganym minimum {zapisy_min} "
            f"(edycje={len(edycje)}). Zwiększ --edycje lub zmniejsz --zapisy-min."
        )

    return zamowienia, zapisy, zwroty


def generuj_wszystko(
    katalog_wyjscia: Path = DOMYSLNE_WYJSCIE,
    seed: int = 42,
    liczba_edycji: int = 480,
    zapisy_min: int = 22000,
) -> dict[str, int]:
    """Generuje pliki CSV dla S1 (system_zapisow), S2 (crm) i S4 (harmonogramowanie).

    Zwraca słownik {sciezka_wzgledna: liczba_wierszy}.
    """
    if liczba_edycji < 300:
        raise ValueError("Wymagane minimum 300 edycji (kryterium akceptacji S01-07a).")
    if zapisy_min < 20000:
        raise ValueError("Wymagane minimum 20 000 zapisów (kryterium akceptacji S01-07a).")

    rng = random.Random(seed)
    kursy = _generuj_kursy()
    rabaty = _generuj_rabaty()
    hr_sale, hr_prowadzacy = _generuj_sale_i_prowadzacych()
    klienci, crm_b2b, uczestnicy, uczestnicy_klienta = _generuj_klientow_i_uczestnikow(rng)
    edycje, hr_przydzialy = _generuj_edycje_i_przydzialy(rng, kursy, liczba_edycji)
    zamowienia, zapisy, zwroty = _generuj_zamowienia_zapisy_zwroty(
        rng, edycje, klienci, uczestnicy_klienta, rabaty, zapisy_min
    )

    # Spójność chronologiczna pod SCD2: data_rejestracji klienta/uczestnika <= najwcześniejsza data zapisu
    min_zap_klienta: dict[str, str] = {}
    min_zap_ucz: dict[str, str] = {}
    for z in zapisy:
        kl = z["kod_klienta"]
        uc = z["id_uczestnika_zrodlo"]
        dz = z["data_zapisu"]
        if kl not in min_zap_klienta or dz < min_zap_klienta[kl]:
            min_zap_klienta[kl] = dz
        if uc not in min_zap_ucz or dz < min_zap_ucz[uc]:
            min_zap_ucz[uc] = dz

    crm_by_kl = {c["kod_klienta"]: c for c in crm_b2b}
    for kl in klienci:
        kod = kl["kod_klienta"]
        if kod in min_zap_klienta and kl["data_rejestracji"] > min_zap_klienta[kod]:
            kl["data_rejestracji"] = min_zap_klienta[kod]
            if kod in crm_by_kl:
                crm_by_kl[kod]["data_pozyskania"] = min_zap_klienta[kod]

    for uc in uczestnicy:
        idu = uc["id_uczestnika_zrodlo"]
        if idu in min_zap_ucz and uc["data_rejestracji"] > min_zap_ucz[idu]:
            uc["data_rejestracji"] = min_zap_ucz[idu]

    kat_s1 = katalog_wyjscia / "system_zapisow"
    kat_s2 = katalog_wyjscia / "crm"
    kat_s4 = katalog_wyjscia / "harmonogramowanie"

    dane_s1 = {
        "kursy.csv": kursy,
        "edycje.csv": edycje,
        "klienci.csv": klienci,
        "uczestnicy.csv": uczestnicy,
        "rabaty.csv": rabaty,
        "zamowienia.csv": zamowienia,
        "zapisy.csv": zapisy,
        "zwroty.csv": zwroty,
    }

    licznosci: dict[str, int] = {}
    for plik, (_, kolumny, _) in PLIKI.items():
        _zapisz_csv(kat_s1 / plik, kolumny, dane_s1[plik])
        licznosci[f"system_zapisow/{plik}"] = len(dane_s1[plik])

    _zapisz_csv(kat_s2 / "crm_klienci_b2b.csv", KOLUMNY_CRM_B2B, crm_b2b)
    licznosci["crm/crm_klienci_b2b.csv"] = len(crm_b2b)

    _zapisz_csv(kat_s4 / "hr_prowadzacy.csv", KOLUMNY_HR_PROWADZACY, hr_prowadzacy)
    licznosci["harmonogramowanie/hr_prowadzacy.csv"] = len(hr_prowadzacy)

    _zapisz_csv(kat_s4 / "hr_sale.csv", KOLUMNY_HR_SALE, hr_sale)
    licznosci["harmonogramowanie/hr_sale.csv"] = len(hr_sale)

    _zapisz_csv(kat_s4 / "hr_przydzialy.csv", KOLUMNY_HR_PRZYDZIALY, hr_przydzialy)
    licznosci["harmonogramowanie/hr_przydzialy.csv"] = len(hr_przydzialy)

    return licznosci


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--wyjscie",
        type=Path,
        default=DOMYSLNE_WYJSCIE,
        help=f"katalog bazowy na pliki wyjściowe (domyślnie {DOMYSLNE_WYJSCIE.relative_to(REPO_ROOT)})",
    )
    parser.add_argument("--seed", type=int, default=42, help="ziarno generatora dla odtwarzalności (domyślnie 42)")
    parser.add_argument("--edycje", type=int, default=480, help="liczba edycji do wygenerowania, min. 300 (domyślnie 480)")
    parser.add_argument("--zapisy-min", type=int, default=22000, help="minimalna liczba zapisów, min. 20000 (domyślnie 22000)")
    args = parser.parse_args()

    wyjscie = args.wyjscie.resolve()
    licznosci = generuj_wszystko(wyjscie, seed=args.seed, liczba_edycji=args.edycje, zapisy_min=args.zapisy_min)

    print(f"Wygenerowano dane syntetyczne (seed={args.seed}) w: {wyjscie}")
    for plik, liczba in licznosci.items():
        print(f"  {plik:<42} {liczba:>8} wierszy")
    return 0


if __name__ == "__main__":
    sys.exit(main())