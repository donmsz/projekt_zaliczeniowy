-- =====================================================================
-- EduPro Analytics | S01-08 | Core: tabele faktów
-- Implementacja modelu z S01-04 (ERD.dbml).
--   fact_zapisy     – ziarno: pojedynczy zapis uczestnika na konkretną edycję kursu
--   fact_szkolenia  – ziarno: pojedyncza zaplanowana edycja kursu (niezależnie od statusu)
-- Uwaga: id_prowadzacego w fact_szkolenia zostanie zastąpione tabelą pomostową
-- edycja–prowadzący w ramach S01-05 / S01-15 (dlatego kolumna dopuszcza NULL).
-- =====================================================================

CREATE TABLE IF NOT EXISTS core.fact_zapisy (
    id_zapisu       integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kod_zapisu      varchar(50)    NOT NULL UNIQUE,
    id_edycji       integer        NOT NULL REFERENCES core.dim_edycja (id_edycji),
    id_daty         integer        NOT NULL REFERENCES core.dim_data (id_daty),
    id_kursu        integer        NOT NULL REFERENCES core.dim_kurs (id_kursu),
    id_uczestnika   integer        NOT NULL REFERENCES core.dim_uczestnik (id_uczestnika),
    id_klienta      integer        NOT NULL REFERENCES core.dim_klient (id_klienta),
    id_formatu      integer        NOT NULL REFERENCES core.dim_format (id_formatu),
    id_lokalizacji  integer        NOT NULL REFERENCES core.dim_lokalizacja (id_lokalizacji),
    liczba_zapisow  integer        NOT NULL DEFAULT 1,
    kwota_brutto    numeric(12,2)  CHECK (kwota_brutto >= 0),
    kwota_rabatu    numeric(12,2)  NOT NULL DEFAULT 0 CHECK (kwota_rabatu >= 0),
    kwota_netto     numeric(12,2)  CHECK (kwota_netto >= 0),
    kwota_zwrotu    numeric(12,2)  NOT NULL DEFAULT 0 CHECK (kwota_zwrotu >= 0),
    status_zapisu   varchar(30),
    czy_ukonczono   boolean
);

CREATE INDEX IF NOT EXISTS ix_fact_zapisy_edycja  ON core.fact_zapisy (id_edycji);
CREATE INDEX IF NOT EXISTS ix_fact_zapisy_data    ON core.fact_zapisy (id_daty);
CREATE INDEX IF NOT EXISTS ix_fact_zapisy_kurs    ON core.fact_zapisy (id_kursu);
CREATE INDEX IF NOT EXISTS ix_fact_zapisy_klient  ON core.fact_zapisy (id_klienta);

CREATE TABLE IF NOT EXISTS core.fact_szkolenia (
    id_edycji           integer        PRIMARY KEY REFERENCES core.dim_edycja (id_edycji),
    id_daty             integer        NOT NULL REFERENCES core.dim_data (id_daty),
    id_kursu            integer        NOT NULL REFERENCES core.dim_kurs (id_kursu),
    id_prowadzacego     integer        REFERENCES core.dim_prowadzacy (id_prowadzacego),
    id_formatu          integer        NOT NULL REFERENCES core.dim_format (id_formatu),
    id_lokalizacji      integer        NOT NULL REFERENCES core.dim_lokalizacja (id_lokalizacji),
    liczba_szkolen      integer        NOT NULL DEFAULT 1,
    liczba_uczestnikow  integer        CHECK (liczba_uczestnikow >= 0),
    liczba_obecnych     integer        CHECK (liczba_obecnych >= 0),
    czas_trwania_godz   numeric(8,2)   CHECK (czas_trwania_godz >= 0),
    koszt_szkolenia     numeric(12,2)  CHECK (koszt_szkolenia >= 0)
);

CREATE INDEX IF NOT EXISTS ix_fact_szkolenia_data ON core.fact_szkolenia (id_daty);
CREATE INDEX IF NOT EXISTS ix_fact_szkolenia_kurs ON core.fact_szkolenia (id_kursu);
