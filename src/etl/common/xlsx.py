"""Minimalny czytnik plików Excel (.xlsx) oparty na bibliotece standardowej (NFR-05).

Zwraca wartości pierwszego arkusza jako teksty – tak samo, jak csv.reader zwraca wiersze CSV,
dzięki czemu dalsze przetwarzanie obu formatów jest wspólne. Formuły: odczytywana jest wartość
zapisana przez Excela. Daty Excel przechowuje jako liczby dni – zamienia je data_z_excela().
Nieobsługiwane: stary format .xls i pliki zabezpieczone hasłem (czytelny błąd XlsxError).
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class XlsxError(ValueError):
    """Plik nie jest poprawnym skoroszytem .xlsx."""


def _nr_kolumny(adres: str) -> int:
    nr = 0
    for znak in re.match(r"[A-Z]+", adres).group():
        nr = nr * 26 + ord(znak) - 64
    return nr - 1


def _liczba(tekst: str) -> str:
    """Zapis dziesiętny bez szumu zmiennoprzecinkowego (1234.1000000000001 -> 1234.1)."""
    wynik = format(round(Decimal(tekst), 8), "f")
    return wynik.rstrip("0").rstrip(".") if "." in wynik else wynik


def _tekst(element: ET.Element) -> str:
    # tylko m:t i m:r/m:t – bez podpowiedzi fonetycznych (m:rPh)
    return "".join(t.text or "" for t in element.findall("m:t", NS) + element.findall("m:r/m:t", NS))


def _wartosc(komorka: ET.Element, wspolne: list[str]) -> str:
    typ = komorka.get("t", "n")
    if typ == "inlineStr":
        el = komorka.find("m:is", NS)
        return _tekst(el) if el is not None else ""
    v = komorka.findtext("m:v", default="", namespaces=NS)
    if not v:
        return ""
    if typ == "s":
        return wspolne[int(v)]
    if typ == "n":
        return _liczba(v)
    return v  # str (wynik formuły), b, e (np. #DZIEL/0!) – błędy wychwyci weryfikacja


def czytaj_xlsx(sciezka: Path) -> list[list[str]]:
    """Wiersze pierwszego arkusza; całkowicie puste wiersze są pomijane, krótsze – dopełniane."""
    try:
        with zipfile.ZipFile(sciezka) as z:
            skoroszyt = ET.fromstring(z.read("xl/workbook.xml"))
            relacje = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
            cel = relacje[skoroszyt.find("m:sheets/m:sheet", NS).get(R_ID)]
            plik_arkusza = cel.lstrip("/") if cel.startswith("/") else posixpath.normpath(f"xl/{cel}")
            wspolne = []
            if "xl/sharedStrings.xml" in z.namelist():
                wspolne = [_tekst(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
            arkusz = ET.fromstring(z.read(plik_arkusza))

        wiersze: list[list[str]] = []
        for wiersz in arkusz.findall("m:sheetData/m:row", NS):
            wartosci: list[str] = []
            for komorka in wiersz.findall("m:c", NS):
                adres = komorka.get("r")
                nr = _nr_kolumny(adres) if adres else len(wartosci)
                wartosci += [""] * (nr - len(wartosci))   # puste komórki nie występują w XML
                wartosci.append(_wartosc(komorka, wspolne))
            if any(w.strip() for w in wartosci):
                wiersze.append(wartosci)
    except (zipfile.BadZipFile, KeyError, AttributeError, IndexError, ET.ParseError, ArithmeticError) as e:
        raise XlsxError(f"{sciezka.name}: nie można odczytać pliku .xlsx ({type(e).__name__}: {e})") from e

    szerokosc = max((len(w) for w in wiersze), default=0)
    return [w + [""] * (szerokosc - len(w)) for w in wiersze]


def data_z_excela(tekst: str) -> str:
    """Numer dnia Excela -> RRRR-MM-DD; inne teksty (np. '2026-01-15') bez zmian."""
    if re.fullmatch(r"\d{1,6}(\.\d+)?", tekst):
        try:
            return (date(1899, 12, 30) + timedelta(days=int(float(tekst)))).isoformat()
        except OverflowError:
            return tekst
    return tekst
