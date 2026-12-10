-- =====================================================================
-- EduPro Analytics | S01-09 | Dziennik etapów przetwarzania (staging -> core -> mart)
-- Każde ładowanie (meta.ladowanie) przechodzi kolejne etapy; każdy etap zapisuje
-- status, czas i liczbę wierszy w warstwie docelowej. Podstawa monitoringu ETL (S01-35).
-- =====================================================================

CREATE TABLE IF NOT EXISTS meta.ladowanie_etap (
    id_ladowania   bigint       NOT NULL REFERENCES meta.ladowanie (id_ladowania),
    etap           varchar(40)  NOT NULL,        -- np. staging, weryfikacja_importu, core, mart, weryfikacja_przeplywu
    status         varchar(20)  NOT NULL CHECK (status IN ('w_toku', 'sukces', 'blad', 'pominiety')),
    rozpoczeto     timestamptz  NOT NULL DEFAULT now(),
    zakonczono     timestamptz,
    wiersze        jsonb,                         -- liczności tabel po etapie, np. {"core.fact_zapisy": 1197}
    komunikat      text,
    PRIMARY KEY (id_ladowania, etap)
);

CREATE OR REPLACE VIEW meta.v_przebieg_ostatniego_ladowania AS
SELECT e.*, round(extract(epoch FROM e.zakonczono - e.rozpoczeto)::numeric, 1) AS czas_s
FROM meta.ladowanie_etap e
WHERE e.id_ladowania = (SELECT max(id_ladowania) FROM meta.ladowanie)
ORDER BY e.rozpoczeto;
