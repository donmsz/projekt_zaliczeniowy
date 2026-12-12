# Model danych hurtowni EduPro

**Zadania:** S01-04 (#24), S01-05  
**Powiązanie:** R-03  
**Priorytet MoSCoW:** MUST HAVE  
**Epika:** Modelowanie danych  

## 1. Opis modelu danych

Model hurtowni danych EduPro został zaprojektowany
w oparciu o schemat gwiazdy ze współdzielonymi
wymiarami (konstelacja faktów).

Model składa się z dwóch tabel faktów, ośmiu
tabel wymiarów oraz jednej tabeli pomostowej.

Jego celem jest umożliwienie wielowymiarowej
analizy danych dotyczących zapisów uczestników,
klientów oraz realizacji kursów i szkoleń.

W ramach zadania S01-05 model rozszerzono
o mechanizm przechowywania historii zmian
SCD2 oraz rozwiązanie relacji wiele-do-wielu.

## 2. Tabele faktów i ich ziarno

| Tabela | Ziarno |
|---|---|
| Fact_Zapisy | Pojedynczy zapis uczestnika na konkretną edycję kursu. |
| Fact_Szkolenia | Pojedyncza zaplanowana edycja kursu, niezależnie od jej statusu. |

Tabela Fact_Zapisy umożliwia analizę liczby zapisów,
przychodów, rabatów, zwrotów, statusów zapisów
oraz ukończenia kursów.

Tabela Fact_Szkolenia umożliwia analizę edycji
planowanych, zrealizowanych i odwołanych,
frekwencji, czasu trwania oraz kosztów organizacji.

## 3. Tabele wymiarów

| Tabela | Opis |
|---|---|
| Dim_Data | Informacje dotyczące daty, miesiąca, kwartału i roku. |
| Dim_Kurs | Informacje dotyczące kursów, kategorii i poziomu trudności wraz z historią zmian SCD2. |
| Dim_Uczestnik | Pseudonimizowany identyfikator uczestnika oraz typ klienta. |
| Dim_Prowadzacy | Informacje dotyczące prowadzących szkolenia. |
| Dim_Format | Forma realizacji kursu: stacjonarny, online na żywo, e-learning. |
| Dim_Lokalizacja | Informacje dotyczące miejsca realizacji kursu. |
| Dim_Edycja | Identyfikator edycji, status, limit miejsc oraz daty rozpoczęcia i zakończenia. |
| Dim_Klient | Informacje dotyczące klientów B2B i B2C oraz ich identyfikatorów źródłowych. |

W przypadku kursów realizowanych w formie online
na żywo lub e-learning przewidziano rekord
techniczny w tabeli Dim_Lokalizacja, oznaczający
brak fizycznego miejsca realizacji kursu.

## 4. Relacje pomiędzy tabelami

Pomiędzy tabelami wymiarów a tabelami faktów
zastosowano klucze główne (PK) oraz klucze obce (FK).

Wymiary daty, kursu, edycji, formatu oraz lokalizacji
są współdzielone przez obie tabele faktów.

Relacje pomiędzy wymiarami a tabelami faktów mają
charakter jeden do wielu (1:N), z wyjątkiem relacji
Dim_Edycja – Fact_Szkolenia, która ze względu
na ziarno tabeli ma charakter jeden do jednego (1:1).

W tabeli Fact_Zapisy wymiar daty określa datę
zapisu uczestnika, natomiast w tabeli Fact_Szkolenia
planowaną datę rozpoczęcia edycji kursu.

Zastosowanie wspólnego wymiaru Dim_Edycja umożliwia
agregowanie przychodów i kosztów na poziomie
poszczególnych edycji bez bezpośredniego łączenia
tabel faktów.

## 5. Mechanizm SCD2

Do przechowywania historii zmian wybrano
wymiar Dim_Kurs.

Mechanizm Slowly Changing Dimensions typu 2
umożliwia zachowanie historycznych wersji
rekordów bez nadpisywania poprzednich wartości.

W wymiarze wykorzystano następujące pola:

| Pole | Funkcja |
|---|---|
| id_kursu | Klucz zastępczy konkretnej wersji kursu. |
| kod_kursu | Stały klucz biznesowy kursu. |
| wazny_od | Początek obowiązywania wersji. |
| wazny_do | Koniec obowiązywania wersji. |
| czy_aktualny | Flaga aktualności rekordu. |

Zmiana nazwy, kategorii, poziomu trudności
lub opisu kursu powoduje zamknięcie poprzedniej
wersji oraz utworzenie nowego rekordu.

Każda wersja otrzymuje odrębny klucz zastępczy,
natomiast klucz biznesowy pozostaje niezmienny.

Kombinacja kod_kursu oraz wazny_od jest unikalna.

Okresy obowiązywania wersji nie mogą się nakładać.
Dla jednego kodu kursu może istnieć maksymalnie
jeden aktualny rekord.

Tabele faktów wskazują wersję kursu obowiązującą
w momencie analizowanego zdarzenia.

Egzekwowanie zasad wersjonowania zostanie
zrealizowane na etapie implementacji ETL.

## 6. Tabela pomostowa

W celu rozwiązania relacji wiele-do-wielu
pomiędzy edycjami kursów a prowadzącymi
zaprojektowano tabelę Bridge_Edycja_Prowadzacy.

| Pole | Funkcja |
|---|---|
| id_edycji | Klucz obcy do Dim_Edycja. |
| id_prowadzacego | Klucz obcy do Dim_Prowadzacy. |
| rola_prowadzacego | Rola prowadzącego w danej edycji. |

Ziarno tabeli stanowi pojedyncze przypisanie
prowadzącego do konkretnej edycji kursu.

Klucz główny stanowi kombinacja pól id_edycji
oraz id_prowadzacego.

Tabela pomostowa posiada dwie relacje:

- Dim_Edycja (1:N) Bridge_Edycja_Prowadzacy.
- Dim_Prowadzacy (1:N) Bridge_Edycja_Prowadzacy.

Bezpośrednie powiązanie Fact_Szkolenia
z Dim_Prowadzacy zostało usunięte.

Zastosowanie tabeli pomostowej umożliwia
przypisanie wielu prowadzących do jednej
edycji kursu bez zmiany ziarna tabel faktów.

Podczas analizy według prowadzących należy
unikać wielokrotnego sumowania przychodów
oraz kosztów tej samej edycji.

## 7. Obsługa wskaźników KPI

| Powiązanie | Zakres | Atrybuty |
|---|---|---|
| S01-16 | Przychód netto | kwota_netto, kwota_zwrotu |
| S01-17 | Fill Rate | liczba_zapisow, status_zapisu, limit_miejsc |
| S01-19 | Marża | kwota_netto, kwota_zwrotu, koszt_szkolenia |
| S01-20 | Odwołane edycje | status_edycji |
| S01-26 | Ochrona danych osobowych | kod_uczestnika |
| INT-05 | Rabaty i zwroty | kwota_brutto, kwota_rabatu, kwota_netto, kwota_zwrotu |

### Przychód netto

Przychód netto po zwrotach obliczany jest jako
różnica pomiędzy sumą kwot netto a sumą zwrotów.

Przyjęto, że kwota netto uwzględnia rabat i nie
obejmuje VAT, a kwota zwrotu również nie obejmuje VAT.

### Fill Rate

Wskaźnik Fill Rate obliczany jest jako stosunek
liczby aktywnych zapisów do limitu miejsc,
wyrażony procentowo.

Limit miejsc uwzględniany jest jednokrotnie
dla każdej edycji. W przypadku braku limitu
lub limitu równego zero wskaźnik pozostaje
nieokreślony.

### Marża

Marża kwotowa obliczana jest jako różnica pomiędzy
przychodem netto po zwrotach a kosztem szkolenia.

Agregacja odbywa się na poziomie poszczególnych
edycji z wykorzystaniem wymiaru Dim_Edycja.

### Odwołane edycje

Status edycji umożliwia rozróżnienie kursów
planowanych, zrealizowanych oraz odwołanych.

Szczegółowe definicje finansowe oraz zasady
filtrowania statusów wymagają potwierdzenia
podczas implementacji ETL i raportów Power BI.

## 8. Ochrona danych osobowych – RODO

W celu ograniczenia zakresu przetwarzanych danych
osobowych z tabeli Dim_Uczestnik usunięto imię
oraz nazwisko uczestnika.

Zamiast bezpośrednich danych identyfikacyjnych
zastosowano pseudonimizowany kod uczestnika.

Mechanizm generowania identyfikatora zostanie
określony na etapie implementacji procesów ETL.

Pseudonimizacja stanowi element ochrony danych,
jednak nie zastępuje pozostałych wymagań RODO.

## 9. Przygotowanie pod ETL

W tabelach wymiarów uwzględniono klucze biznesowe
oraz identyfikatory źródłowe umożliwiające
mapowanie rekordów z systemów źródłowych.

Proces ETL powinien zapewnić:

- wykrywanie zmian atrybutów wymiaru Dim_Kurs,
- zamykanie poprzednich wersji rekordów,
- tworzenie nowych wersji SCD2,
- przypisywanie faktów do właściwej wersji wymiaru,
- kontrolę okresów obowiązywania rekordów,
- kontrolę unikalności przypisań prowadzących,
- kontrolę integralności kluczy obcych.

Pozostałe wymiary zawierające pola okresów
ważności pozostają przygotowane pod ewentualne
rozszerzenie mechanizmu SCD2.

## 10. Dalszy rozwój modelu

W kolejnych etapach projektu przewidziano
rozszerzenie modelu o tabele faktów dotyczące:

- danych z systemu LMS,
- planu sprzedaży,
- ankiet i oceny jakości szkoleń.

Szczegółowa implementacja mechanizmu SCD2,
procesów ETL oraz wykorzystania tabeli pomostowej
w raportach Power BI stanowi zakres dalszych prac.

## 11. Diagram ERD

![Diagram ERD hurtowni EduPro](ERD.png)

Kod źródłowy modelu: [ERD.dbml](ERD.dbml)

Szczegółowa dokumentacja mechanizmu SCD2
i tabeli pomostowej: [SCD2_Bridge.md](SCD2_Bridge.md)

## 12. Kryteria akceptacji

### S01-04

- [x] Minimum 2 tabele faktów o różnym ziarnie.
- [x] Minimum 5 tabel wymiarów.
- [x] Uwzględnienie daty, kursu, formatu i lokalizacji.
- [x] Określenie ziarna każdej tabeli faktów.
- [x] Przygotowanie diagramu ERD.
- [x] Uwzględnienie wspólnego wymiaru edycji.
- [x] Uwzględnienie klientów B2B.
- [x] Uwzględnienie pojemności i statusu edycji.
- [x] Uwzględnienie rabatów i zwrotów.
- [x] Usunięcie bezpośrednich danych osobowych uczestników.
- [x] Przygotowanie struktury pod ETL i SCD2.
- [x] Akceptacja modelu przez zespół.

### S01-05

- [x] Wybrano wymiar przechowujący historię zmian.
- [x] Określono pola mechanizmu SCD2.
- [x] Określono zasady działania SCD2.
- [x] Zaprojektowano tabelę pomostową edycje–trenerzy.
- [x] Uwzględniono rozwiązania na diagramie ERD.
- [ ] Akceptacja rozwiązania przez zespół.

## 13. Podsumowanie

Opracowany model zawiera:

- 2 tabele faktów,
- 8 tabel wymiarów,
- 1 tabelę pomostową,
- 11 tabel łącznie,
- 14 relacji.

Model uwzględnia wymagania KPI Must Have,
ograniczenie zakresu danych osobowych,
przechowywanie historii zmian oraz obsługę
relacji wiele-do-wielu.

Rozwiązanie stanowi podstawę do dalszej
implementacji hurtowni danych EduPro.
