-- =====================================================================
-- EduPro Analytics | S01-09 | Zasilenie core z systemu zapisów i sprzedaży (staging.sz_* -> core)
--
-- Uruchamiane przez src/etl/sales/etl_sprzedaz.py w JEDNEJ transakcji, po pozytywnej
-- weryfikacji importu (W01–W10). Parametr sesji edupro.id_ladowania = numer ładowania.
--
-- Zasady:
--   * idempotencja – każdy krok to UPSERT po kluczu biznesowym (INSERT ... ON CONFLICT DO UPDATE),
--     więc ponowne uruchomienie na tych samych danych nie tworzy duplikatów i daje ten sam wynik;
--   * typowanie i proste czyszczenie: trim, puste -> NULL, tekst -> date / numeric / boolean
--     (pełne reguły czyszczenia i rejestr odrzuceń – S01-13);
--   * wymiary SCD2 (kurs, klient, lokalizacja) są tu aktualizowane jak SCD1 na wersji aktualnej –
--     wersjonowanie historii dodaje S01-15;
--   * RODO: z sz_uczestnicy do core trafia wyłącznie skrót SHA-256 identyfikatora źródłowego
--     (kod_uczestnika). Imię, nazwisko, e-mail i telefon zostają w staging. Docelowy schemat
--     pseudonimizacji (sól, wspólny ID między źródłami) – S01-26 i S01-12.
-- =====================================================================

-- 1. Kursy ------------------------------------------------------------------------------------
INSERT INTO core.dim_kurs (kod_kursu, nazwa_kursu, kategoria, poziom_trudnosci, opis, wazny_od)
SELECT trim(kod_kursu), trim(nazwa_kursu), trim(kategoria), trim(poziom_trudnosci),
       left(trim(opis), 500), coalesce(nullif(trim(data_modyfikacji), '')::date, date '1900-01-01')
FROM staging.sz_kursy
ON CONFLICT (kod_kursu) WHERE czy_aktualny DO UPDATE
   SET nazwa_kursu = EXCLUDED.nazwa_kursu, kategoria = EXCLUDED.kategoria,
       poziom_trudnosci = EXCLUDED.poziom_trudnosci, opis = EXCLUDED.opis;

-- 2. Lokalizacje (sale stacjonarne; rekord ONLINE jest w danych referencyjnych) ---------------
INSERT INTO core.dim_lokalizacja (kod_lokalizacji, miasto, kraj)
SELECT DISTINCT ON (trim(kod_lokalizacji)) trim(kod_lokalizacji), nullif(trim(miasto), ''), 'Polska'
FROM staging.sz_edycje
WHERE trim(kod_lokalizacji) <> 'ONLINE'
ORDER BY trim(kod_lokalizacji), nullif(trim(miasto), '') NULLS LAST
ON CONFLICT (kod_lokalizacji) WHERE czy_aktualny DO UPDATE
   SET miasto = coalesce(EXCLUDED.miasto, core.dim_lokalizacja.miasto), kraj = EXCLUDED.kraj;

-- 3. Edycje -----------------------------------------------------------------------------------
INSERT INTO core.dim_edycja (kod_edycji, status_edycji, limit_miejsc, data_rozpoczecia, data_zakonczenia)
SELECT trim(kod_edycji), trim(status_edycji), nullif(trim(limit_miejsc), '')::int,
       nullif(trim(data_rozpoczecia), '')::date, nullif(trim(data_zakonczenia), '')::date
FROM staging.sz_edycje
ON CONFLICT (kod_edycji) DO UPDATE
   SET status_edycji = EXCLUDED.status_edycji, limit_miejsc = EXCLUDED.limit_miejsc,
       data_rozpoczecia = EXCLUDED.data_rozpoczecia, data_zakonczenia = EXCLUDED.data_zakonczenia;

