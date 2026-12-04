-- =====================================================================
-- EduPro Analytics | S01-08 | Core: tabele wymiarów
-- Implementacja modelu z S01-04 (docs/architecture/diagrams/ERD.dbml).
-- Konwencja: nazwy tabel/kolumn małymi literami (Dim_Kurs -> core.dim_kurs).
-- Kolumny wazny_od / wazny_do / czy_aktualny przygotowują wymiary pod SCD2 (S01-05, S01-15);
-- dla wymiarów SCD2 klucz biznesowy jest unikalny tylko wśród wersji aktualnych.
-- =====================================================================

CREATE TABLE IF NOT EXISTS core.dim_data (
    id_daty          integer     PRIMARY KEY,          -- RRRRMMDD, np. 20260115
    data             date        NOT NULL UNIQUE,
    dzien            smallint    NOT NULL,
    miesiac          smallint    NOT NULL,
    nazwa_miesiaca   varchar(20) NOT NULL,
    kwartal          smallint    NOT NULL,
    rok              smallint    NOT NULL,
    dzien_tygodnia   smallint    NOT NULL,             -- 1 = poniedziałek ... 7 = niedziela
    czy_weekend      boolean     NOT NULL
);

CREATE TABLE IF NOT EXISTS core.dim_kurs (
    id_kursu          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_kursu         varchar(50)  NOT NULL,
    nazwa_kursu       varchar(150),
    kategoria         varchar(100),
    poziom_trudnosci  varchar(50),
    opis              varchar(500),
    wazny_od          timestamp    NOT NULL DEFAULT '1900-01-01',
    wazny_do          timestamp    NOT NULL DEFAULT '9999-12-31',
    czy_aktualny      boolean      NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_kurs_aktualny ON core.dim_kurs (kod_kursu) WHERE czy_aktualny;

CREATE TABLE IF NOT EXISTS core.dim_uczestnik (
    id_uczestnika   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_uczestnika  varchar(128) NOT NULL UNIQUE,      -- pseudonim (skrót), bez imienia/nazwiska/e-maila
    typ_klienta     varchar(50)
);

CREATE TABLE IF NOT EXISTS core.dim_prowadzacy (
    id_prowadzacego   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_prowadzacego  varchar(50)  NOT NULL,
    imie              varchar(50),
    nazwisko          varchar(100),
    specjalizacja     varchar(100),
    wazny_od          timestamp    NOT NULL DEFAULT '1900-01-01',
    wazny_do          timestamp    NOT NULL DEFAULT '9999-12-31',
    czy_aktualny      boolean      NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_prowadzacy_aktualny ON core.dim_prowadzacy (kod_prowadzacego) WHERE czy_aktualny;

CREATE TABLE IF NOT EXISTS core.dim_format (
    id_formatu     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_formatu    varchar(50)  NOT NULL UNIQUE,
    nazwa_formatu  varchar(50),
    opis           varchar(250)
);

CREATE TABLE IF NOT EXISTS core.dim_lokalizacja (
    id_lokalizacji   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_lokalizacji  varchar(50)  NOT NULL,
    miasto           varchar(100),
    kraj             varchar(100),
    adres            varchar(200),
    wazny_od         timestamp    NOT NULL DEFAULT '1900-01-01',
    wazny_do         timestamp    NOT NULL DEFAULT '9999-12-31',
    czy_aktualny     boolean      NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_lokalizacja_aktualny ON core.dim_lokalizacja (kod_lokalizacji) WHERE czy_aktualny;

CREATE TABLE IF NOT EXISTS core.dim_edycja (
    id_edycji         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_edycji        varchar(50)  NOT NULL UNIQUE,
    status_edycji     varchar(30)  NOT NULL
                      CHECK (status_edycji IN ('planowana', 'zrealizowana', 'odwolana')),
    limit_miejsc      integer      CHECK (limit_miejsc IS NULL OR limit_miejsc >= 0),
    data_rozpoczecia  date,
    data_zakonczenia  date,
    CHECK (data_zakonczenia IS NULL OR data_rozpoczecia IS NULL OR data_zakonczenia >= data_rozpoczecia)
);

CREATE TABLE IF NOT EXISTS core.dim_klient (
    id_klienta       integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_klienta      varchar(50)  NOT NULL,
    id_klienta_b2b   varchar(50),
    typ_klienta      varchar(20)  CHECK (typ_klienta IN ('B2B', 'B2C')),
    segment_klienta  varchar(100),
    wazny_od         timestamp    NOT NULL DEFAULT '1900-01-01',
    wazny_do         timestamp    NOT NULL DEFAULT '9999-12-31',
    czy_aktualny     boolean      NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_klient_aktualny ON core.dim_klient (kod_klienta) WHERE czy_aktualny;
