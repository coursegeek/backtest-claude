# Backtest V2 — raport z naprawy błędu numerycznego rebalancingu

Poprawka jest gotowa do niezależnego review na lokalnej gałęzi `codex/fix-rebalance-precision`. **Wszystkie osiem wariantów scanu zakończyło się poprawnie. Pełny pytest przeszedł — 852 testy, w tym 17 nowych.**

| Git | SHA |
|---|---|
| Bazowy commit V2 | `740b0a42a649a3ab9d090bdf344f645ff6d36284` |
| Commit poprawki | `5337a280462e7b4be0bb689db50e23556d00d706` |

## Rzeczywisty błąd

Pierwszy wariant scanu, **1 pp**, przekroczył pasmo 31 marca 2017 r. Błąd wystąpił podczas wykonania rebalancingu **7 kwietnia 2017 r.**, przy zakupie **złota**. NAV przed rebalancingiem wynosił `4523887.980222204` PLN. Wszystkie salda RF, koszty, slippage i należności wynosiły zero.

| Aktywo | Stan potwierdzony i efektywny | Wartość przed, PLN | Cel, PLN | Planowana transakcja, PLN |
|---|---|---:|---:|---:|
| Akcje | RISK_ON | 2654466.533496379 | 2714332.7881333223 | zakup 59866.25463694334 |
| Złoto | RISK_OFF | 904557.3064435836 | 904777.5960444408 | zakup 220.28960085718427 |
| BTC | RISK_ON | 964864.1402822409 | 904777.5960444408 | sprzedaż 60086.544237800175 |

Po sprzedaży BTC i zakupie akcji w `rf_base` zostało **`220.28960085683502` PLN**. Planowany zakup złota przekraczał saldo o **`3.4924596548080444e-10` PLN**. Stara kontrola z `TOL=1e-12` dopuszczała przy tym saldzie `2.212914296251256e-10` PLN. Tymczasem jeden krok reprezentacji NAV w `float` wynosił `9.313225746154785e-10` PLN.

Przyczyną była różnica skali. Silnik wyliczał cele i delty z wielomilionowych wartości, a ostatni zakup sprawdzał względem pozostałych 220 PLN. Przy zerowych kosztach `solve_final_nav` zwrócił NAV bez iteracji. Wszystkie trzy transakcje przekraczały próg `DUST_REL`, więc w tym tygodniu żadnej nie pominięto.

Przypadek syntetyczny również się odtworzył. Przy NAV `199564483.5510463` PLN ostatnim zakupem było BTC. Plan wymagał `220.28960086405277` PLN, dostępne było `220.2896008491516` PLN, a różnica wyniosła dokładnie `1.4901161193847656e-08` PLN.

## Sposób naprawy i wyniki audytu

Rebalancing dopuszcza lokalną różnicę do `8 × ulp(NAV po sygnałach)`, czyli `7.450580596923828e-09` PLN w tygodniu błędu. Gdy zakup przekracza saldo w tej granicy, silnik wydaje faktycznie dostępną gotówkę. Z niej oblicza wartość aktywa, obie opłaty, liczbę jednostek, koszt nabycia i zapis `Trade`. Zakup mieszczący się w saldzie zachowuje pierwotną wartość. Większy niedobór powoduje wyjątek. Test przy NAV 1 mld PLN odrzuca niedobór około `0.0001` PLN, choć mieści się on poniżej progu dust.

Audyt potwierdził także trzy powiązane problemy:

- `buy` i `buy_with_cash` mogły pobrać 100 PLN, jednocześnie zapisując aktywo i opłaty warte `100.00000000005001` PLN. Wspólna ścieżka `_purchase` rozlicza teraz całą transakcję z jednej kwoty.
- Pominięcie drobnej sprzedaży lub zwolnienia rezerwy mogło pozbawić finansowania zakup albo należność. Silnik wykonuje takie wpływy, kiedy są potrzebne. Jeżeli zaokrąglenie delty pozostawia niedobór przy płatności, finansuje go rzeczywistym przelewem lub sprzedażą przed zakupami.
- Uzupełnienie rezerwy mogło po cichu obciąć ekonomicznie niedofinansowany plan. Teraz go odrzuca. Odrzuca też dodatni przelew RF na ten sam komponent, który w bezpośredniej reprodukcji zwiększał NAV ze 100 do 110 PLN.