-- 4. Klienci (B2B i B2C) ----------------------------------------------------------------------
INSERT INTO core.dim_klient (kod_klienta, id_klienta_b2b, typ_klienta, segment_klienta, nazwa_firmy, miasto, wazny_od)
SELECT trim(kod_klienta), nullif(trim(id_klienta_b2b), ''), upper(trim(typ_klienta)),
       nullif(trim(segment_klienta), ''),
       CASE WHEN upper(trim(typ_klienta)) = 'B2B' THEN nullif(trim(nazwa_firmy), '') END,  -- B2C: brak (dane osobowe)
       nullif(trim(miasto), ''),
       coalesce(nullif(trim(data_rejestracji), '')::date, date '1900-01-01')
FROM staging.sz_klienci
ON CONFLICT (kod_klienta) WHERE czy_aktualny DO UPDATE
   SET id_klienta_b2b = EXCLUDED.id_klienta_b2b, typ_klienta = EXCLUDED.typ_klienta,
       segment_klienta = EXCLUDED.segment_klienta, nazwa_firmy = EXCLUDED.nazwa_firmy, miasto = EXCLUDED.miasto;

-- 5. Uczestnicy – tylko pseudonim ---------------------------------------------------------------
INSERT INTO core.dim_uczestnik (kod_uczestnika, typ_klienta)
SELECT encode(sha256(convert_to('edupro:' || trim(u.id_uczestnika_zrodlo), 'UTF8')), 'hex'),
       upper(trim(k.typ_klienta))
FROM staging.sz_uczestnicy u
LEFT JOIN staging.sz_klienci k ON trim(k.kod_klienta) = trim(u.kod_klienta)
ON CONFLICT (kod_uczestnika) DO UPDATE SET typ_klienta = EXCLUDED.typ_klienta;

-- 6. Rabaty -----------------------------------------------------------------------------------
INSERT INTO core.dim_rabat (kod_rabatu, nazwa_rabatu, typ_rabatu, wartosc_rabatu, typ_klienta, data_od, data_do)
SELECT trim(kod_rabatu), trim(nazwa_rabatu), lower(trim(typ_rabatu)), trim(wartosc_rabatu)::numeric,
       CASE WHEN lower(trim(typ_klienta)) = 'wszyscy' THEN 'wszyscy' ELSE upper(trim(typ_klienta)) END,
       nullif(trim(data_od), '')::date, nullif(trim(data_do), '')::date
FROM staging.sz_rabaty
ON CONFLICT (kod_rabatu) DO UPDATE
   SET nazwa_rabatu = EXCLUDED.nazwa_rabatu, typ_rabatu = EXCLUDED.typ_rabatu, wartosc_rabatu = EXCLUDED.wartosc_rabatu,
       typ_klienta = EXCLUDED.typ_klienta, data_od = EXCLUDED.data_od, data_do = EXCLUDED.data_do;

-- 7. Zamówienia (B2B / B2C) -------------------------------------------------------------------
INSERT INTO core.dim_zamowienie (kod_zamowienia, typ_zamowienia, data_zamowienia, kanal_sprzedazy, liczba_miejsc, status_zamowienia)
SELECT trim(kod_zamowienia), upper(trim(typ_zamowienia)), trim(data_zamowienia)::date,
       trim(kanal_sprzedazy), trim(liczba_miejsc)::int, lower(trim(status_zamowienia))
FROM staging.sz_zamowienia
ON CONFLICT (kod_zamowienia) DO UPDATE
   SET typ_zamowienia = EXCLUDED.typ_zamowienia, data_zamowienia = EXCLUDED.data_zamowienia,
       kanal_sprzedazy = EXCLUDED.kanal_sprzedazy, liczba_miejsc = EXCLUDED.liczba_miejsc,
       status_zamowienia = EXCLUDED.status_zamowienia;

