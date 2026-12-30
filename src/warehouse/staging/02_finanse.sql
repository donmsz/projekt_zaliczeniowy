-- =====================================================================
-- EduPro Analytics | S01-11 | Staging: źródło S6 – dane finansowe (koszty edycji)
-- Prefiks fin_ = "finanse". Kopia 1:1 pliku fin_koszty_edycji.csv / .xlsx, kolumny tekstowe
-- (błędne wartości wychwytuje weryfikacja K01–K12). Tabela jest odtwarzana jak sz_*.
-- Kontrakt: docs/architecture/kontrakt-finanse.md
-- =====================================================================

DROP TABLE IF EXISTS staging.fin_koszty_edycji;

CREATE TABLE staging.fin_koszty_edycji (
    kod_kosztu_edycji      text,
    kod_edycji             text,
    kod_kursu              text,
    kod_formatu            text,
    status_edycji          text,
    data_ksiegowania       text,
    koszt_trenerow         text,
    koszt_sali_platformy   text,
    koszt_materialow       text,
    koszt_cateringu        text,
    koszt_calkowity        text,
    status_rozliczenia     text,
    _id_ladowania          bigint      DEFAULT nullif(current_setting('edupro.id_ladowania', true), '')::bigint,
    _zaladowano            timestamptz DEFAULT now()
);