Sprawdziłem również `sell`, `pay`, `sell_to_pay`, rozliczenie końcowe i wspólną ścieżkę rebalancingu na granicy walk-forward. Reprodukcje oraz reguły księgowania są opisane w [notatkach implementacyjnych](IMPLEMENTATION_NOTES.md#precyzja-rozliczenia-rebalancingu-reb-008011-tax-007-wf-013).

## Wyniki komendy użytkownika

Okres obejmuje **709 tygodni**, od 2013-01-04 do 2026-07-31. Turnover oznacza łączny obrót za cały okres jako wielokrotność średniego tygodniowego NAV.

| Pasmo, pp | Majątek końcowy, PLN | CAGR | Max drawdown | Turnover | Rebalansowania | Transakcje |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 40 329 034,73 | 31,2691% | 34,3038% | 12,000229× | 378 | 1134 |
| 2 | 40 905 635,19 | 31,4063% | 34,6375% | 8,518227× | 188 | 564 |
| 3 | 42 821 562,48 | 31,8497% | 34,5271% | 7,407038× | 125 | 375 |
| 5 | 45 120 619,74 | 32,3581% | 34,6552% | 5,034833× | 58 | 174 |
| 7,5 | 49 466 987,92 | 33,2570% | 33,8935% | 3,990431× | 33 | 99 |
| 10 | 50 255 836,09 | 33,4122% | 32,8100% | 3,359686× | 22 | 66 |
| 15 | 35 936 286,39 | 30,1597% | 36,6355% | 1,140764× | 8 | 24 |
| 20 | 43 310 401,94 | 31,9599% | 37,8935% | 0,982839× | 6 | 18 |

**We wszystkich ośmiu wariantach było zero transakcji `signal_exit` i zero `signal_reentry`.** Wszystkie transakcje miały powód `band_rebalance`. Raportowane 22 wyjścia i 20 powrotów oznaczają zmiany stanu sygnału. Test pasywny potwierdził pełną alokację początkową, zerowe rezerwy sygnałowe i zgodność ekspozycji z niezależną kalkulacją przez wszystkie 709 tygodni. Powtórzenie scanu dało bajtowo identyczny [grid_results.csv](../results/20261130T161006_rebalance_scan/grid_results.csv).

**Zwykły run dla 10 pp** miał 178 ze 179 pól `summary.csv` identycznych z wierszem scanu. Jedyną różnicą było `run_name`. [Podsumowanie runu](../results/20261130T161005_run/summary.csv)

**Run dla `individual_pl`, 10 pp** zakończył się majątkiem po podatku **30 182 486,63 PLN**, CAGR po podatku **28,4990%** i maksymalnym obsunięciem **34,6523%**. Łączny podatek wyniósł **8 092 320,60 PLN**. Silnik obsłużył 13 tygodni z należnościami. Największa różnica między należnością a sumą tygodniowych płatności wyniosła `2.91e-11` PLN. [Podsumowanie podatkowe](../results/20261130T161018_run/summary.csv)

## Skalowanie i regresja względem V2

Dla **10 tys., 1 mln, 100 mln i 1 mld PLN** przy paśmie 1 pp wszystkie 378 tygodni przekroczenia pasma i odpowiadające im tygodnie wykonania były identyczne. Każda skala dała CAGR **31,2691%**, max drawdown **34,3038%** i turnover **12,000229×**. Największa względna różnica znormalizowanego NAV względem portfela 1 mln wyniosła `2.45e-15`, a największa bezwzględna różnica wagi `3.34e-16`.

- **Pytest:** baseline `835 passed`. Po poprawce `852 passed in 72.19s`. Wszystkie 17 nowych przypadków przeszło również osobno.
- **Porównanie komend:** 20 par uruchomień i 394 pary plików na tych samych konfiguracjach, wejściach i `as_of_date=2026-11-30`. Porównanie objęło dane domyślne oraz `staged_proxy_data.yaml`. Cztery zwykłe profile podatkowe, delay-scan, threshold-scan, optimize in-sample i walk-forward dały identyczne pliki wynikowe poza czasem i wersją kodu w manifestach. Porównano również rolling metrics i tabele konsoli.
- **Rebalance-scan i tax-compare:** korekta faktycznego zakupu zmieniła najmłodsze bity wycen i podstaw podatkowych. W tax-compare zachowały się daty, aktywa, strony i powody transakcji. Największa różnica końcowego majątku wyniosła `1.63e-8` PLN. Zmieniła się też liczba zapisów podatku od odsetek od śladowego salda `rf_base`. Każdy taki zapis występujący tylko po jednej stronie miał wartość najwyżej `7.30e-14` PLN.
- **Wzorzec staged:** zaktualizowałem zmienione liczby w jednym teście wymagającym dokładnej równości. Pierwszy wskazany zakup BTC z 2018-04-06 zakładał wydatek `81893.53848314974` PLN przy saldzie `81893.53848314966` PLN. Test nadal sprawdza dokładną równość.

## Compliance i zakres commita

Kontrola spójności przeszła dla wszystkich **379 wierszy**. MUST ma **351 PASS, 0 IN_PROGRESS, 0 MAPPED, 1 BLOCKED, 0 FAIL**. Jedynym blokerem pozostaje `SEM-003 / Q-002`, brak kanonicznego złota LBMA PM. SHOULD ma **24 PASS**, `DATA-009` MAPPED, `DIV-009` IN_PROGRESS i `ERR-007` PROPOSED_DEFERRAL.

Commit zawiera siedem plików:

- Silnik i rebalancing — [engine.py](src/engine.py), [rebalancing.py](src/rebalancing.py).
- Testy — [test_rebalance_precision.py](tests/unit/test_rebalance_precision.py), [test_passive_rebalance.py](tests/integration/test_passive_rebalance.py), [test_metrics.py](tests/unit/test_metrics.py).
- Dokumentacja i mapowanie testów — [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md), [compliance_matrix.csv](compliance_matrix.csv).

Po commicie poprawki `git diff` był pusty. Jedyną nieśledzoną pozycją był wtedy `results/`. Gałąź Claude’a nadal wskazuje dokładnie bazowy SHA, który jest rodzicem commita poprawki. Nie wykonywałem push, merge, rebase ani freeze. V1 nie było czytane ani porównywane.
