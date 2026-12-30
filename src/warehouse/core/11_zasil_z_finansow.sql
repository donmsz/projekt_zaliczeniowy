-- =====================================================================
-- EduPro Analytics | S01-11 | Transformacja staging -> core: koszty edycji (źródło S6)
-- Uruchamiane przez src/etl/finance/etl_finanse.py w JEDNEJ transakcji, po weryfikacji K01–K13.
-- Plik zawiera pełny stan kosztów: edycja nieobecna w pliku traci koszty (NULL), więc
-- ponowne uruchomienie daje ten sam wynik. Usunięcie kosztów dopuszcza dopiero zgoda (reguła K13).
-- =====================================================================

-- Bezpiecznik: pusty plik nie może wyczyścić kosztów w core.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM staging.fin_koszty_edycji) THEN
        RAISE EXCEPTION 'staging.fin_koszty_edycji jest pusta – przerwano, aby nie usunąć kosztów z core';
    END IF;
END $$;

UPDATE core.fact_szkolenia s
SET koszt_szkolenia = NULL, koszt_trenerow = NULL, koszt_sal = NULL, koszt_cateringu = NULL,
    koszt_materialow = NULL, koszt_licencji = NULL, status_kosztow = NULL, id_daty_ksiegowania = NULL,
    _id_ladowania_kosztow = NULL
WHERE _id_ladowania_kosztow IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM staging.fin_koszty_edycji f JOIN core.dim_edycja e ON e.kod_edycji = trim(f.kod_edycji)
                  WHERE e.id_edycji = s.id_edycji);

-- koszt_sali_platformy: STACJ -> wynajem sali, ONLINE / ELEARN -> licencja platformy
WITH koszty AS (
    SELECT e.id_edycji,
           trim(f.koszt_trenerow)::numeric(12,2)     AS trenerzy,
           CASE WHEN trim(f.kod_formatu) = 'STACJ' THEN trim(f.koszt_sali_platformy)::numeric(12,2) ELSE 0 END AS sale,
           trim(f.koszt_cateringu)::numeric(12,2)    AS catering,
           trim(f.koszt_materialow)::numeric(12,2)   AS materialy,
           CASE WHEN trim(f.kod_formatu) <> 'STACJ' THEN trim(f.koszt_sali_platformy)::numeric(12,2) ELSE 0 END AS licencje,
           trim(f.status_rozliczenia)                AS status_kosztow,
           to_char(trim(f.data_ksiegowania)::date, 'YYYYMMDD')::int AS id_daty_ksiegowania
    FROM staging.fin_koszty_edycji f
    JOIN core.dim_edycja e ON e.kod_edycji = trim(f.kod_edycji)
)
UPDATE core.fact_szkolenia s
SET koszt_trenerow = k.trenerzy, koszt_sal = k.sale, koszt_cateringu = k.catering,
    koszt_materialow = k.materialy, koszt_licencji = k.licencje,
    koszt_szkolenia = k.trenerzy + k.sale + k.catering + k.materialy + k.licencje,
    status_kosztow = k.status_kosztow, id_daty_ksiegowania = k.id_daty_ksiegowania,
    _id_ladowania_kosztow = current_setting('edupro.id_ladowania')::bigint
FROM koszty k
WHERE k.id_edycji = s.id_edycji;
