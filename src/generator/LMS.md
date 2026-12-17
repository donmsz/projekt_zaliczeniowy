# S3 – generator zdarzeń LMS

[S01-07b, karta #98](https://trello.com/c/CtFP3AA7) • R-01, NFR-01

Z katalogu głównego projektu, Python 3.10+ bez dodatkowych pakietów:

    python src/generator/generuj_sprzedaz.py
    python src/generator/generuj_lms.py
    python -m unittest discover -s tests/generator -v

Pierwsze polecenie odtwarza dane S01-07a i zastępuje wcześniejsze CSV.
Drugie zapisuje tablicę JSON UTF-8 w data/generated/lms/zdarzenia.json.
Nie dodawaj danych do Git. Test działa w katalogu tymczasowym.
Dla innego katalogu należy przekazać tę samą ścieżkę jako --wyjscie dla sprzedaży
i --katalog dla LMS. Domyślne ziarno obu generatorów wynosi 42.

## Dane dla S01-10

Każdy obiekt zawiera id_zdarzenia (liczba kolejna w pliku), kod_zapisu,
id_uczestnika_zrodlo, kod_edycji, czas_utc (ISO 8601 z przesunięciem +00:00)
i typ. Kolejność jest chronologiczna w obrębie zapisu. Dane dotyczą wyłącznie
potwierdzonych zapisów ONLINE i ELEARN od początku edycji lub daty zapisu
do końca edycji, najpóźniej do DATA_ODNIESIENIA.

| typ | Dodatkowe pola |
|---|---|
| logowanie | brak |
| czas_nauki | minuty w sesji |
| postep_modulu | modul (1–5), postep_kursu_proc (0–100) |
| wynik_quizu | modul (1–5), wynik_proc (0–100) |
| ukonczenie | brak, raz dla czy_ukonczono=true |

Model syntetyczny zakłada pięć modułów po 20% kursu i jeden quiz na sesję.
Liczba sesji na zapis to 125 000 podzielone przez liczbę kwalifikujących się
zapisów i zaokrąglone w górę, plus 0–3 losowe sesje. Cztery wpisy na sesję
zapewniają przynajmniej 500 000 zdarzeń na pełnym zbiorze. Dla małych próbek
bez wystarczającej liczby godzin generator zgłosi błąd. Wynik quizu nie
decyduje o ukończeniu, bo źródłem tej informacji jest S01-07a.
