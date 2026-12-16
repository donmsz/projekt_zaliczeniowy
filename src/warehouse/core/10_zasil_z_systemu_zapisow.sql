-- =====================================================================
-- EduPro Analytics | S01-09, S01-15 | Zasilenie core z systemu zapisów i sprzedaży (staging.sz_* -> core)
--
-- Uruchamiane przez src/etl/sales/etl_sprzedaz.py w JEDNEJ transakcji, po pozytywnej
-- weryfikacji importu (W01–W10). Parametr sesji edupro.id_ladowania = numer ładowania.
--
-- Zasady:
--   * idempotencja – UPSERT po kluczu biznesowym lub wersjonowanie SCD2,
--     więc ponowne uruchomienie na tych samych danych nie tworzy duplikatów i daje ten sam wynik;
--   * staging = pełny stan źródła: rekordy nieobecne już w staging są usuwane z core lub zamykane (krok 10);
--   * typowanie i proste czyszczenie: trim, puste -> NULL, tekst -> date / numeric / boolean
--     (pełne reguły czyszczenia i rejestr odrzuceń – S01-13);
--   * S01-15: kurs jest wersjonowany jako SCD2; klient i lokalizacja pozostają SCD1
--     na wersji aktualnej (poza zakresem implementacji jednego wymiaru);
--   * RODO: z sz_uczestnicy do core trafia wyłącznie skrót SHA-256 identyfikatora źródłowego
--     (kod_uczestnika). Imię, nazwisko, e-mail i telefon zostają w staging. Docelowy schemat
--     pseudonimizacji (sól, wspólny ID między źródłami) – S01-26 i S01-12.
-- =====================================================================

-- 1. Kursy – SCD2 (S01-15) ---------------------------------------------------------------------
-- ETL wykonuje cały skrypt w jednej transakcji. Blokada serializuje zmiany wymiaru.
LOCK TABLE core.dim_kurs IN SHARE ROW EXCLUSIVE MODE;

-- Zamknij wyłącznie wersje, których monitorowane atrybuty uległy zmianie.
-- Jeżeli data źródłowa nie pozwala ustalić kolejnej wersji, użyj czasu ładowania.
-- Zmiany z datą wsteczną nie przebudowują już zapisanej historii.
UPDATE core.dim_kurs d
SET wazny_do = CASE
        WHEN nullif(trim(s.data_modyfikacji), '')::date > d.wazny_od
         AND nullif(trim(s.data_modyfikacji), '')::date <= CURRENT_DATE
        THEN nullif(trim(s.data_modyfikacji), '')::date::timestamp
        ELSE greatest(transaction_timestamp()::timestamp, d.wazny_od + interval '1 microsecond')
    END,
    czy_aktualny = false
FROM staging.sz_kursy s
WHERE d.kod_kursu = trim(s.kod_kursu) AND d.czy_aktualny
  AND ROW(d.nazwa_kursu, d.kategoria, d.poziom_trudnosci, d.opis)
      IS DISTINCT FROM ROW(trim(s.nazwa_kursu), trim(s.kategoria),
                           trim(s.poziom_trudnosci), left(trim(s.opis), 500));

-- Dodaj nowe kursy i kolejne wersje zmienionych lub przywróconych kursów.
-- Początek kolejnej wersji nie może poprzedzać końca ostatniej wersji.
INSERT INTO core.dim_kurs (kod_kursu, nazwa_kursu, kategoria, poziom_trudnosci,
                           opis, wazny_od, wazny_do, czy_aktualny)
SELECT trim(s.kod_kursu), trim(s.nazwa_kursu), trim(s.kategoria),
       trim(s.poziom_trudnosci), left(trim(s.opis), 500),
       greatest(least(coalesce(nullif(trim(s.data_modyfikacji), '')::date, date '1900-01-01'),
                      CURRENT_DATE)::timestamp, h.koniec),
       timestamp '9999-12-31', true
FROM staging.sz_kursy s
LEFT JOIN LATERAL (
    SELECT max(d.wazny_do) AS koniec
    FROM core.dim_kurs d
    WHERE d.kod_kursu = trim(s.kod_kursu) AND NOT d.czy_aktualny
) h ON true
WHERE NOT EXISTS (
    SELECT 1 FROM core.dim_kurs d
    WHERE d.kod_kursu = trim(s.kod_kursu) AND d.czy_aktualny
);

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
