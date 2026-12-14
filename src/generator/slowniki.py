"""Słowniki i dane referencyjne generatora EduPro Analytics (S01-07a).

Wszystkie dane są w pełni syntetyczne (RODO / ADR-004):
  * adresy e-mail wyłącznie w domenie @example.com,
  * numery telefonów z syntetycznej puli +48 500 ...,
  * nazwy firm i poprawne sumy kontrolne NIP wygenerowane fikcyjnie.
"""
from __future__ import annotations

import random

# Katalog 18 kursów (pierwsze 10 spójne z data/sample/system_zapisow/kursy.csv)
# (kod_kursu, nazwa_kursu, kategoria, poziom_trudnosci, cena_katalogowa, czas_trwania_godz, data_modyfikacji)
KURSY: list[tuple[str, str, str, str, str, int, str]] = [
    ("KRS-001", "Excel dla analityków", "Analiza danych", "podstawowy", "1490.00", 16, "2024-01-02"),
    ("KRS-002", "SQL w praktyce", "Analiza danych", "średniozaawansowany", "1890.00", 24, "2024-01-02"),
    ("KRS-003", "Power BI – raportowanie", "Business Intelligence", "średniozaawansowany", "2290.00", 24, "2024-01-02"),
    ("KRS-004", "Python dla analityków", "Programowanie", "podstawowy", "2490.00", 32, "2024-01-02"),
    ("KRS-005", "Zarządzanie projektami Agile", "Zarządzanie", "podstawowy", "1690.00", 16, "2024-01-02"),
    ("KRS-006", "Scrum Master – przygotowanie do certyfikacji", "Zarządzanie", "zaawansowany", "2790.00", 24, "2024-01-02"),
    ("KRS-007", "Komunikacja w zespole", "Kompetencje miękkie", "podstawowy", "990.00", 8, "2024-01-02"),
    ("KRS-008", "Machine Learning – wprowadzenie", "Programowanie", "zaawansowany", "3290.00", 40, "2024-01-02"),
    ("KRS-009", "RODO dla pracowników", "Prawo i compliance", "podstawowy", "690.00", 6, "2024-01-02"),
    ("KRS-010", "Negocjacje w sprzedaży", "Kompetencje miękkie", "średniozaawansowany", "1290.00", 12, "2024-01-02"),
    ("KRS-011", "Modelowanie hurtowni danych i SQL", "Business Intelligence", "zaawansowany", "2990.00", 32, "2024-01-02"),
    ("KRS-012", "DAX i modele semantyczne Power BI", "Business Intelligence", "zaawansowany", "2690.00", 24, "2024-01-02"),
    ("KRS-013", "Wizualizacja danych i storytelling", "Analiza danych", "średniozaawansowany", "1590.00", 16, "2024-01-02"),
    ("KRS-014", "Inżynieria danych w Pythonie (ETL)", "Programowanie", "średniozaawansowany", "2890.00", 32, "2024-01-02"),
    ("KRS-015", "Product Owner w praktyce", "Zarządzanie", "średniozaawansowany", "2190.00", 16, "2024-01-02"),
    ("KRS-016", "Bezpieczeństwo informacji i NIS2", "Prawo i compliance", "średniozaawansowany", "1490.00", 12, "2024-01-02"),
    ("KRS-017", "Docker i podstawy CI/CD dla zespołów danych", "Chmura i DevOps", "średniozaawansowany", "2590.00", 24, "2024-01-02"),
    ("KRS-018", "Analityka w chmurze – architektura rozwiązań", "Chmura i DevOps", "zaawansowany", "3490.00", 32, "2024-01-02"),
]

# Słownik kodów rabatowych (zgodny z kontraktem v2: rabaty.csv)
# (kod_rabatu, nazwa_rabatu, typ_rabatu, wartosc_rabatu, typ_klienta, data_od, data_do)
RABATY: list[tuple[str, str, str, str, str, str, str]] = [
    ("B2B-10", "Rabat umowny dla firm", "procentowy", "10.00", "B2B", "2024-01-01", ""),
    ("GRUPA-15", "Rabat grupowy od 5 osób", "procentowy", "15.00", "B2B", "2024-01-01", ""),
    ("KORPO-20", "Rabat partnerski dla korporacji", "procentowy", "20.00", "B2B", "2024-01-02", ""),
    ("PROMO-15", "Promocja sezonowa", "procentowy", "15.00", "B2C", "2024-01-01", "2026-12-31"),
    ("POWROT-200", "Rabat dla powracającego uczestnika", "kwotowy", "200.00", "B2C", "2024-01-01", ""),
    ("EARLY-100", "Rabat za wczesny zapis (Early Bird)", "kwotowy", "100.00", "wszyscy", "2024-01-01", ""),
]

