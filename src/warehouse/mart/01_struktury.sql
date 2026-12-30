-- =====================================================================
-- EduPro Analytics | S01-14 | Mart: tabele faktów i wymiarów dla Power BI (schemat gwiazdy)
--
-- Warstwa mart to analityczna kopia core w kształcie gotowym do raportowania:
--   * tylko dane pseudonimizowane (bez kolumn technicznych SCD i audytu ładowań),
--   * czytelne etykiety po polsku (status, format, typ klienta) zamiast kodów,
--   * miary pomocnicze policzone raz w SQL (np. przychod_netto), aby DAX był prosty,
--   * fizyczne TABELE (a nie widoki / widoki zmaterializowane) – Power BI importuje je
--     bez ograniczeń konektora PostgreSQL; zawartość odświeża 20_odswiez_mart.sql.
-- Relacje definiuje model semantyczny Power BI (ADR-003), dlatego tabele nie mają FK;
-- spójność kluczy sprawdza weryfikacja przepływu (reguły P06).
-- Wymiary zawierają WSZYSTKIE wersje rekordów z core (kolumna czy_aktualny), więc klucze
-- faktów wskazujące historyczną wersję SCD2 (S01-15) zawsze znajdą swój wiersz.
-- =====================================================================

CREATE TABLE IF NOT EXISTS mart.dim_data (
    id_daty          integer      PRIMARY KEY,
    data             date         NOT NULL,
    rok              smallint     NOT NULL,
    kwartal          smallint     NOT NULL,
    rok_kwartal      varchar(7)   NOT NULL,       -- np. 2026-Q1
    miesiac          smallint     NOT NULL,
    nazwa_miesiaca   varchar(20)  NOT NULL,
    rok_miesiac      varchar(7)   NOT NULL,       -- np. 2026-01 (sortowalne)
    dzien            smallint     NOT NULL,
    dzien_tygodnia   smallint     NOT NULL,
    czy_weekend      boolean      NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_kurs (
    id_kursu          integer      PRIMARY KEY,
    kod_kursu         varchar(50)  NOT NULL,
    nazwa_kursu       varchar(150),
    kategoria         varchar(100),
    poziom_trudnosci  varchar(50),
    czy_aktualny      boolean      NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_format (
    id_formatu     integer      PRIMARY KEY,
    kod_formatu    varchar(50)  NOT NULL,
    nazwa_formatu  varchar(50)
);

CREATE TABLE IF NOT EXISTS mart.dim_lokalizacja (
    id_lokalizacji   integer      PRIMARY KEY,
    kod_lokalizacji  varchar(50)  NOT NULL,
    miasto           varchar(100),
    czy_aktualny     boolean      NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_edycja (
    id_edycji          integer      PRIMARY KEY,
    kod_edycji         varchar(50)  NOT NULL,
    status_edycji      varchar(30)  NOT NULL,     -- Planowana / Zrealizowana / Odwołana
    limit_miejsc       integer,
    data_rozpoczecia   date,
    data_zakonczenia   date,
    rok_miesiac_startu varchar(7)
);

CREATE TABLE IF NOT EXISTS mart.dim_klient (
    id_klienta       integer      PRIMARY KEY,
    kod_klienta      varchar(50)  NOT NULL,
    typ_klienta      varchar(3),                  -- B2B / B2C
    segment_klienta  varchar(100),
    nazwa_klienta    varchar(200),                -- nazwa firmy (B2B) albo „Klient indywidualny”
    miasto           varchar(100),
    czy_aktualny     boolean      NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_uczestnik (
    id_uczestnika   integer      PRIMARY KEY,
    kod_uczestnika  varchar(128) NOT NULL,        -- pseudonim
    typ_klienta     varchar(3)
);

CREATE TABLE IF NOT EXISTS mart.dim_zamowienie (
    id_zamowienia      integer      PRIMARY KEY,
    kod_zamowienia     varchar(50)  NOT NULL,
    typ_zamowienia     varchar(3)   NOT NULL,     -- B2B / B2C
    kanal_sprzedazy    varchar(50)  NOT NULL,
    liczba_miejsc      integer      NOT NULL,
    rodzaj_zamowienia  varchar(20)  NOT NULL,     -- Jednoosobowe / Grupowe
    status_zamowienia  varchar(30)  NOT NULL      -- Opłacone / Nieopłacone / Anulowane / Częściowo anulowane
);

CREATE TABLE IF NOT EXISTS mart.dim_rabat (
    id_rabatu       integer       PRIMARY KEY,
    kod_rabatu      varchar(50)   NOT NULL,
    nazwa_rabatu    varchar(150)  NOT NULL,
    typ_rabatu      varchar(20)   NOT NULL,
    wartosc_rabatu  numeric(10,2) NOT NULL,
    dla_klienta     varchar(10)   NOT NULL
);

-- Fakt: zapis uczestnika na edycję (ziarno: 1 zapis)
CREATE TABLE IF NOT EXISTS mart.fact_zapisy (
    id_zapisu           integer        PRIMARY KEY,
    kod_zapisu          varchar(50)    NOT NULL,
    id_daty             integer        NOT NULL,   -- data zapisu
    id_daty_platnosci   integer,
    id_edycji           integer        NOT NULL,
    id_kursu            integer        NOT NULL,
    id_formatu          integer        NOT NULL,
    id_lokalizacji      integer        NOT NULL,
    id_klienta          integer        NOT NULL,
    id_uczestnika       integer        NOT NULL,
    id_zamowienia       integer        NOT NULL,
    id_rabatu           integer        NOT NULL,
    liczba_zapisow      integer        NOT NULL,
    kwota_brutto        numeric(12,2)  NOT NULL,
    kwota_rabatu        numeric(12,2)  NOT NULL,
    kwota_netto         numeric(12,2)  NOT NULL,
    kwota_zwrotu        numeric(12,2)  NOT NULL,
    przychod_netto      numeric(12,2)  NOT NULL,   -- wpłacone netto po zwrotach; 0 gdy brak wpłaty
    czy_oplacony        boolean        NOT NULL,
    czy_anulowany       boolean        NOT NULL,
    czy_ukonczono       boolean,
    status_rozliczenia  varchar(30)    NOT NULL    -- Opłacony / Oczekuje na płatność / Anulowany przed wpłatą / Anulowany – zwrot / Opłacony – częściowy zwrot
);

-- Fakt: edycja kursu (ziarno: 1 edycja, niezależnie od statusu)
CREATE TABLE IF NOT EXISTS mart.fact_szkolenia (
    id_edycji             integer        PRIMARY KEY,
    id_daty               integer        NOT NULL,   -- data rozpoczęcia
    id_kursu              integer        NOT NULL,
    id_formatu            integer        NOT NULL,
    id_lokalizacji        integer        NOT NULL,
    id_prowadzacego       integer,
    liczba_szkolen        integer        NOT NULL,
    limit_miejsc          integer,
    liczba_zapisow        integer        NOT NULL,   -- wszystkie zapisy (także anulowane)
    liczba_uczestnikow    integer        NOT NULL,   -- zapisy potwierdzone
    liczba_anulowanych    integer        NOT NULL,
    liczba_ukonczen       integer        NOT NULL,
    liczba_obecnych       integer,
    czas_trwania_godz     numeric(8,2),
    przychod_netto        numeric(12,2)  NOT NULL,   -- suma przychod_netto zapisów edycji
    koszt_szkolenia       numeric(12,2),             -- S01-11 (dane finansowe)
    czy_odwolana          boolean        NOT NULL,
    czy_zrealizowana      boolean        NOT NULL
);

-- S01-11: koszty edycji w podziale na kategorie (NULL = brak danych finansowych)
ALTER TABLE mart.fact_szkolenia
    ADD COLUMN IF NOT EXISTS koszt_trenerow    numeric(12,2),
    ADD COLUMN IF NOT EXISTS koszt_sal         numeric(12,2),
    ADD COLUMN IF NOT EXISTS koszt_cateringu   numeric(12,2),
    ADD COLUMN IF NOT EXISTS koszt_materialow  numeric(12,2),
    ADD COLUMN IF NOT EXISTS koszt_licencji    numeric(12,2),
    ADD COLUMN IF NOT EXISTS status_kosztow    varchar(20);   -- Rozliczony / W trakcie / Planowany / Odwołany

CREATE INDEX IF NOT EXISTS ix_mart_fact_zapisy_data   ON mart.fact_zapisy (id_daty);
CREATE INDEX IF NOT EXISTS ix_mart_fact_zapisy_edycja ON mart.fact_zapisy (id_edycji);

COMMENT ON TABLE mart.fact_zapisy    IS 'Mart (S01-14): fakt zapisów – źródło KPI przychodu, zapisów, rabatów i zwrotów (S01-16)';
COMMENT ON TABLE mart.fact_szkolenia IS 'Mart (S01-14): fakt edycji – źródło KPI wypełnienia, ukończeń, odwołań i marży (S01-17, S01-19, S01-20)';
COMMENT ON COLUMN mart.fact_zapisy.przychod_netto IS 'kwota_netto - kwota_zwrotu, gdy wpłata wpłynęła (czy_oplacony); 0 w przeciwnym razie. Definicja KPI do potwierdzenia w S01-16.';
