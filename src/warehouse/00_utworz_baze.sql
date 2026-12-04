-- =====================================================================
-- EduPro Analytics | S01-08 | Utworzenie bazy i roli projektu
-- Uruchamiać TYLKO przy lokalnej instalacji PostgreSQL 16 (bez Dockera),
-- jako superużytkownik, np.:
--     psql -U postgres -f src/warehouse/00_utworz_baze.sql
-- W wariancie Docker baza i rola powstają automatycznie (docker-compose.yml).
-- Hasło poniżej służy wyłącznie do środowiska lokalnego – zmień je w .env.
-- =====================================================================

SELECT 'CREATE ROLE edupro LOGIN PASSWORD ''edupro_local'''
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'edupro')
\gexec

SELECT 'CREATE DATABASE edupro OWNER edupro ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'edupro')
\gexec
