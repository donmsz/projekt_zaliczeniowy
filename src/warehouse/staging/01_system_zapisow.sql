-- =====================================================================
-- EduPro Analytics | S01-08, S01-09 | Staging: źródło nr 1 – system zapisów i sprzedaży
-- Prefiks sz_ = "system zapisów". Kolumny danych są typu text (kopia 1:1 pliku),
-- dzięki czemu błędne wartości nie przerywają ładowania, tylko są wychwytywane
-- przez weryfikację importu (meta.weryfikacja_importu) i czyszczenie (S01-13).
-- Kontrakt plików CSV (wersja 2): docs/architecture/kontrakt-system-zapisow.md
--
-- Staging nie przechowuje historii (każde ładowanie to TRUNCATE + COPY), dlatego
-- tabele są tu ODTWARZANE (DROP + CREATE). Dzięki temu zmiana kontraktu nie wymaga
-- ręcznej migracji – wystarczy ponownie uruchomić utworz_struktury.py.
-- =====================================================================

DROP TABLE IF EXISTS staging.sz_kursy, staging.sz_edycje, staging.sz_klienci, staging.sz_uczestnicy,
                     staging.sz_rabaty, staging.sz_zamowienia, staging.sz_zapisy, staging.sz_zwroty;

-- Katalog kursów  (kursy.csv)
CREATE TABLE staging.sz_kursy (
    kod_kursu            text,
    nazwa_kursu          text,
    kategoria            text,
    poziom_trudnosci     text,
    opis                 text,
    cena_katalogowa      text,
    czas_trwania_godz    text,
    data_modyfikacji     text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Edycje (terminy) kursów  (edycje.csv)
CREATE TABLE staging.sz_edycje (
    kod_edycji           text,
    kod_kursu            text,
    kod_formatu          text,
    kod_lokalizacji      text,
    miasto               text,
    data_rozpoczecia     text,
    data_zakonczenia     text,
    limit_miejsc         text,
    cena                 text,
    status_edycji        text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Klienci B2C / B2B  (klienci.csv)
CREATE TABLE staging.sz_klienci (
    kod_klienta          text,
    typ_klienta          text,
    nazwa_firmy          text,
    nip                  text,
    id_klienta_b2b       text,
    segment_klienta      text,
    miasto               text,
    data_rejestracji     text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Uczestnicy szkoleń – zawiera dane osobowe (RODO, NFR-03).
-- Dane te NIE przechodzą do core: tam trafia wyłącznie pseudonimizowany kod_uczestnika.
CREATE TABLE staging.sz_uczestnicy (
    id_uczestnika_zrodlo text,
    kod_klienta          text,
    imie                 text,
    nazwisko             text,
    email                text,
    telefon              text,
    data_rejestracji     text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Słownik kodów rabatowych  (rabaty.csv) – S01-09
CREATE TABLE staging.sz_rabaty (
    kod_rabatu           text,
    nazwa_rabatu         text,
    typ_rabatu           text,
    wartosc_rabatu       text,
    typ_klienta          text,
    data_od              text,
    data_do              text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Zamówienia B2B (wieloosobowe) i B2C  (zamowienia.csv) – S01-09
CREATE TABLE staging.sz_zamowienia (
    kod_zamowienia       text,
    kod_klienta          text,
    typ_zamowienia       text,
    data_zamowienia      text,
    kanal_sprzedazy      text,
    liczba_miejsc        text,
    status_zamowienia    text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Zapisy na edycje wraz z płatnością i rabatem  (zapisy.csv)
CREATE TABLE staging.sz_zapisy (
    kod_zapisu           text,
    kod_zamowienia       text,
    kod_edycji           text,
    id_uczestnika_zrodlo text,
    kod_klienta          text,
    data_zapisu          text,
    kwota_brutto         text,
    kod_rabatu           text,
    kwota_rabatu         text,
    kwota_netto          text,
    status_platnosci     text,
    data_platnosci       text,
    status_zapisu        text,
    czy_ukonczono        text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Zwroty (pełne i częściowe) do zapisów  (zwroty.csv) – S01-09
CREATE TABLE staging.sz_zwroty (
    kod_zwrotu           text,
    kod_zapisu           text,
    data_zwrotu          text,
    kwota_zwrotu         text,
    powod_zwrotu         text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

COMMENT ON TABLE staging.sz_kursy       IS 'Źródło 1 (system zapisów): katalog kursów – surowa kopia kursy.csv';
COMMENT ON TABLE staging.sz_edycje      IS 'Źródło 1 (system zapisów): edycje kursów – surowa kopia edycje.csv';
COMMENT ON TABLE staging.sz_klienci     IS 'Źródło 1 (system zapisów): klienci B2C/B2B – surowa kopia klienci.csv';
COMMENT ON TABLE staging.sz_uczestnicy  IS 'Źródło 1 (system zapisów): uczestnicy – DANE OSOBOWE, tylko staging';
COMMENT ON TABLE staging.sz_rabaty      IS 'Źródło 1 (system zapisów): słownik rabatów – surowa kopia rabaty.csv';
COMMENT ON TABLE staging.sz_zamowienia  IS 'Źródło 1 (system zapisów): zamówienia B2B/B2C – surowa kopia zamowienia.csv';
COMMENT ON TABLE staging.sz_zapisy      IS 'Źródło 1 (system zapisów): zapisy, płatności, rabaty – surowa kopia zapisy.csv';
COMMENT ON TABLE staging.sz_zwroty      IS 'Źródło 1 (system zapisów): zwroty – surowa kopia zwroty.csv';