# Fizyczne sale szkoleniowe (S4: hr_sale.csv oraz S1: edycje.kod_lokalizacji + miasto)
# (kod_lokalizacji, nazwa_sali, miasto, kraj, adres, pojemnosc, koszt_dnia)
SALE: list[tuple[str, str, str, str, str, int, str]] = [
    ("WAW-01", "Sala Kopernik", "Warszawa", "Polska", "ul. Prosta 20, 00-850 Warszawa", 20, "1450.00"),
    ("WAW-02", "Sala Skłodowska", "Warszawa", "Polska", "ul. Prosta 20, 00-850 Warszawa", 16, "1250.00"),
    ("KRK-01", "Sala Wawel", "Kraków", "Polska", "ul. Lubicz 23, 31-503 Kraków", 18, "1150.00"),
    ("KRK-02", "Sala Kazimierz", "Kraków", "Polska", "ul. Lubicz 23, 31-503 Kraków", 14, "980.00"),
    ("WRO-01", "Sala Odra", "Wrocław", "Polska", "ul. Powstańców Śląskich 9, 53-332 Wrocław", 18, "1100.00"),
    ("GDA-01", "Sala Bałtyk", "Gdańsk", "Polska", "al. Grunwaldzka 472, 80-309 Gdańsk", 16, "1050.00"),
    ("POZ-01", "Sala Warta", "Poznań", "Polska", "ul. Półwiejska 42, 61-888 Poznań", 16, "1000.00"),
    ("KAT-01", "Sala Silesia", "Katowice", "Polska", "ul. Chorzowska 50, 40-121 Katowice", 16, "950.00"),
]

# Prowadzący szkolenia (S4: hr_prowadzacy.csv -> core.dim_prowadzacy + Bridge_Edycja_Prowadzacy)
# (kod_prowadzacego, imie, nazwisko, specjalizacja, typ_umowy, stawka_godz, miasto, data_zatrudnienia)
PROWADZACY: list[tuple[str, str, str, str, str, str, str, str]] = [
    ("TRN-001", "Marek", "Kowalski", "Analiza danych", "B2B", "260.00", "Warszawa", "2021-03-01"),
    ("TRN-002", "Anna", "Nowakowska", "Analiza danych", "UoP", "220.00", "Kraków", "2022-01-15"),
    ("TRN-003", "Piotr", "Zieliński", "Analiza danych", "B2B", "250.00", "Wrocław", "2021-09-01"),
    ("TRN-004", "Katarzyna", "Wiśniewska", "Analiza danych", "B2B", "240.00", "Gdańsk", "2023-02-01"),
    ("TRN-005", "Tomasz", "Wójcik", "Business Intelligence", "B2B", "290.00", "Warszawa", "2020-06-01"),
    ("TRN-006", "Magdalena", "Kamińska", "Business Intelligence", "B2B", "280.00", "Kraków", "2021-11-01"),
    ("TRN-007", "Łukasz", "Lewandowski", "Business Intelligence", "UoP", "250.00", "Poznań", "2022-04-01"),
    ("TRN-008", "Karolina", "Dąbrowska", "Business Intelligence", "B2B", "270.00", "Warszawa", "2023-05-01"),
    ("TRN-009", "Michał", "Szymański-Trener", "Programowanie", "B2B", "310.00", "Warszawa", "2020-02-01"),
    ("TRN-010", "Agnieszka", "Kozłowska", "Programowanie", "B2B", "300.00", "Kraków", "2021-07-01"),
    ("TRN-011", "Jakub", "Jankowski", "Programowanie", "B2B", "320.00", "Wrocław", "2022-03-01"),
    ("TRN-012", "Paweł", "Mazur", "Programowanie", "UoP", "270.00", "Gdańsk", "2023-01-10"),
    ("TRN-013", "Joanna", "Krawczyk", "Zarządzanie", "B2B", "275.00", "Warszawa", "2021-05-01"),
    ("TRN-014", "Krzysztof", "Piotrowski", "Zarządzanie", "B2B", "290.00", "Kraków", "2020-10-01"),
    ("TRN-015", "Ewa", "Grabowska", "Zarządzanie", "UoP", "235.00", "Katowice", "2022-09-01"),
    ("TRN-016", "Marcin", "Pawłowski", "Zarządzanie", "B2B", "265.00", "Poznań", "2023-04-01"),
    ("TRN-017", "Monika", "Michalska", "Kompetencje miękkie", "B2B", "210.00", "Warszawa", "2021-02-01"),
    ("TRN-018", "Rafał", "Król", "Kompetencje miękkie", "B2B", "225.00", "Wrocław", "2022-06-01"),
    ("TRN-019", "Aleksandra", "Wieczorek", "Kompetencje miękkie", "UoP", "195.00", "Gdańsk", "2023-03-01"),
    ("TRN-020", "Dawid", "Jabłoński", "Kompetencje miękkie", "B2B", "215.00", "Kraków", "2023-08-01"),
    ("TRN-021", "Sylwia", "Wróbel", "Prawo i compliance", "B2B", "285.00", "Warszawa", "2020-11-01"),
    ("TRN-022", "Grzegorz", "Nowicki", "Prawo i compliance", "B2B", "275.00", "Kraków", "2022-02-01"),
    ("TRN-023", "Natalia", "Majewska", "Prawo i compliance", "UoP", "230.00", "Poznań", "2023-06-01"),
    ("TRN-024", "Bartosz", "Olszewski", "Chmura i DevOps", "B2B", "330.00", "Warszawa", "2021-08-01"),
    ("TRN-025", "Kamil", "Stępień", "Chmura i DevOps", "B2B", "320.00", "Wrocław", "2022-05-01"),
    ("TRN-026", "Dominika", "Malinowska", "Chmura i DevOps", "B2B", "310.00", "Katowice", "2023-07-01"),
]

