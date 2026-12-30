-- =====================================================================
-- EduPro Analytics | S01-14 | Odświeżenie warstwy mart z core (pełne przeładowanie)
-- Uruchamiane przez src/etl/uruchom_przeplyw.py w JEDNEJ transakcji: albo cały mart
-- jest spójny z core, albo (przy błędzie) zostaje poprzednia wersja. TRUNCATE + INSERT
-- daje idempotencję – ponowne uruchomienie odtwarza identyczną zawartość.
-- =====================================================================

TRUNCATE mart.fact_zapisy, mart.fact_szkolenia, mart.dim_data, mart.dim_kurs, mart.dim_format,
         mart.dim_lokalizacja, mart.dim_edycja, mart.dim_klient, mart.dim_uczestnik,
         mart.dim_zamowienie, mart.dim_rabat;

-- Wymiary --------------------------------------------------------------------------------------
INSERT INTO mart.dim_data
SELECT id_daty, data, rok, kwartal, rok || '-Q' || kwartal, miesiac, nazwa_miesiaca,
       to_char(data, 'YYYY-MM'), dzien, dzien_tygodnia, czy_weekend
FROM core.dim_data;

INSERT INTO mart.dim_kurs
SELECT id_kursu, kod_kursu, nazwa_kursu, kategoria, poziom_trudnosci, czy_aktualny
FROM core.dim_kurs;

INSERT INTO mart.dim_format
SELECT id_formatu, kod_formatu, nazwa_formatu FROM core.dim_format;

INSERT INTO mart.dim_lokalizacja
SELECT id_lokalizacji, kod_lokalizacji, miasto, czy_aktualny FROM core.dim_lokalizacja;

INSERT INTO mart.dim_edycja
SELECT id_edycji, kod_edycji,
       CASE status_edycji WHEN 'planowana' THEN 'Planowana' WHEN 'zrealizowana' THEN 'Zrealizowana'
                          WHEN 'odwolana' THEN 'Odwołana' ELSE status_edycji END,
       limit_miejsc, data_rozpoczecia, data_zakonczenia, to_char(data_rozpoczecia, 'YYYY-MM')
FROM core.dim_edycja;

INSERT INTO mart.dim_klient
SELECT id_klienta, kod_klienta, typ_klienta, segment_klienta,
       CASE WHEN typ_klienta = 'B2B' THEN coalesce(nazwa_firmy, kod_klienta) ELSE 'Klient indywidualny' END,
       miasto, czy_aktualny
FROM core.dim_klient;

INSERT INTO mart.dim_uczestnik
SELECT id_uczestnika, kod_uczestnika, typ_klienta FROM core.dim_uczestnik;

INSERT INTO mart.dim_zamowienie
SELECT id_zamowienia, kod_zamowienia, typ_zamowienia, kanal_sprzedazy, liczba_miejsc,
       CASE WHEN liczba_miejsc > 1 THEN 'Grupowe' ELSE 'Jednoosobowe' END,
       CASE status_zamowienia WHEN 'oplacone' THEN 'Opłacone' WHEN 'nieoplacone' THEN 'Nieopłacone'
                              WHEN 'anulowane' THEN 'Anulowane' WHEN 'czesciowo_anulowane' THEN 'Częściowo anulowane'
                              ELSE status_zamowienia END
FROM core.dim_zamowienie;

INSERT INTO mart.dim_rabat
SELECT id_rabatu, kod_rabatu, nazwa_rabatu, typ_rabatu, wartosc_rabatu, typ_klienta FROM core.dim_rabat;

-- Fakty ----------------------------------------------------------------------------------------
INSERT INTO mart.fact_zapisy
SELECT f.id_zapisu, f.kod_zapisu, f.id_daty, f.id_daty_platnosci, f.id_edycji, f.id_kursu, f.id_formatu,
       f.id_lokalizacji, f.id_klienta, f.id_uczestnika, f.id_zamowienia,
       coalesce(f.id_rabatu, (SELECT id_rabatu FROM core.dim_rabat WHERE kod_rabatu = 'BRAK')),
       f.liczba_zapisow, f.kwota_brutto, f.kwota_rabatu, f.kwota_netto, f.kwota_zwrotu,
       CASE WHEN f.czy_oplacony THEN f.kwota_netto - f.kwota_zwrotu ELSE 0 END,
       coalesce(f.czy_oplacony, false), coalesce(f.czy_anulowany, false), f.czy_ukonczono,
       CASE WHEN f.czy_anulowany AND f.czy_oplacony     THEN 'Anulowany – zwrot'
            WHEN f.czy_anulowany                        THEN 'Anulowany przed wpłatą'
            WHEN f.czy_oplacony AND f.kwota_zwrotu > 0  THEN 'Opłacony – częściowy zwrot'
            WHEN f.czy_oplacony                         THEN 'Opłacony'
            ELSE 'Oczekuje na płatność' END
FROM core.fact_zapisy f;

INSERT INTO mart.fact_szkolenia (
    id_edycji, id_daty, id_kursu, id_formatu, id_lokalizacji, id_prowadzacego, liczba_szkolen, limit_miejsc,
    liczba_zapisow, liczba_uczestnikow, liczba_anulowanych, liczba_ukonczen, liczba_obecnych, czas_trwania_godz,
    przychod_netto, koszt_szkolenia, czy_odwolana, czy_zrealizowana,
    koszt_trenerow, koszt_sal, koszt_cateringu, koszt_materialow, koszt_licencji, status_kosztow)
SELECT s.id_edycji, s.id_daty, s.id_kursu, s.id_formatu, s.id_lokalizacji, s.id_prowadzacego, s.liczba_szkolen,
       e.limit_miejsc,
       coalesce(z.liczba_zapisow, 0), coalesce(z.liczba_uczestnikow, 0), coalesce(z.liczba_anulowanych, 0),
       coalesce(z.liczba_ukonczen, 0), s.liczba_obecnych, s.czas_trwania_godz,
       coalesce(z.przychod_netto, 0), s.koszt_szkolenia,
       e.status_edycji = 'odwolana', e.status_edycji = 'zrealizowana',
       s.koszt_trenerow, s.koszt_sal, s.koszt_cateringu, s.koszt_materialow, s.koszt_licencji,
       CASE s.status_kosztow WHEN 'rozliczony' THEN 'Rozliczony' WHEN 'w_trakcie' THEN 'W trakcie'
                             WHEN 'planowany' THEN 'Planowany' WHEN 'odwolany' THEN 'Odwołany' END
FROM core.fact_szkolenia s
JOIN core.dim_edycja e USING (id_edycji)
LEFT JOIN (
    SELECT id_edycji,
           count(*)                                   AS liczba_zapisow,
           count(*) FILTER (WHERE NOT czy_anulowany)  AS liczba_uczestnikow,
           count(*) FILTER (WHERE czy_anulowany)      AS liczba_anulowanych,
           count(*) FILTER (WHERE czy_ukonczono)      AS liczba_ukonczen,
           sum(przychod_netto)                        AS przychod_netto
    FROM mart.fact_zapisy GROUP BY id_edycji
) z USING (id_edycji);

ANALYZE mart.fact_zapisy, mart.fact_szkolenia;