-- 8. Fakt: zapisy -----------------------------------------------------------------------------
WITH zwroty AS (
    SELECT trim(kod_zapisu) AS kod_zapisu,
           sum(trim(kwota_zwrotu)::numeric)  AS kwota_zwrotu,
           count(*)                          AS liczba_zwrotow,
           max(trim(data_zwrotu)::date)      AS data_zwrotu
    FROM staging.sz_zwroty
    GROUP BY trim(kod_zapisu)
), zrodlo AS (
    SELECT trim(z.kod_zapisu)                                   AS kod_zapisu,
           e.id_edycji,
           to_char(trim(z.data_zapisu)::date, 'YYYYMMDD')::int  AS id_daty,
           k.id_kursu,
           u.id_uczestnika,
           kl.id_klienta,
           f.id_formatu,
           l.id_lokalizacji,
           zm.id_zamowienia,
           r.id_rabatu,
           to_char(nullif(trim(z.data_platnosci), '')::date, 'YYYYMMDD')::int AS id_daty_platnosci,
           to_char(zw.data_zwrotu, 'YYYYMMDD')::int             AS id_daty_zwrotu,
           trim(z.kwota_brutto)::numeric(12,2)                  AS kwota_brutto,
           coalesce(nullif(trim(z.kwota_rabatu), '')::numeric, 0)::numeric(12,2) AS kwota_rabatu,
           trim(z.kwota_netto)::numeric(12,2)                   AS kwota_netto,
           coalesce(zw.kwota_zwrotu, 0)::numeric(12,2)          AS kwota_zwrotu,
           coalesce(zw.liczba_zwrotow, 0)::int                  AS liczba_zwrotow,
           lower(trim(z.status_zapisu))                         AS status_zapisu,
           lower(trim(z.status_platnosci))                      AS status_platnosci,
           nullif(trim(z.data_platnosci), '') IS NOT NULL       AS czy_oplacony,
           lower(trim(z.status_zapisu)) = 'anulowany'           AS czy_anulowany,
           CASE lower(trim(z.czy_ukonczono)) WHEN 'true' THEN true WHEN 'false' THEN false END AS czy_ukonczono
    FROM staging.sz_zapisy z
    JOIN staging.sz_edycje se      ON trim(se.kod_edycji) = trim(z.kod_edycji)
    JOIN core.dim_edycja e         ON e.kod_edycji = trim(z.kod_edycji)
    JOIN core.dim_kurs k           ON k.kod_kursu = trim(se.kod_kursu) AND k.czy_aktualny
    JOIN core.dim_format f         ON f.kod_formatu = trim(se.kod_formatu)
    JOIN core.dim_lokalizacja l    ON l.kod_lokalizacji = trim(se.kod_lokalizacji) AND l.czy_aktualny
    JOIN core.dim_uczestnik u      ON u.kod_uczestnika = encode(sha256(convert_to('edupro:' || trim(z.id_uczestnika_zrodlo), 'UTF8')), 'hex')
    JOIN core.dim_klient kl        ON kl.kod_klienta = trim(z.kod_klienta) AND kl.czy_aktualny
    JOIN core.dim_zamowienie zm    ON zm.kod_zamowienia = trim(z.kod_zamowienia)
    JOIN core.dim_rabat r          ON r.kod_rabatu = coalesce(nullif(trim(z.kod_rabatu), ''), 'BRAK')
    LEFT JOIN zwroty zw            ON zw.kod_zapisu = trim(z.kod_zapisu)
)
INSERT INTO core.fact_zapisy (
    kod_zapisu, id_edycji, id_daty, id_kursu, id_uczestnika, id_klienta, id_formatu, id_lokalizacji,
    id_zamowienia, id_rabatu, id_daty_platnosci, id_daty_zwrotu,
    liczba_zapisow, kwota_brutto, kwota_rabatu, kwota_netto, kwota_zwrotu, liczba_zwrotow,
    status_zapisu, status_platnosci, czy_oplacony, czy_anulowany, czy_ukonczono,
    _id_ladowania, _zaktualizowano)
