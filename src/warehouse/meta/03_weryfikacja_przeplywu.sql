-- =====================================================================
-- EduPro Analytics | S01-14 | Wyniki weryfikacji przepływu danych staging -> core -> mart
-- Jedna reguła = jeden wiersz; wartości z trzech warstw zapisujemy obok siebie,
-- aby różnicę między warstwami było widać od razu (reguły P01–P09).
-- =====================================================================

CREATE TABLE IF NOT EXISTS meta.weryfikacja_przeplywu (
    id_ladowania   bigint       NOT NULL REFERENCES meta.ladowanie (id_ladowania),
    kod_reguly     varchar(30)  NOT NULL,
    opis           text         NOT NULL,
    staging        text,
    core           text,
    mart           text,
    wynik          varchar(4)   NOT NULL CHECK (wynik IN ('OK', 'BLAD')),
    sprawdzono     timestamptz  NOT NULL DEFAULT now(),
    PRIMARY KEY (id_ladowania, kod_reguly)
);
