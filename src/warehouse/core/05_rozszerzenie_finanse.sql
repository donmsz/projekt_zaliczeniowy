-- =====================================================================
-- EduPro Analytics | S01-11 | Core: koszty edycji w podziale na kategorie
-- Ziarno kosztów = 1 edycja, czyli ziarno fact_szkolenia, dlatego kategorie są kolumnami
-- tego faktu. koszt_szkolenia (z S01-04) = suma pięciu kategorii.
-- NULL = brak danych o kosztach edycji (to nie to samo co koszt 0 zł).
-- Skrypt jest idempotentny (IF NOT EXISTS).
-- =====================================================================

ALTER TABLE core.fact_szkolenia
    ADD COLUMN IF NOT EXISTS koszt_trenerow            numeric(12,2) CHECK (koszt_trenerow >= 0),
    ADD COLUMN IF NOT EXISTS koszt_sal                 numeric(12,2) CHECK (koszt_sal >= 0),
    ADD COLUMN IF NOT EXISTS koszt_cateringu           numeric(12,2) CHECK (koszt_cateringu >= 0),
    ADD COLUMN IF NOT EXISTS koszt_materialow          numeric(12,2) CHECK (koszt_materialow >= 0),
    ADD COLUMN IF NOT EXISTS koszt_licencji            numeric(12,2) CHECK (koszt_licencji >= 0),
    ADD COLUMN IF NOT EXISTS status_kosztow            varchar(20)
        CHECK (status_kosztow IN ('rozliczony', 'w_trakcie', 'planowany', 'odwolany')),
    ADD COLUMN IF NOT EXISTS id_daty_ksiegowania       integer REFERENCES core.dim_data (id_daty),
    ADD COLUMN IF NOT EXISTS _id_ladowania_kosztow     bigint;

COMMENT ON COLUMN core.fact_szkolenia.koszt_szkolenia IS 'suma pięciu kategorii kosztów edycji netto [PLN]; NULL = brak danych finansowych';
COMMENT ON COLUMN core.fact_szkolenia.koszt_licencji  IS 'licencja platformy (online na żywo, e-learning); dla szkoleń stacjonarnych 0';
COMMENT ON COLUMN core.fact_szkolenia.status_kosztow  IS 'planowany = budżet, nie koszt poniesiony – nie mieszać z wykonaniem przy liczeniu marży';
