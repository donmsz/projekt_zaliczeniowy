# Data Lineage – przepływ danych EduPro

**Zadanie:** S01-06 (#26)  
**Sprint:** 1  
**Epika:** Architektura rozwiązania  
**Priorytet MoSCoW:** MUST HAVE  
**Powiązanie:** R-01, R-02, R-03, R-04, R-05, R-06, NFR-03 · ADR-002, ADR-004 · C4 Container (S01-02) · ERD (S01-04)

## Cel i zakres

Diagram pokazuje drogę danych od 6 systemów źródłowych przez proces ETL/ELT (Python + SQL) i trzy warstwy hurtowni PostgreSQL (`staging` → `core` → `mart`) aż do modelu semantycznego i raportów Power BI. Uzupełnia diagram C4 Container o poziom tabel: dla każdej tabeli `core` widać, z których źródeł jest zasilana, a dla każdego raportu – z których widoków `mart` korzysta.

## Diagram

![Diagram Data Lineage EduPro](Data-Lineage.svg)

**Notacja:** linia ciągła – przepływ już zrealizowany (pierwsze ładowanie systemu zapisów, S01-08); linia przerywana – przepływ lub obiekt planowany w kolejnych zadaniach Sprintu 1/2. Znaczniki `S1`–`S6` przy tabelach `core` wskazują źródła zasilające, `ref` – dane referencyjne generowane w hurtowni (kalendarz, słownik formatów).

## 1. Źródła danych i warstwa staging

| Kod | Źródło | Format | Tabele `staging` | Zadanie ETL |
|---|---|---|---|---|
| S1 | System zapisów i sprzedaży | CSV | `sz_kursy`, `sz_edycje`, `sz_klienci`, `sz_uczestnicy`, `sz_rabaty`, `sz_zamowienia`, `sz_zapisy`, `sz_zwroty` | S01-08 (pierwsze ładowanie), S01-09 (kontrakt v2, zasilenie core) |
| S2 | CRM | CSV | `crm_klienci_b2b` | S01-09, S01-12 |
| S3 | Platforma LMS | JSON (≥ 500 tys. zdarzeń) | `lms_zdarzenia` (kolumna `JSONB`) | S01-10 |
| S4 | System harmonogramowania | CSV | `hr_prowadzacy`, `hr_sale`, `hr_przydzialy` | S01-09 |
| S5 | Ankiety ewaluacyjne | CSV / XLSX | `ank_odpowiedzi` | S01-31 |
| S6 | Dane finansowe | XLSX / CSV | `fin_koszty_edycji`, `fin_koszty_marketingu`, `fin_plan_sprzedazy` | S01-11 |

Zasada warstwy `staging` (ADR-004): kopia 1:1 pliku źródłowego, kolumny tekstowe, metadane ładowania (`_id_ladowania`, `_zaladowano`), brak logiki biznesowej. Każde ładowanie jest rejestrowane w `meta.ladowanie` i `meta.ladowanie_plik`. Prefiks tabeli wskazuje źródło. Tabele S1 istnieją (S01-08); nazwy tabel S2–S6 są propozycją do potwierdzenia przy realizacji zadań ETL.

## 2. Etapy przetwarzania i oczyszczania (ETL/ELT)

| # | Etap | Co się dzieje | Gdzie | Zadanie |
|---|---|---|---|---|
| 1 | Ekstrakcja i ładowanie 1:1 | kontrola nagłówków, `TRUNCATE` + `COPY` w transakcji, dziennik ładowań | Python → `staging` | S01-08…S01-11 |
| 2 | Weryfikacja importu | liczności i sumy kwot plik ↔ baza, unikalność i kompletność kluczy, integralność powiązań, typy | SQL w `staging`, wynik w `meta` | S01-08 |
| 3 | Czyszczenie i walidacja | usuwanie spacji, ujednolicenie wielkości liter, słowniki statusów, walidacja NIP/e-mail, odrzucanie rekordów błędnych do kwarantanny | SQL `staging` → `core` | S01-13 |
| 4 | Ujednolicenie ID uczestników | dopasowanie tego samego uczestnika w S1, S2 i S3 (e-mail, identyfikatory), usunięcie duplikatów | SQL / Python | S01-12 |
| 5 | Pseudonimizacja (RODO) | imię, nazwisko, e-mail, telefon zastępowane deterministycznym skrótem → `kod_uczestnika`; dane osobowe nie opuszczają `staging` | SQL | S01-26 |
| 6 | Mapowanie kluczy | kody biznesowe (`kod_kursu`, `kod_edycji`, …) zamieniane na klucze sztuczne wymiarów | SQL | S01-14 |
| 7 | Historia zmian SCD2 | nowe wersje rekordów `Dim_Klient`, `Dim_Kurs`, `Dim_Prowadzacy`, `Dim_Lokalizacja` (`wazny_od`, `wazny_do`, `czy_aktualny`) | SQL | S01-15 |
| 8 | Agregacja zdarzeń LMS | zdarzenia JSON → ziarno faktu aktywności, wyznaczenie ukończeń | SQL na `JSONB` | S01-10 |
| 9 | Testy jakości i uzgodnienia | ≥ 10 testów jakości danych, uzgodnienie sum finansowych ze źródłem (różnica ≤ 0,1 %) | `tests/data_quality/` | S01-24, S01-25 |

## 3. Docelowe tabele hurtowni (core)

Nazwy zgodne z modelem S01-04 ([ERD.md](ERD.md)); w PostgreSQL zapisywane małymi literami (`Fact_Zapisy` → `core.fact_zapisy`).

| Tabela `core` | Ziarno / rola | Źródła | Główne kolumny ze źródeł |
|---|---|---|---|
| `Fact_Zapisy` | 1 zapis uczestnika na edycję | S1, S2, S3 | kwoty brutto/rabat/netto/zwrot i status ← `sz_zapisy`; klient B2B ← `crm_klienci_b2b`; `czy_ukonczono` ← `sz_zapisy` + `lms_zdarzenia` |
| `Fact_Szkolenia` | 1 edycja kursu | S1, S4, S6 | edycja, kurs, format ← `sz_edycje`; obecności, czas, trener ← `hr_*`; `koszt_szkolenia` i 5 kategorii kosztów ← `fin_koszty_edycji` ([kontrakt](../kontrakt-finanse.md)) |
| `Fact_Aktywnosc_LMS` *(planowana)* | uczestnik × edycja × dzień | S3 | logowania, czas nauki, postęp, quizy ← `lms_zdarzenia` |
| `Fact_Ankiety` *(planowana)* | 1 ankieta uczestnika | S5 | oceny, NPS ← `ank_odpowiedzi` |
| `Fact_Plan_Sprzedazy` *(planowana)* | kurs × miesiąc | S6 | plan przychodu i liczby zapisów ← `fin_plan_sprzedazy` |
| `Dim_Data` | dzień | ref | kalendarz generowany w hurtowni |
| `Dim_Kurs` (SCD2) | kurs | S1 | ← `sz_kursy` |
| `Dim_Edycja` | edycja | S1 | status, limit miejsc, daty ← `sz_edycje` |
| `Dim_Format` | format | ref | słownik: stacjonarny, online na żywo, e-learning |
| `Dim_Klient` (SCD2) | klient | S1, S2 | ← `sz_klienci` + segment / ID B2B z `crm_klienci_b2b` |
| `Dim_Uczestnik` | uczestnik (pseudonim) | S1, S3 | `kod_uczestnika` ← skrót z `sz_uczestnicy` po ujednoliceniu ID |
| `Dim_Prowadzacy` (SCD2) | trener | S4 | ← `hr_prowadzacy` |
| `Dim_Lokalizacja` (SCD2) | sala / miasto | S1, S4 | ← `sz_edycje.kod_lokalizacji`, `hr_sale`; rekord techniczny `ONLINE` |
| `Bridge_Edycja_Prowadzacy` | edycja ↔ trener (M:N) | S4 | ← `hr_przydzialy` (projekt S01-05) |

### Lineage kolumn – źródło S1 (zaimplementowane: S01-08 staging, S01-09 core)

| Plik źródłowy → `staging` | Transformacja | Cel w `core` |
|---|---|---|
| `zapisy.csv` → `sz_zapisy.kod_zapisu` | bez zmian (klucz biznesowy) | `fact_zapisy.kod_zapisu` |
| `sz_zapisy.data_zapisu` | `RRRRMMDD` → lookup | `fact_zapisy.id_daty` → `dim_data` |
| `sz_zapisy.kod_edycji` | lookup edycji; przez edycję: kurs, format, lokalizacja | `fact_zapisy.id_edycji`, `id_kursu`, `id_formatu`, `id_lokalizacji` |
| `sz_zapisy.id_uczestnika_zrodlo` + `sz_uczestnicy.email` | ujednolicenie ID → skrót (pseudonimizacja) | `dim_uczestnik.kod_uczestnika` → `fact_zapisy.id_uczestnika` |
| `sz_zapisy.kod_klienta` | lookup wersji aktualnej na datę zapisu (SCD2) | `fact_zapisy.id_klienta` |
| `sz_zapisy.kwota_brutto`, `kwota_rabatu`, `kwota_netto` | tekst → `numeric(12,2)`, puste → 0 | kolumny kwot w `fact_zapisy` |
| `sz_zwroty.kwota_zwrotu`, `data_zwrotu` | suma i liczba zwrotów na zapis, ostatnia data → lookup | `fact_zapisy.kwota_zwrotu`, `liczba_zwrotow`, `id_daty_zwrotu` |
| `sz_zapisy.kod_zamowienia` + `sz_zamowienia.*` | lookup zamówienia (typ B2B/B2C, kanał, status) | `dim_zamowienie` → `fact_zapisy.id_zamowienia` |
| `sz_zapisy.kod_rabatu` + `sz_rabaty.*` | lookup rabatu, pusty kod → `BRAK` | `dim_rabat` → `fact_zapisy.id_rabatu` |
| `sz_zapisy.status_platnosci`, `data_platnosci` | data wpłaty → `czy_oplacony`, lookup daty | `fact_zapisy.status_platnosci`, `czy_oplacony`, `id_daty_platnosci` |
| `sz_zapisy.status_zapisu`, `czy_ukonczono` | słownik / `true/false` → `boolean`; `anulowany` → `czy_anulowany` | `fact_zapisy.status_zapisu`, `czy_anulowany`, `czy_ukonczono` |
| `sz_edycje.*` | tekst → typy, słownik statusów | `dim_edycja`, `fact_szkolenia` |
| `sz_kursy.*` | SCD2 wg `data_modyfikacji` (S01-15; w S01-09 aktualizacja wersji bieżącej) | `dim_kurs` |
| `sz_klienci.*` | SCD2, typ B2B/B2C | `dim_klient` |
| `sz_uczestnicy.imie`, `nazwisko`, `email`, `telefon` | **nie są przenoszone** (RODO) | — |

## 4. Warstwa mart i powiązanie z raportami

**Stan po S01-14:** warstwa `mart` zawiera tabele schematu gwiazdy – `fact_zapisy`, `fact_szkolenia` i 9 wymiarów `dim_*` – odświeżane z core przy każdym przepływie ([warstwy-hurtowni.md](../warstwy-hurtowni.md)). Widoki KPI z tabeli poniżej powstaną na tych tabelach w zadaniach S01-16…S01-22.

| Widok `mart` (planowany) | KPI | Tabele `core` | Raporty Power BI |
|---|---|---|---|
| `v_sprzedaz_zapisy` | przychód netto po zwrotach, liczba zapisów, rabaty, zwroty | `Fact_Zapisy` + wymiary | Dashboard zarządczy, Raport operacyjny |
| `v_wypelnienie_ukonczenia` | fill rate, completion rate | `Fact_Zapisy`, `Dim_Edycja`, `Fact_Aktywnosc_LMS` | Raport operacyjny |
| `v_marza_edycji` | marża kwotowa i procentowa na edycji | `Fact_Zapisy`, `Fact_Szkolenia` (przez `Dim_Edycja`) | Dashboard zarządczy |
| `v_edycje_odwolane` | liczba i odsetek odwołanych edycji | `Fact_Szkolenia`, `Dim_Edycja` | Dashboard zarządczy, Raport operacyjny |
| `v_plan_yoy` | plan vs wykonanie, dynamika rok do roku | `Fact_Zapisy`, `Fact_Plan_Sprzedazy`, `Dim_Data` | Dashboard zarządczy |
| `v_jakosc_kursow` *(Should)* | średnie oceny, NPS kursów i trenerów | `Fact_Ankiety`, `Fact_Szkolenia`, `Bridge_Edycja_Prowadzacy` | Raport jakości kursów i trenerów |

| Raport (Power BI, PBIP) | Zadanie | Odbiorcy ([mapa interesariuszy](../../analysis/stakeholders.md)) | Widoki źródłowe |
|---|---|---|---|
| Dashboard zarządczy EduPro | S01-21 | INT-01 Prezes Zarządu, INT-05 Kontroler Finansowy, INT-02 Dyrektor Sprzedaży B2B | `v_sprzedaz_zapisy`, `v_marza_edycji`, `v_plan_yoy`, `v_edycje_odwolane` |
| Raport operacyjny kursów | S01-23 | INT-03 Kierownik Produktu (RLS: własny obszar tematyczny), INT-06 Koordynator Ośrodka, INT-04 Kierownik E-learningu | `v_wypelnienie_ukonczenia`, `v_edycje_odwolane`, `v_sprzedaz_zapisy` |
| Raport jakości kursów i trenerów *(Should)* | S01-31 | INT-03 Kierownik Produktu, INT-06 Koordynator Ośrodka | `v_jakosc_kursow` |

Model semantyczny Power BI (format PBIP/TMDL, ADR-003) importuje widoki `mart` z PostgreSQL i definiuje miary DAX; raporty nie odwołują się bezpośrednio do `staging` ani `core`.

## 5. Spójność z innymi artefaktami

- **C4 Container (S01-02):** te same 6 źródeł oraz kontenery ETL (Python), hurtownia (PostgreSQL), model semantyczny i raporty (Power BI).
- **ERD (S01-04):** wszystkie tabele `core` z modelu; tabele planowane odpowiadają rozszerzeniom opisanym w ERD.md, pkt 8.
- **Mapa interesariuszy:** odbiorcy raportów odpowiadają rolom INT-01…INT-06; zakresy dostępu (RLS dla kierowników produktu i trenerów) realizuje S01-34. Analizy INT-07 (marketing, lejek B2C) to zadania Should/Could (S01-49, S01-52) – poza tym diagramem.
- **ADR-004:** podział `staging` → `core` → `mart`, pseudonimizacja na wejściu do `core`.
- **S01-08 (PR #6), S01-09:** tabele `staging.sz_*` (8 tabel, kontrakt v2), dziennik `meta.*`, weryfikacja importu i zasilenie core są zaimplementowane – nazwy tabel staging źródła S1 na diagramie są z nimi zgodne.

## 6. Kryteria akceptacji

- [x] Uwzględniono minimum 3 źródła danych – 6 źródeł (S1–S6) w 3 formatach: CSV, JSON, XLSX.
- [x] Pokazano etapy przetwarzania i oczyszczania danych – 9 etapów ETL/ELT (sekcja 2, kolumna 03 diagramu).
- [x] Wskazano docelowe tabele hurtowni – tabele `staging`, `core` (fakty, wymiary, tabela pomostowa) i widoki `mart`.
- [x] Pokazano powiązanie danych z raportami – widoki `mart` → model semantyczny → 3 raporty Power BI (sekcja 4).
- [x] Diagram zapisano w dokumentacji – `docs/architecture/diagrams/Data-Lineage.svg` + ten opis.
- [ ] Akceptacja w Code Review.
