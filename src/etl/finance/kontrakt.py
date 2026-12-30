"""Kontrakt pliku kosztów edycji – źródło S6, dane finansowe (S01-11).

Jedno miejsce prawdy o nazwie pliku, kolumnach i kategoriach kosztów.
Opis: docs/architecture/kontrakt-finanse.md. Plik zapisuje generator S01-07c.
"""
from __future__ import annotations

ZRODLO = "finanse"
WERSJA_KONTRAKTU = 1

PLIK = "fin_koszty_edycji"                 # .csv albo .xlsx (pierwszy arkusz)
TABELA = "staging.fin_koszty_edycji"
KLUCZ = "kod_kosztu_edycji"
KOLUMNY = ["kod_kosztu_edycji", "kod_edycji", "kod_kursu", "kod_formatu", "status_edycji", "data_ksiegowania",
           "koszt_trenerow", "koszt_sali_platformy", "koszt_materialow", "koszt_cateringu", "koszt_calkowity",
           "status_rozliczenia"]
KOLUMNY_DAT = ["data_ksiegowania"]
SKLADNIKI = ["koszt_trenerow", "koszt_sali_platformy", "koszt_materialow", "koszt_cateringu"]
KWOTY = SKLADNIKI + ["koszt_calkowity"]

STATUSY_ROZLICZENIA = ("rozliczony", "w_trakcie", "planowany", "odwolany")

# Kategoria kosztu w hurtowni (core/mart.fact_szkolenia) -> warunek i kolumna w staging.
# Źródło księguje salę i platformę w jednej kolumnie: dla szkoleń stacjonarnych jest to wynajem
# sali, dla online i e-learningu – licencja platformy (Zoom/Teams, LMS).
KATEGORIE: dict[str, tuple[str, str]] = {
    "koszt_trenerow": ("true", "koszt_trenerow"),
    "koszt_sal": ("trim(kod_formatu) = 'STACJ'", "koszt_sali_platformy"),
    "koszt_cateringu": ("true", "koszt_cateringu"),
    "koszt_materialow": ("true", "koszt_materialow"),
    "koszt_licencji": ("trim(kod_formatu) <> 'STACJ'", "koszt_sali_platformy"),
}
