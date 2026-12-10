"""Kontrakt plików źródła nr 1 – system zapisów i sprzedaży (wersja 2, S01-09).

Jedno miejsce prawdy o nazwach plików, tabelach staging i kolejności kolumn.
Generator danych (S01-07a) musi zapisywać pliki CSV zgodnie z tym kontraktem
(opis i historia zmian: docs/architecture/kontrakt-system-zapisow.md).

Wersja 2 (S01-09) w stosunku do wersji 1 (S01-08):
  + zamowienia.csv, rabaty.csv, zwroty.csv
  + edycje.miasto, zapisy.kod_zamowienia
  - zapisy.kanal_sprzedazy  (przeniesione do zamowienia.csv)
  - zapisy.kwota_zwrotu, zapisy.data_zwrotu  (przeniesione do zwroty.csv)
"""
from __future__ import annotations

ZRODLO = "system_zapisow"
WERSJA_KONTRAKTU = 2

# plik CSV -> (tabela staging, kolumny w kolejności nagłówka, klucz biznesowy)
# Kolejność słownika = kolejność ładowania (najpierw słowniki, potem transakcje).
PLIKI: dict[str, tuple[str, list[str], str]] = {
    "kursy.csv": (
        "staging.sz_kursy",
        ["kod_kursu", "nazwa_kursu", "kategoria", "poziom_trudnosci", "opis",
         "cena_katalogowa", "czas_trwania_godz", "data_modyfikacji"],
        "kod_kursu",
    ),
    "edycje.csv": (
        "staging.sz_edycje",
        ["kod_edycji", "kod_kursu", "kod_formatu", "kod_lokalizacji", "miasto", "data_rozpoczecia",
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
    "rabaty.csv": (
        "staging.sz_rabaty",
        ["kod_rabatu", "nazwa_rabatu", "typ_rabatu", "wartosc_rabatu", "typ_klienta",
         "data_od", "data_do"],
        "kod_rabatu",
    ),
    "zamowienia.csv": (
        "staging.sz_zamowienia",
        ["kod_zamowienia", "kod_klienta", "typ_zamowienia", "data_zamowienia",
         "kanal_sprzedazy", "liczba_miejsc", "status_zamowienia"],
        "kod_zamowienia",
    ),
    "zapisy.csv": (
        "staging.sz_zapisy",
        ["kod_zapisu", "kod_zamowienia", "kod_edycji", "id_uczestnika_zrodlo", "kod_klienta",
         "data_zapisu", "kwota_brutto", "kod_rabatu", "kwota_rabatu", "kwota_netto",
         "status_platnosci", "data_platnosci", "status_zapisu", "czy_ukonczono"],
        "kod_zapisu",
    ),
    "zwroty.csv": (
        "staging.sz_zwroty",
        ["kod_zwrotu", "kod_zapisu", "data_zwrotu", "kwota_zwrotu", "powod_zwrotu"],
        "kod_zwrotu",
    ),
}

# Kolumny kwotowe uzgadniane sumami plik <-> hurtownia (ADR-004: tolerancja <= 0,1 %; tu wymagamy 0)
KWOTY: dict[str, list[str]] = {
    "zapisy.csv": ["kwota_brutto", "kwota_rabatu", "kwota_netto"],
    "zwroty.csv": ["kwota_zwrotu"],
    "edycje.csv": ["cena"],
}

# Dozwolone wartości słownikowe
FORMATY = ("STACJ", "ONLINE", "ELEARN")
STATUSY_EDYCJI = ("planowana", "zrealizowana", "odwolana")
TYPY_KLIENTA = ("B2B", "B2C")
STATUSY_ZAPISU = ("potwierdzony", "anulowany")
STATUSY_PLATNOSCI = ("oplacona", "nieoplacona", "zwrocona")
STATUSY_ZAMOWIENIA = ("oplacone", "nieoplacone", "anulowane", "czesciowo_anulowane")
TYPY_RABATU = ("procentowy", "kwotowy")
TYPY_KLIENTA_RABATU = ("B2B", "B2C", "wszyscy")
