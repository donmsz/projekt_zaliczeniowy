"""Kontrakt plików źródła nr 1 – system zapisów i sprzedaży (S01-08).

Jedno miejsce prawdy o nazwach plików, tabelach staging i kolejności kolumn.
Generator danych (S01-07a) musi zapisywać pliki CSV zgodnie z tym kontraktem
(opis: docs/architecture/kontrakt-system-zapisow.md).
"""
from __future__ import annotations

ZRODLO = "system_zapisow"

# plik CSV -> (tabela staging, kolumny w kolejności nagłówka, klucz biznesowy)
PLIKI: dict[str, tuple[str, list[str], str]] = {
    "kursy.csv": (
        "staging.sz_kursy",
        ["kod_kursu", "nazwa_kursu", "kategoria", "poziom_trudnosci", "opis",
         "cena_katalogowa", "czas_trwania_godz", "data_modyfikacji"],
        "kod_kursu",
    ),
    "edycje.csv": (
        "staging.sz_edycje",
        ["kod_edycji", "kod_kursu", "kod_formatu", "kod_lokalizacji", "data_rozpoczecia",
         "data_zakonczenia", "limit_miejsc", "cena", "status_edycji"],
        "kod_edycji",
    ),
    "klienci.csv": (
        "staging.sz_klienci",
        ["kod_klienta", "typ_klienta", "nazwa_firmy", "nip", "id_klienta_b2b",
         "segment_klienta", "miasto", "data_rejestracji"],
        "kod_klienta",
    ),
    "uczestnicy.csv": (
        "staging.sz_uczestnicy",
        ["id_uczestnika_zrodlo", "kod_klienta", "imie", "nazwisko", "email",
         "telefon", "data_rejestracji"],
        "id_uczestnika_zrodlo",
    ),
    "zapisy.csv": (
        "staging.sz_zapisy",
        ["kod_zapisu", "kod_edycji", "id_uczestnika_zrodlo", "kod_klienta", "data_zapisu",
         "kanal_sprzedazy", "kwota_brutto", "kod_rabatu", "kwota_rabatu", "kwota_netto",
         "status_platnosci", "data_platnosci", "status_zapisu", "kwota_zwrotu",
         "data_zwrotu", "czy_ukonczono"],
        "kod_zapisu",
    ),
}

# Kolumny kwotowe uzgadniane sumami plik <-> hurtownia (ADR-004: tolerancja <= 0,1 %; tu wymagamy 0)
KWOTY: dict[str, list[str]] = {
    "zapisy.csv": ["kwota_brutto", "kwota_rabatu", "kwota_netto", "kwota_zwrotu"],
    "edycje.csv": ["cena"],
}

# Dozwolone wartości słownikowe
FORMATY = ("STACJ", "ONLINE", "ELEARN")
STATUSY_EDYCJI = ("planowana", "zrealizowana", "odwolana")
TYPY_KLIENTA = ("B2B", "B2C")
STATUSY_ZAPISU = ("potwierdzony", "anulowany")
STATUSY_PLATNOSCI = ("oplacona", "nieoplacona", "zwrocona")
