-- =====================================================================
-- EduPro Analytics | S01-08 | Staging: źródło nr 1 – system zapisów i sprzedaży
-- Prefiks sz_ = "system zapisów". Kolumny danych są typu text (kopia 1:1 pliku),
-- dzięki czemu błędne wartości nie przerywają ładowania, tylko są wychwytywane
-- przez weryfikację importu (meta.weryfikacja_importu) i czyszczenie (S01-13).
-- Kontrakt plików CSV: docs/architecture/kontrakt-system-zapisow.md
-- Ładowanie pełne: TRUNCATE + COPY w jednej transakcji (loader S01-08).
-- =====================================================================

-- Katalog kursów  (kursy.csv)
CREATE TABLE IF NOT EXISTS staging.sz_kursy (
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
CREATE TABLE IF NOT EXISTS staging.sz_edycje (
    kod_edycji           text,
    kod_kursu            text,
    kod_formatu          text,
    kod_lokalizacji      text,
    data_rozpoczecia     text,
    data_zakonczenia     text,
    limit_miejsc         text,
    cena                 text,
    status_edycji        text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

-- Klienci B2C / B2B  (klienci.csv)
CREATE TABLE IF NOT EXISTS staging.sz_klienci (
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
-- Dane te NIE przechodzą do core: tam trafia wyłącznie pseudonimizowany kod_uczestnika (S01-26).
CREATE TABLE IF NOT EXISTS staging.sz_uczestnicy (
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

-- Zapisy na edycje wraz z płatnością, rabatem i zwrotem  (zapisy.csv)
CREATE TABLE IF NOT EXISTS staging.sz_zapisy (
    kod_zapisu           text,
    kod_edycji           text,
    id_uczestnika_zrodlo text,
    kod_klienta          text,
    data_zapisu          text,
    kanal_sprzedazy      text,
    kwota_brutto         text,
    kod_rabatu           text,
    kwota_rabatu         text,
    kwota_netto          text,
    status_platnosci     text,
    data_platnosci       text,
    status_zapisu        text,
    kwota_zwrotu         text,
    data_zwrotu          text,
    czy_ukonczono        text,
    _id_ladowania        bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano          timestamptz DEFAULT now()
);

COMMENT ON TABLE staging.sz_kursy      IS 'Źródło 1 (system zapisów): katalog kursów – surowa kopia kursy.csv';
COMMENT ON TABLE staging.sz_edycje     IS 'Źródło 1 (system zapisów): edycje kursów – surowa kopia edycje.csv';
COMMENT ON TABLE staging.sz_klienci    IS 'Źródło 1 (system zapisów): klienci B2C/B2B – surowa kopia klienci.csv';
COMMENT ON TABLE staging.sz_uczestnicy IS 'Źródło 1 (system zapisów): uczestnicy – DANE OSOBOWE, tylko staging';
COMMENT ON TABLE staging.sz_zapisy     IS 'Źródło 1 (system zapisów): zapisy, płatności, rabaty, zwroty – surowa kopia zapisy.csv';
