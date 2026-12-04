-- =====================================================================
-- EduPro Analytics | S01-08 | Core: dane referencyjne (nie pochodzą ze źródeł)
--   * kalendarz dim_data 2023-01-01 .. 2027-12-31 (pokrywa min. 24 mies. historii + plan),
--   * słownik 3 formatów szkoleń,
--   * rekord techniczny lokalizacji ONLINE dla kursów online na żywo i e-learning.
-- Idempotentne (ON CONFLICT / NOT EXISTS).
-- =====================================================================

INSERT INTO core.dim_data (id_daty, data, dzien, miesiac, nazwa_miesiaca, kwartal, rok, dzien_tygodnia, czy_weekend)
SELECT to_char(d, 'YYYYMMDD')::int,
       d::date,
       extract(day     FROM d)::smallint,
       extract(month   FROM d)::smallint,
       (ARRAY['styczeń','luty','marzec','kwiecień','maj','czerwiec','lipiec',
              'sierpień','wrzesień','październik','listopad','grudzień'])[extract(month FROM d)::int],
       extract(quarter FROM d)::smallint,
       extract(year    FROM d)::smallint,
       extract(isodow  FROM d)::smallint,
       extract(isodow  FROM d) IN (6, 7)
FROM generate_series(date '2023-01-01', date '2027-12-31', interval '1 day') AS d
ON CONFLICT (id_daty) DO NOTHING;

INSERT INTO core.dim_format (kod_formatu, nazwa_formatu, opis) VALUES
    ('STACJ',  'stacjonarny',     'Szkolenie w sali szkoleniowej EduPro lub u klienta'),
    ('ONLINE', 'online na żywo',  'Zajęcia na żywo prowadzone zdalnie przez trenera'),
    ('ELEARN', 'e-learning',      'Kurs samodzielny na platformie LMS')
ON CONFLICT (kod_formatu) DO NOTHING;

INSERT INTO core.dim_lokalizacja (kod_lokalizacji, miasto, kraj, adres)
SELECT 'ONLINE', 'n/d (zdalnie)', 'n/d', 'Brak fizycznej lokalizacji – kurs online / e-learning'
WHERE NOT EXISTS (SELECT 1 FROM core.dim_lokalizacja WHERE kod_lokalizacji = 'ONLINE');
