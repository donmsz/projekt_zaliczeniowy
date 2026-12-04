-- =====================================================================
-- EduPro Analytics | S01-08 | Schematy hurtowni (ADR-004)
--   staging – surowe kopie danych źródłowych (bez logiki biznesowej)
--   core    – oczyszczony, zintegrowany model wymiarowy (S01-04 / S01-05)
--   mart    – widoki i agregaty pod Power BI (S01-14 i kolejne)
--   meta    – dziennik ładowań ETL i wyniki weryfikacji importu
-- Skrypt jest idempotentny (można go uruchamiać wielokrotnie).
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS mart;
CREATE SCHEMA IF NOT EXISTS meta;

COMMENT ON SCHEMA staging IS 'Warstwa surowa: kopie danych ze źródeł 1:1, kolumny tekstowe + metadane ładowania';
COMMENT ON SCHEMA core    IS 'Warstwa zintegrowana: model wymiarowy (fakty, wymiary, SCD2), dane pseudonimizowane';
COMMENT ON SCHEMA mart    IS 'Warstwa analityczna: widoki/agregaty KPI dla Power BI';
COMMENT ON SCHEMA meta    IS 'Metadane procesu ETL: dziennik ładowań i kontrola jakości importu';
