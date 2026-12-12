# S01-05 – Zaprojektowanie SCD2 i tabeli pomostowej

**Priorytet MoSCoW:** MUST HAVE  
**Epika:** Modelowanie danych  
**Powiązanie:** R-03  

## 1. Cel zadania

Celem zadania jest rozszerzenie modelu hurtowni
danych EduPro o mechanizm przechowywania historii
zmian wymiarów oraz rozwiązanie relacji
wiele-do-wielu za pomocą tabeli pomostowej.

Rozwiązanie stanowi kontynuację modelu danych
opracowanego w ramach zadania S01-04.

## 2. Wybór wymiaru SCD2

Do przechowywania historii zmian metodą Slowly
Changing Dimensions typu 2 (SCD2) wybrano
wymiar Dim_Kurs.

Wybór wynika z możliwości zmiany informacji
dotyczących kursów w trakcie funkcjonowania
systemu EduPro.

Mechanizm SCD2 umożliwia przechowywanie
historycznych wersji kursów oraz analizowanie
danych zgodnie ze stanem obowiązującym
w określonym momencie.

Atrybuty objęte historią zmian:

- nazwa_kursu,
- kategoria,
- poziom_trudnosci,
- opis.

## 3. Struktura wymiaru SCD2

| Pole | Typ danych | Opis |
|---|---|---|
| id_kursu | int | Klucz zastępczy konkretnej wersji kursu. |
| kod_kursu | varchar(50) | Stały klucz biznesowy kursu. |
| wazny_od | datetime | Początek obowiązywania wersji. |
| wazny_do | datetime | Koniec obowiązywania wersji. |
| czy_aktualny | boolean | Flaga aktualności rekordu. |

Klucz biznesowy pozostaje niezmienny dla
wszystkich wersji danego kursu.

Każda wersja rekordu otrzymuje odrębny klucz
zastępczy.

W celu ograniczenia powstawania powtarzających
się wersji zastosowano ograniczenie unikalności
dla kombinacji kod_kursu oraz wazny_od.

## 4. Zasady działania SCD2

### Dodanie nowego kursu

W przypadku pojawienia się nowego kursu
tworzony jest rekord z następującymi wartościami:

- wazny_od – moment rozpoczęcia obowiązywania,
- wazny_do – NULL,
- czy_aktualny – TRUE.

### Aktualizacja istniejącego kursu

W przypadku zmiany monitorowanego atrybutu:

1. Identyfikowany jest aktualny rekord
   na podstawie klucza biznesowego.
2. Porównywane są monitorowane atrybuty
   rekordu źródłowego i aktualnej wersji.
3. Poprzednia wersja otrzymuje datę
   zakończenia obowiązywania.
4. Flaga czy_aktualny zostaje ustawiona
   na FALSE.
5. Tworzona jest nowa wersja rekordu
   z nowym kluczem zastępczym.
6. Nowa wersja otrzymuje datę rozpoczęcia
   obowiązywania oraz flagę TRUE.

Zamknięcie poprzedniej wersji i utworzenie
nowej powinno odbywać się w jednej transakcji.

Jeżeli nie wykryto zmiany monitorowanych
atrybutów, nie jest tworzona kolejna wersja.

### Zasady integralności

- Dla jednego klucza biznesowego może istnieć
  maksymalnie jeden aktualny rekord.
- Okresy ważności wersji nie mogą się nakładać.
- Data zakończenia wersji musi być późniejsza
  od daty jej rozpoczęcia.
- Aktualna wersja posiada wazny_do = NULL.
- Rekord historyczny posiada czy_aktualny = FALSE
  oraz określoną datę zakończenia ważności.

Okres obowiązywania rekordu jest przedziałem
lewostronnie domkniętym i prawostronnie otwartym:

wazny_od <= czas_zdarzenia < wazny_do

Wartość NULL w polu wazny_do oznacza brak
ustalonej daty zakończenia obowiązywania.

Powyższe warunki będą egzekwowane przez proces ETL
oraz odpowiednie mechanizmy kontroli jakości danych.

## 5. Przykład działania SCD2

Przykład przedstawia zmianę poziomu trudności
kursu Python.

| id_kursu | kod_kursu | poziom_trudnosci | wazny_od | wazny_do | czy_aktualny |
|---|---|---|---|---|---|
| 101 | K001 | Podstawowy | 2026-11-01 | 2026-12-01 | FALSE |
| 102 | K001 | Średniozaawansowany | 2026-12-01 | NULL | TRUE |

Poprzednia wersja kursu pozostaje w hurtowni
danych jako rekord historyczny.

Nowa wersja posiada odrębny klucz zastępczy,
natomiast kod biznesowy pozostaje niezmienny.

Tabele faktów przechowują klucz zastępczy
odpowiadający wersji kursu obowiązującej
w momencie analizowanego zdarzenia.

Dla Fact_Zapisy przyjmowany jest moment zapisu,
natomiast dla Fact_Szkolenia moment planowanego
rozpoczęcia edycji.

Istniejące fakty nie są automatycznie przepisywane
na najnowszą wersję wymiaru.

Obsługa danych dostarczonych z opóźnieniem
oraz przesuniętych edycji zostanie doprecyzowana
na etapie implementacji ETL.

## 6. Relacja wiele-do-wielu

W systemie EduPro jedna edycja kursu może
być realizowana przez wielu prowadzących.

Jednocześnie jeden prowadzący może realizować
wiele edycji kursów.

W celu rozwiązania relacji wiele-do-wielu
zaprojektowano tabelę pomostową
Bridge_Edycja_Prowadzacy.

## 7. Struktura tabeli pomostowej

