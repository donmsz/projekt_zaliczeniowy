-- =====================================================================
-- EduPro Analytics | S01-08 | Dziennik ładowań ETL (schemat meta)
-- Każde uruchomienie loadera = 1 wiersz w meta.ladowanie,
-- każdy wczytany plik = 1 wiersz w meta.ladowanie_plik,
-- każda reguła weryfikacji importu = 1 wiersz w meta.weryfikacja_importu.
-- =====================================================================

CREATE TABLE IF NOT EXISTS meta.ladowanie (
    id_ladowania     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    zrodlo           varchar(50)  NOT NULL,              -- np. system_zapisow
    katalog_wejscia  text         NOT NULL,
    tryb             varchar(20)  NOT NULL DEFAULT 'pelne',
    status           varchar(20)  NOT NULL DEFAULT 'w_toku'
                     CHECK (status IN ('w_toku', 'sukces', 'blad')),
    rozpoczeto       timestamptz  NOT NULL DEFAULT now(),
    zakonczono       timestamptz,
    komunikat        text
);

CREATE TABLE IF NOT EXISTS meta.ladowanie_plik (
    id_ladowania         bigint       NOT NULL REFERENCES meta.ladowanie (id_ladowania),
    plik                 text         NOT NULL,
    tabela_docelowa      text         NOT NULL,
    sha256               char(64)     NOT NULL,
    wiersze_w_pliku      integer      NOT NULL,
    wiersze_zaladowane   integer      NOT NULL,
    zaladowano           timestamptz  NOT NULL DEFAULT now(),
    PRIMARY KEY (id_ladowania, tabela_docelowa)
);

CREATE TABLE IF NOT EXISTS meta.weryfikacja_importu (
    id_ladowania   bigint       NOT NULL REFERENCES meta.ladowanie (id_ladowania),
    kod_reguly     varchar(20)  NOT NULL,
    opis           text         NOT NULL,
    oczekiwano     text,
    otrzymano      text,
    wynik          varchar(4)   NOT NULL CONSTRAINT weryfikacja_importu_wynik_check
                   CHECK (wynik IN ('OK', 'BLAD', 'INFO')),  -- INFO = reguła informacyjna, nie blokuje ładowania
    sprawdzono     timestamptz  NOT NULL DEFAULT now(),
    PRIMARY KEY (id_ladowania, kod_reguly)
);

-- Ostatnie ładowanie każdego źródła wraz z liczbą błędów weryfikacji
CREATE OR REPLACE VIEW meta.v_ostatnie_ladowania AS
SELECT DISTINCT ON (l.zrodlo)
       l.zrodlo, l.id_ladowania, l.status, l.rozpoczeto, l.zakonczono,
       (SELECT sum(p.wiersze_zaladowane) FROM meta.ladowanie_plik p
         WHERE p.id_ladowania = l.id_ladowania)                     AS wiersze_zaladowane,
       (SELECT count(*) FROM meta.weryfikacja_importu w
         WHERE w.id_ladowania = l.id_ladowania AND w.wynik = 'BLAD') AS bledy_weryfikacji
FROM meta.ladowanie l
ORDER BY l.zrodlo, l.id_ladowania DESC;