MIASTA = [
    "Warszawa", "Kraków", "Wrocław", "Gdańsk", "Poznań",
    "Katowice", "Łódź", "Szczecin", "Lublin", "Bydgoszcz",
    "Białystok", "Rzeszów", "Gdynia", "Toruń",
]

IMIONA_Z = [
    "Anna", "Maria", "Katarzyna", "Małgorzata", "Agnieszka", "Barbara", "Ewa",
    "Krystyna", "Elżbieta", "Magdalena", "Joanna", "Aleksandra", "Monika",
    "Natalia", "Karolina", "Marta", "Beata", "Dorota", "Justyna", "Paulina",
    "Sylwia", "Dominika", "Patrycja", "Weronika", "Zuzanna",
]

IMIONA_M = [
    "Piotr", "Krzysztof", "Andrzej", "Tomasz", "Paweł", "Jan", "Michał",
    "Marcin", "Jakub", "Adam", "Marek", "Łukasz", "Grzegorz", "Mateusz",
    "Wojciech", "Mariusz", "Dariusz", "Zbigniew", "Rafał", "Robert",
    "Kamil", "Dawid", "Szymon", "Bartosz", "Maciej",
]

NAZWISKA = [
    "Nowak", "Kowalski", "Wiśniewski", "Wójcik", "Kowalczyk", "Kamiński",
    "Lewandowski", "Zieliński", "Szymański", "Woźniak", "Dąbrowski",
    "Kozłowski", "Jankowski", "Mazur", "Kwiatkowski", "Krawczyk", "Piotrowski",
    "Grabowski", "Zając", "Pawłowski", "Michalski", "Król", "Wieczorek",
    "Jabłoński", "Wróbel", "Nowakowski", "Majewski", "Olszewski", "Stępień",
    "Malinowski", "Jaworski", "Adamczyk", "Dudek", "Nowicki", "Pawlak",
    "Górski", "Witkowski", "Walczak", "Sikora", "Baran", "Rutkowski",
    "Michalak", "Szewczyk", "Ostrowski", "Tomaszewski", "Pietrzak", "Zalewski",
    "Wróblewski", "Marciniak", "Jasiński",
]

FIRMY_PREFIKSY = [
    "Alfa", "Beta", "Gamma", "Delta", "Nova", "Pro", "Nord", "Vistula",
    "Pol", "Euro", "Tech", "Data", "Cloud", "Smart", "Opti", "Prime",
    "Apex", "Core", "Next", "Quant", "Sigma", "Vector", "Meridian", "Vertex",
    "Baltic", "Silesia", "Mazovia", "Cracow", "Amber", "Solaris",
]

FIRMY_BRANZE_NAZWY = [
    ("Logistyka", "Logistyka i transport"),
    ("Software", "IT i oprogramowanie"),
    ("Finanse", "Finanse i ubezpieczenia"),
    ("Med", "Ochrona zdrowia"),
    ("Energy", "Energetyka"),
    ("Retail", "Handel detaliczny"),
    ("Industries", "Przemysł i produkcja"),
    ("Consulting", "Doradztwo biznesowe"),
    ("Telecom", "Telekomunikacja"),
    ("Pharma", "Farmacja"),
    ("Mobility", "Motoryzacja"),
    ("Bank", "Bankowość"),
]

FORMY_PRAWNE = ["sp. z o.o.", "S.A.", "sp. k.", "sp. z o.o. sp. k."]

OPIEKUNOWIE_B2B = [
    "Alicja Górska", "Bartłomiej Kaczmarek", "Celina Zawadzka",
    "Damian Bąk", "Emilia Sokołowska", "Filip Chmielewski",
]


def zenska_forma_nazwiska(nazwisko: str) -> str:
    """Konwertuje nazwisko męskie zakończone na -ski/-cki/-dzki na formę żeńską."""
    if nazwisko.endswith(("ski", "cki", "dzki")):
        return nazwisko[:-1] + "a"
    return nazwisko


def generuj_nip(rng: random.Random, uzyte: set[str]) -> str:
    """Generuje unikalny 10-cyfrowy polski NIP z poprawną cyfrą kontrolną."""
    wagi = (6, 5, 7, 2, 3, 4, 5, 6, 7)
    while True:
        cyfry = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(8)]
        suma = sum(c * w for c, w in zip(cyfry, wagi))
        kontrolna = suma % 11
        if kontrolna == 10:
            continue
        nip = "".join(str(c) for c in cyfry) + str(kontrolna)
        if nip not in uzyte:
            uzyte.add(nip)
            return nip