SELECT kod_zapisu, id_edycji, id_daty, id_kursu, id_uczestnika, id_klienta, id_formatu, id_lokalizacji,
       id_zamowienia, id_rabatu, id_daty_platnosci, id_daty_zwrotu,
       1, kwota_brutto, kwota_rabatu, kwota_netto, kwota_zwrotu, liczba_zwrotow,
       status_zapisu, status_platnosci, czy_oplacony, czy_anulowany, czy_ukonczono,
       current_setting('edupro.id_ladowania')::bigint, now()
FROM zrodlo
ON CONFLICT (kod_zapisu) DO UPDATE SET
    id_edycji = EXCLUDED.id_edycji, id_daty = EXCLUDED.id_daty, id_kursu = EXCLUDED.id_kursu,
    id_uczestnika = EXCLUDED.id_uczestnika, id_klienta = EXCLUDED.id_klienta, id_formatu = EXCLUDED.id_formatu,
    id_lokalizacji = EXCLUDED.id_lokalizacji, id_zamowienia = EXCLUDED.id_zamowienia, id_rabatu = EXCLUDED.id_rabatu,
    id_daty_platnosci = EXCLUDED.id_daty_platnosci, id_daty_zwrotu = EXCLUDED.id_daty_zwrotu,
    kwota_brutto = EXCLUDED.kwota_brutto, kwota_rabatu = EXCLUDED.kwota_rabatu, kwota_netto = EXCLUDED.kwota_netto,
    kwota_zwrotu = EXCLUDED.kwota_zwrotu, liczba_zwrotow = EXCLUDED.liczba_zwrotow,
    status_zapisu = EXCLUDED.status_zapisu, status_platnosci = EXCLUDED.status_platnosci,
    czy_oplacony = EXCLUDED.czy_oplacony, czy_anulowany = EXCLUDED.czy_anulowany, czy_ukonczono = EXCLUDED.czy_ukonczono,
    _id_ladowania = EXCLUDED._id_ladowania, _zaktualizowano = EXCLUDED._zaktualizowano;

-- 9. Fakt: szkolenia (edycje) -----------------------------------------------------------------
-- Koszty (S01-11), obecności i prowadzący (system harmonogramowania) dochodzą z innych źródeł,
-- dlatego przy aktualizacji te kolumny NIE są nadpisywane.
INSERT INTO core.fact_szkolenia (id_edycji, id_daty, id_kursu, id_formatu, id_lokalizacji,
                                 liczba_szkolen, liczba_uczestnikow, czas_trwania_godz)
SELECT e.id_edycji,
       to_char(trim(se.data_rozpoczecia)::date, 'YYYYMMDD')::int,
       k.id_kursu, f.id_formatu, l.id_lokalizacji, 1,
       (SELECT count(*) FROM staging.sz_zapisy z
         WHERE trim(z.kod_edycji) = trim(se.kod_edycji) AND lower(trim(z.status_zapisu)) = 'potwierdzony'),
       nullif(trim(sk.czas_trwania_godz), '')::numeric
FROM staging.sz_edycje se
JOIN core.dim_edycja e      ON e.kod_edycji = trim(se.kod_edycji)
JOIN staging.sz_kursy sk    ON trim(sk.kod_kursu) = trim(se.kod_kursu)
JOIN core.dim_kurs k        ON k.kod_kursu = trim(se.kod_kursu) AND k.czy_aktualny
JOIN core.dim_format f      ON f.kod_formatu = trim(se.kod_formatu)
JOIN core.dim_lokalizacja l ON l.kod_lokalizacji = trim(se.kod_lokalizacji) AND l.czy_aktualny
ON CONFLICT (id_edycji) DO UPDATE SET
    id_daty = EXCLUDED.id_daty, id_kursu = EXCLUDED.id_kursu, id_formatu = EXCLUDED.id_formatu,
    id_lokalizacji = EXCLUDED.id_lokalizacji, liczba_uczestnikow = EXCLUDED.liczba_uczestnikow,
    czas_trwania_godz = EXCLUDED.czas_trwania_godz;
