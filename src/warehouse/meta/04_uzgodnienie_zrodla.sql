-- =====================================================================
-- EduPro Analytics | S01-25 | Wyniki uzgodnienia hurtowni z plikami systemu źródłowego (NFR-02)
-- Jedno uruchomienie src/etl/uzgodnij_ze_zrodlem.py = jeden id_uzgodnienia. Historia jest zachowywana.
--   zakres: ogolem | miesiac | kurs | zapis (pojedyncze rozbieżne zapisy)
--   wynik:  OK, BLAD (różnica > tolerancja), UWAGA (rozbieżny zapis)
-- =====================================================================

CREATE SEQUENCE IF NOT EXISTS meta.seq_uzgodnienie;

CREATE TABLE IF NOT EXISTS meta.uzgodnienie_zrodla (
    id_uzgodnienia    bigint         NOT NULL,
    wykonano          timestamptz    NOT NULL DEFAULT now(),
    katalog_zrodla    text           NOT NULL,
    tolerancja_proc   numeric(6,3)   NOT NULL,
    zakres            varchar(10)    NOT NULL CHECK (zakres IN ('ogolem', 'miesiac', 'kurs', 'zapis')),
    klucz             varchar(50)    NOT NULL,
    miara             varchar(30)    NOT NULL,
    zrodlo            numeric(14,2),             -- NULL = zapisu nie ma w źródle
    hurtownia         numeric(14,2),             -- NULL = zapisu nie ma w hurtowni
    roznica           numeric(14,2)  NOT NULL,
    roznica_proc      numeric(12,4),             -- NULL = w źródle 0, a w hurtowni nie
    wynik             varchar(5)     NOT NULL CHECK (wynik IN ('OK', 'BLAD', 'UWAGA')),
    PRIMARY KEY (id_uzgodnienia, zakres, klucz, miara)
);

CREATE OR REPLACE VIEW meta.v_ostatnie_uzgodnienie AS
SELECT * FROM meta.uzgodnienie_zrodla
WHERE id_uzgodnienia = (SELECT max(id_uzgodnienia) FROM meta.uzgodnienie_zrodla);
