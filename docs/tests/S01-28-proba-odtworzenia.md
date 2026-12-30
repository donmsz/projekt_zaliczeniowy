# Próba odtworzenia środowiska (S01-28, NFR-05)

- **Data:** 2026-12-30
- **Środowisko:** Linux, 4 rdzenie, 16 GB RAM, Python 3.11, Docker z Compose v2, bez lokalnego `psql`
- **Punkt startu:** świeży klon repozytorium, nowy kontener i pusty wolumen bazy, `PGPORT=55432` (5432 był zajęty)
- **Kod:** `main` po scaleniu zadań #31, #45, #99 i #38
- **Wynik:** kroki 2–7 instrukcji z README przeszły bez ręcznych poprawek w ok. **2 min 10 s**

| Krok README | Czas | Wynik |
|---|---:|---|
| 2. Klon i konfiguracja | < 1 s | klon z dysku lokalnego |
| 3. Baza i struktury | 10 s | kontener `Healthy`, 13 skryptów `[OK]` |
| 4. Generowanie danych | 1 s | 480 edycji, 28 035 zapisów, 480 wierszy kosztów |
| 5. Import sprzedaży i kosztów | 82 s | oba ładowania `sukces`, 480 edycji z kosztami |
| 6. Kontrola | 1 s | `ZGODNE`: 28 035 zapisów, przychód netto 42 149 898.46 zł, różnica 0% |
| 7. Osobna baza testowa | 35 s | `test_uzgodnienie`: 7/7; baza `edupro` bez zmian |

Komplet testów (32 ETL i 18 generatora) wykonano na tym samym kodzie, na osobnych bazach: wszystkie przeszły.

## Poprawka po kontroli

Kontrola wykazała, że krok 7 mógł nadpisać główną bazę, gdy `EDUPRO_PSQL` był ustawiony w `.env`. Instrukcję poprawiono
i krok 7 powtórzono z takim właśnie `.env` (testy: `test_uzgodnienie`): skrypty połączyły się z `edupro_test`,
a w bazie `edupro` nie przybyło żadne ładowanie.

## Czego próba nie objęła

- **Instalacja narzędzi i pobieranie obrazu** – Docker, Python i obraz `postgres:16` były już na komputerze.
  Na pobranie i instalację trzeba doliczyć czas zależny od łącza.
- **Krok 8, Power BI** – wymaga Windows. Do sprawdzenia przez osobę z Power BI Desktop: otwarcie `bi/Raport.pbip`,
  odświeżenie i porównanie przychodu z krokiem 6.
- **Windows / PowerShell** – próbę wykonano na Linuksie.
