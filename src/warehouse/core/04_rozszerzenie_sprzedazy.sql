-- =====================================================================
-- EduPro Analytics | S01-09 | Core: rozszerzenie modelu o zamówienia, rabaty i zwroty
-- Rozszerza model z S01-04 (ERD) o elementy potrzebne do analizy sprzedaży:
--   * core.dim_zamowienie – zamówienie B2B (wieloosobowe) lub B2C, kanał sprzedaży, status,
--   * core.dim_rabat      – słownik kodów rabatowych (+ rekord techniczny BRAK),
--   * dim_klient          – nazwa firmy (tylko B2B, nie jest daną osobową) i miasto,
--   * fact_zapisy         – zamówienie, rabat, status płatności, flagi opłacony/anulowany,
--                           daty płatności i zwrotu, liczba zwrotów, id ładowania (audyt).
-- Skrypt jest idempotentny (IF NOT EXISTS) – działa także na bazie utworzonej w S01-08.
-- Odstępstwa od ERD opisano w src/warehouse/README.md.
-- =====================================================================

CREATE TABLE IF NOT EXISTS core.dim_zamowienie (
    id_zamowienia      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_zamowienia     varchar(50)  NOT NULL UNIQUE,
    typ_zamowienia     varchar(3)   NOT NULL CHECK (typ_zamowienia IN ('B2B', 'B2C')),
    data_zamowienia    date         NOT NULL,
    kanal_sprzedazy    varchar(50)  NOT NULL,
    liczba_miejsc      integer      NOT NULL CHECK (liczba_miejsc > 0),
    status_zamowienia  varchar(30)  NOT NULL
                       CHECK (status_zamowienia IN ('oplacone', 'nieoplacone', 'anulowane', 'czesciowo_anulowane'))
);

CREATE TABLE IF NOT EXISTS core.dim_rabat (
    id_rabatu        integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_rabatu       varchar(50)   NOT NULL UNIQUE,
    nazwa_rabatu     varchar(150)  NOT NULL,
    typ_rabatu       varchar(20)   NOT NULL CHECK (typ_rabatu IN ('procentowy', 'kwotowy', 'brak')),
    wartosc_rabatu   numeric(10,2) NOT NULL DEFAULT 0 CHECK (wartosc_rabatu >= 0),
    typ_klienta      varchar(10)   NOT NULL CHECK (typ_klienta IN ('B2B', 'B2C', 'wszyscy')),
    data_od          date,
    data_do          date
);

INSERT INTO core.dim_rabat (kod_rabatu, nazwa_rabatu, typ_rabatu, wartosc_rabatu, typ_klienta)
VALUES ('BRAK', 'Bez rabatu', 'brak', 0, 'wszyscy')
ON CONFLICT (kod_rabatu) DO NOTHING;

ALTER TABLE core.dim_klient
    ADD COLUMN IF NOT EXISTS nazwa_firmy  varchar(200),
    ADD COLUMN IF NOT EXISTS miasto       varchar(100);

ALTER TABLE core.fact_zapisy
    ADD COLUMN IF NOT EXISTS id_zamowienia       integer REFERENCES core.dim_zamowienie (id_zamowienia),
    ADD COLUMN IF NOT EXISTS id_rabatu           integer REFERENCES core.dim_rabat (id_rabatu),
    ADD COLUMN IF NOT EXISTS id_daty_platnosci   integer REFERENCES core.dim_data (id_daty),
    ADD COLUMN IF NOT EXISTS id_daty_zwrotu      integer REFERENCES core.dim_data (id_daty),
    ADD COLUMN IF NOT EXISTS status_platnosci    varchar(20)
        CHECK (status_platnosci IN ('oplacona', 'nieoplacona', 'zwrocona')),
    ADD COLUMN IF NOT EXISTS czy_oplacony        boolean,
    ADD COLUMN IF NOT EXISTS czy_anulowany       boolean,
    ADD COLUMN IF NOT EXISTS liczba_zwrotow      integer NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS _id_ladowania       bigint,
    ADD COLUMN IF NOT EXISTS _zaktualizowano     timestamptz;

CREATE INDEX IF NOT EXISTS ix_fact_zapisy_zamowienie ON core.fact_zapisy (id_zamowienia);

COMMENT ON COLUMN core.fact_zapisy.czy_oplacony  IS 'true = płatność wpłynęła (status oplacona lub zwrocona – zwrot nie kasuje faktu wpłaty)';
COMMENT ON COLUMN core.fact_zapisy.czy_anulowany IS 'true = zapis anulowany (rezygnacja uczestnika lub odwołanie edycji)';
COMMENT ON COLUMN core.fact_zapisy.kwota_zwrotu  IS 'suma wszystkich zwrotów do zapisu (zwroty.csv), liczba w liczba_zwrotow';