| Pole | Typ danych | Opis |
|---|---|---|
| id_edycji | int | Klucz obcy wskazujący Dim_Edycja. |
| id_prowadzacego | int | Klucz obcy wskazujący Dim_Prowadzacy. |
| rola_prowadzacego | varchar(50) | Rola prowadzącego w danej edycji. |

Ziarno tabeli stanowi pojedyncze przypisanie
prowadzącego do konkretnej edycji kursu.

Klucz główny tabeli jest kluczem złożonym
z pól id_edycji oraz id_prowadzacego.

Zastosowanie klucza złożonego zapobiega
wielokrotnemu przypisaniu tego samego rekordu
prowadzącego do tej samej edycji.

Proces ETL powinien dodatkowo kontrolować
unikalność przypisania prowadzącego na podstawie
jego klucza biznesowego.

## 8. Relacje tabeli pomostowej

- Dim_Edycja (1:N) Bridge_Edycja_Prowadzacy.
- Dim_Prowadzacy (1:N) Bridge_Edycja_Prowadzacy.

Bezpośrednie powiązanie pomiędzy Fact_Szkolenia
a Dim_Prowadzacy zostało usunięte.

Kolumna id_prowadzacego została zastąpiona
powiązaniem za pośrednictwem tabeli pomostowej
oraz wymiaru Dim_Edycja.

Zmiana nie wpływa na ziarno tabeli
Fact_Szkolenia.

## 9. Przykładowe przypisania prowadzących

| id_edycji | id_prowadzacego | rola_prowadzacego |
|---|---|---|
| 101 | 1 | Główny trener |
| 101 | 2 | Współprowadzący |
| 102 | 1 | Główny trener |
| 103 | 3 | Główny trener |
| 103 | 2 | Współprowadzący |

Edycja o identyfikatorze 101 posiada dwóch
prowadzących.

Prowadzący o identyfikatorze 1 realizuje
dwie edycje kursów.

Przedstawione dane mają charakter przykładowy.

## 10. Przygotowanie pod ETL

Podczas implementacji procesów ETL należy zapewnić:

- identyfikację rekordów za pomocą kluczy
  biznesowych,
- wykrywanie zmian monitorowanych atrybutów,
- zamykanie poprzednich wersji rekordów,
- tworzenie nowych wersji SCD2,
- zachowanie spójności okresów ważności,
- mapowanie faktów na właściwe wersje wymiaru,
- kontrolę unikalności przypisań prowadzących,
- kontrolę integralności kluczy obcych.

Implementacja powinna zostać uzgodniona
z aktualnymi procesami ETL projektu EduPro.

## 11. Wykorzystanie w Power BI

W raportach Power BI należy uwzględnić
wielokrotne przypisania prowadzących.

Koszty i przychody edycji nie mogą być
wielokrotnie sumowane wskutek bezpośredniego
łączenia tabeli faktów z tabelą pomostową.

Przy analizie według prowadzących należy
stosować agregację po unikalnych edycjach.

W przypadku przypisania dwóch prowadzących
do jednej edycji jej koszt nie powinien
zostać podwojony w wyniku zbiorczym.

Wyniki dla poszczególnych prowadzących
nie muszą być addytywne.

Ewentualny podział przychodów i kosztów
pomiędzy prowadzących wymaga określenia
odrębnej reguły biznesowej.

Kierunki filtrowania oraz miary zostaną
określone na etapie budowy modelu Power BI.

## 12. Proponowane testy poprawności

| Test | Oczekiwany rezultat |
|---|---|
| Dodanie nowego kursu | Utworzenie jednej aktualnej wersji. |
| Zmiana kategorii kursu | Zamknięcie starej i utworzenie nowej wersji. |
| Brak zmiany atrybutów | Brak dodatkowej wersji. |
| Ponowne przetworzenie tych samych danych | Brak powielonych rekordów. |
| Kontrola okresów ważności | Brak nakładających się okresów. |
| Przypisanie dwóch trenerów do edycji | Dwa rekordy w tabeli pomostowej. |
| Powtórzenie tego samego przypisania | Odrzucenie duplikatu. |
| Kontrola kluczy obcych | Brak nieistniejących edycji i prowadzących. |
| Agregacja kosztów wielu trenerów | Brak podwójnego sumowania kosztów edycji. |

Testy zostaną wykonane na etapie implementacji
hurtowni danych oraz procesów ETL.

## 13. Aktualizacja diagramu ERD

Model hurtowni danych został rozszerzony
o mechanizm SCD2 dla wymiaru Dim_Kurs
oraz tabelę Bridge_Edycja_Prowadzacy.

Aktualny model zawiera:

- 2 tabele faktów,
- 8 tabel wymiarów,
- 1 tabelę pomostową,
- 11 tabel łącznie,
- 14 relacji.

![Diagram ERD hurtowni EduPro](ERD.png)

Kod źródłowy: [ERD.dbml](ERD.dbml)

Dokumentacja modelu: [ERD.md](ERD.md)

## 14. Kryteria akceptacji

- [x] Wybrano wymiar przechowujący historię zmian.
- [x] Określono pola i zasady działania SCD2.
- [x] Zaprojektowano tabelę pomostową edycje–trenerzy.
- [x] Uwzględniono rozwiązania na diagramie ERD.
- [ ] Akceptacja rozwiązania przez zespół.

## 15. Podsumowanie

Opracowane rozwiązanie umożliwia przechowywanie
historii zmian informacji dotyczących kursów
oraz przypisywanie wielu prowadzących do jednej
edycji kursu.

Zastosowanie mechanizmu SCD2 i tabeli pomostowej
przygotowuje model hurtowni danych EduPro
do dalszej implementacji procesów ETL oraz
raportów analitycznych.
