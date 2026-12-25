# Kursy walut NBP: codzienny pipeline ELT

[![Testy](https://github.com/HHFGVDGW/nbp-rates-pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/HHFGVDGW/nbp-rates-pipeline/actions/workflows/tests.yml)
[![Codzienne kursy](https://github.com/HHFGVDGW/nbp-rates-pipeline/actions/workflows/daily.yml/badge.svg)](https://github.com/HHFGVDGW/nbp-rates-pipeline/actions/workflows/daily.yml)

Pipeline w dni robocze pobiera średnie kursy walut z [API NBP](https://api.nbp.pl/), sprawdza je i ładuje do PostgreSQL. Uruchamia go GitHub Actions, bez własnego serwera.

Rozwiązuje typowy problem firm rozliczających się w obcych walutach: ktoś codziennie przepisuje kursy ręcznie, a błąd lub brakujący dzień wychodzi na jaw dopiero przy fakturach.

Najnowsze kursy: [data/marts/latest_rates.csv](data/marts/latest_rates.csv)

## Jak to działa

```mermaid
flowchart LR
    A[API NBP] --> B[Walidacja pydantic]
    B --> C[(raw: JSON)]
    C --> D[(core: kursy)]
    D --> E[Testy jakości]
    E -->|OK| F[COMMIT i eksport CSV]
    E -->|błąd| G[ROLLBACK i czerwony status]
```

Najpierw zapisuję w bazie oryginalną odpowiedź API, a dopiero potem przekształcam ją w SQL. Gdy zmienię transformację, nie muszę ponownie odpytywać API.

## Idempotentność

Ponowne uruchomienie za ten sam dzień niczego nie duplikuje. Składa się na to kilka rzeczy:

1. **Klucz naturalny.** Kurs identyfikuje para data publikacji i kod waluty. To klucz główny tabeli `core.exchange_rates`, więc duplikatu nie przyjmie sama baza, nawet gdyby kod miał błąd.
2. **Upsert.** Ładuję przez `INSERT ... ON CONFLICT DO UPDATE`. Nowy kurs jest dodawany, a poprawiony przez NBP nadpisywany.
3. **Brak pustych zmian.** Warunek `IS DISTINCT FROM` pomija wiersze, które się nie zmieniły. Drugie uruchomienie zmienia 0 wierszy i nie rusza nawet kolumny `updated_at`.
4. **Jedna transakcja.** Ładowanie, transformacja i testy jakości kończą się wspólnym `COMMIT` albo `ROLLBACK`. Po awarii w połowie nie zostają częściowe dane, wystarczy uruchomić pipeline jeszcze raz.
5. **Blokada.** `pg_advisory_xact_lock` ustawia równoległe uruchomienia w kolejce.

Każde uruchomienie pobiera ostatnie 7 dni, a nie tylko dzisiejszy. Dzięki idempotentności to bezpieczne, a pominięty dzień uzupełnia się sam.

Pilnują tego testy w [tests/test_pipeline.py](tests/test_pipeline.py): drugie uruchomienie, nakładające się okresy, korekta kursu i cztery uruchomienia naraz.

## Pobieranie danych

- API nie ma stronicowania, ale zwraca najwyżej 93 dni na zapytanie. Dłuższy okres dzielę na kawałki.
- Błędy 429 i 5xx ponawiam do 5 razy z rosnącą przerwą. Błędu 400 nie ponawiam, bo ponowienie go nie naprawi.
- 404 oznacza brak publikacji, na przykład w weekend. To nie jest błąd.

## Jakość danych

Walidacja przed załadowaniem sprawdza schemat, typy, puste i ujemne kursy oraz powtórzone waluty. Nowe, nieznane pole też zatrzymuje pipeline, bo oznacza zmianę API.

Po załadowaniu działają testy w SQL:

| Test | Skutek |
|---|---|
| duplikaty | zatrzymuje |
| puste lub niedodatnie kursy | zatrzymuje |
| liczba kursów inna niż w źródle | zatrzymuje |
| ostatni kurs starszy niż 7 dni | zatrzymuje |
| zmiana listy walut między dwiema ostatnimi tabelami | ostrzega |
| zmiana kursu o ponad 15% w jeden dzień | ostrzega |

Historia uruchomień i wyników testów jest w tabelach `meta.pipeline_runs` i `meta.quality_results`, a podsumowanie widać w zakładce Actions.

## Uruchomienie

Potrzebny jest Docker i Python 3.11 lub nowszy.

```bash
git clone https://github.com/HHFGVDGW/nbp-rates-pipeline.git
cd nbp-rates-pipeline
docker compose up -d --wait
pip install -r requirements-dev.txt
python -m nbp rebuild
python -m nbp run
```

`rebuild` odtwarza bazę z plików w `data/raw`. Starszą historię można pobrać przez `python -m nbp run --start 2024-01-01`.

Testy korzystają z osobnej bazy i czyszczą ją przed każdym testem:

```bash
docker compose exec db createdb -U nbp nbp_test
TEST_DATABASE_URL=postgresql://nbp:nbp@localhost:5432/nbp_test python -m pytest
```

Przykładowe zapytanie:

```sql
SELECT effective_date, mid, change_pct, avg_30
FROM marts.daily_rates
WHERE currency_code = 'EUR'
ORDER BY effective_date DESC
LIMIT 10;
```

## Ograniczenia

Baza w GitHub Actions istnieje tylko w trakcie uruchomienia. Trwałą kopią danych są pliki JSON w repozytorium, z których baza jest za każdym razem odtwarzana. Przy tej skali (jeden mały plik dziennie) to wystarcza i nic nie kosztuje. Przy większych danych użyłbym stałej bazy i magazynu plików, na przykład S3.
