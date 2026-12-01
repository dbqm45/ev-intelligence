# Do zrobienia później

Sprawy odłożone przez właściciela projektu. Stan na 2026-11-08. Po załatwieniu sprawy usuń wpis albo przenieś go do
historii w commicie.

## Decyzje właściciela
- **Konto czytelnika EIPA:** pełne dane EIPA (status i ceny punktów przez API odczytu) wymagają rejestracji konta
  e-mailem na eipa.udt.gov.pl. Bez zgody właściciela nie zakładamy konta. Po założeniu: pobrać dane, dodać je do
  `sources/pl-dane.yaml` i uzupełnić `skills/ev-product-designer/references/rynek-dane.md`.
- **Płatna ewaluacja na modelu:** tylko za zgodą (CLAUDE.md). Przebiegi Opus 5.5 z 2026-11-07/08 objęły wszystkie
  13 skilli (`docs/evals/`).
- **Do sprawdzenia: ryzyko licencyjne eMIP przy `ev_confidential_check`.** Nawet werdykt „WYSTEPUJE” to minimalna
  informacja o protokole przekazana pytającemu, a seria pytań tak/nie może częściowo odtworzyć treść (limity: 10
  terminów na wywołanie, 30 na minutę). To interpretacja licencji Gireve (rozdz. 1.4 Confidentiality), nie opinia
  prawna. Przed użyciem przez osoby spoza organizacji albo komercyjnym: pisemne potwierdzenie Gireve albo opinia
  prawna; do tego czasu rozważyć wyłączenie narzędzia dla tokenów zewnętrznych.
- **eMIP (Gireve), poziom 2:** dziś `ev_confidential_check` sprawdza tylko występowanie nazw. Ocena zgodności całego
  opisu (werdykt i kategoria problemu bez treści) wymaga modelu po stronie serwera: klucz API, koszt, Twoja zgoda.
  Do rozważenia też pisemne potwierdzenie Gireve przy użyciu komercyjnym.
- **Holdout: scenariusze, których sprawdzenia autor skilli zobaczył (2026-11-27).** Przy odczycie przebiegu
  `docs/evals/2026-11-27-opus-holdout-7-po-fali1` wyświetliły się wzorce niezaliczonych sprawdzeń dla
  `ho-int-rozszerzenia`, `ho-int-brama-naglowki` i `ho-en-16-fazy` (prompty nie). Poprawki treści pod te scenariusze robi
  inny agent albo scenariusze trzeba zastąpić nowymi, napisanymi przez agenta bez dostępu do skilli. Przy kolejnych
  przebiegach autor czyta tylko tabelę zbiorczą (nie wyjście konsoli z liniami ✗).
- **Tematy bez skilla w bazie** (z ewaluacji dev2 i taksonomii 1.1.0, gdzie poddomena ma `skills: []`): wybór
  lokalizacji stacji (D17/D18), RODO historii ładowań, NIS2 i EN 18031 (RED), D01.08 (CHAdeMO, GB/T, SAE J1772/J3400,
  MCS) i D01.11 (IEC 63110/63119). Każdy wymaga najpierw źródeł oficjalnych w `sources/*.yaml`.
- **Do zarejestrowania dla D07.04/D07.06** (bezpłatne, hosty dopuszczone): Prawo energetyczne i rozporządzenie o
  kwalifikacjach (kto może serwisować stację), ustawa o prawach konsumenta i Kodeks cywilny (termin i forma reklamacji).
  Wpisy w `sources/niedostepne.yaml`; pliki `serwis-terenowy.md` i `obsluga-kierowcy.md` mówią dziś, że tego nie obejmują.
- **Holdout dla nowych plików** (płatny, za zgodą): D07.04/D07.06, OSCP, Modbus/SunSpec/MQTT nie mają jeszcze scenariuszy
  holdout pisanych przez agenta bez dostępu do skilli; jest tylko scenariusz `serwis-naprawa-badanie-udt` (dev). Zamknięte 2026-12-01:
  D07.04, D07.06 (operacje), D01.09 tylko OSCP 2.0, D01.10: SunSpec (modele i Information Model 1.9), Modbus RTU/ASCII/TCP i MQTT (od 2026-12-01).
- **Hosty zablokowane dla D01.09–D01.10** (2026-12-01): `www.modbus.org` i `sunspec.org` są dopuszczone w sieci
  środowiska, ale same strony odrzucają pobieranie automatyczne (HTTP 403: zapora WAF, wyzwanie Cloudflare). Właściciel
  dostarczył ręcznie 2026-12-01: Modbus AP V1.1b3, Serial Line V1.02, TCP/IP Implementation Guide V1.0b
  (`sources/modbus.yaml`) i SunSpec Information Model Specification 1.9 (`sources/sunspec.yaml`); konwencja
  `dostarczenie: reczne`. Nadal brak specyfikacji SunSpec Modbus i dokumentów, do których odsyła SunSpec IM (PICS, Model
  Data Exchange, SMDX) — do dostarczenia ręcznie. Dokumenty Modbus nie mają noty licencyjnej (tylko znak towarowy);
  decyzja o ewentualnym zapytaniu Modbus Organization należy do właściciela. MQTT pobrany z `docs.oasis-open.org` (`sources/oasis-mqtt.yaml`).
  `www.openadr.org`, `www.eebus.org` (odmowa proxy 403) — warunki pobrania nieznane; IEEE 2030.5, IEC 61850,
  M-Bus/DLMS, CAN to zapewne normy płatne. Decyzja o sieci środowiska należy do właściciela.

## Scalanie wiedzy z pack-ev (fabryka tf)
- **Stan i plan:** `todo/tf-pack-ev/README.md` i `STATUS.md`. Treść pack-ev (36 skilli `dom-ev-*`, skrypty, testy)
  leży w `todo/tf-pack-ev/zrodlo/` **bez cytatów i bez weryfikacji**: z niej bierzemy tylko temat, a fakt opracowujemy
  od nowa ze źródła z rejestru. Pilot `ev-ocpp-expert` i analizator logu oraz fala 1 (OCPI, OICP, rozliczenia, kalkulator taryf): zrobione 2026-11-15.
- **Decyzje właściciela (2026-11-15):** bez nakładki fabryki i person w tym repozytorium; praktyka (P) trafia tu, gdy
  pasuje, a reszta zostaje w `todo/tf-pack-ev/` z adnotacją; zakres obejmuje **USA** (NEVI 23 CFR 680, NIST HB44 —
  źródła do rejestracji, taksonomia D12.06 do rozszerzenia); tematy bez skilla trafiają do istniejących `ev-*`.
- **Źródła do rejestracji przed dalszymi falami:** RED III, EPBD, NIS2, CRA, Data Act, RED DA 2022/30 i 2026/339,
  dyrektywa 2000/84/WE, zmiana MID 2026/706 (najpierw potwierdzić w EUR-Lex), OCMF (S.A.F.E. e.V.), RFC 6455, RODO,
  strony certyfikacji OCA 1.6/2.1 i OCTT, 23 CFR 680, NIST HB44, repozytorium github.com/ocpi/ocpi (tagi, przykłady
  JSON), IDACS „E-mobility ID-codes” i eMI3 (format `evse_id`), Hubject Dynamic Pricing Functional Guide; do `niedostepne.yaml`: SAE J1772, SAE J3400,
  IEC 62955. Szczegóły: `todo/tf-pack-ev/analiza/luki-podsumowanie.md`.

## Hosty, które nie działają
| Host | Objaw | Co daje | Co zrobić |
|---|---|---|---|
| `www.iea.org` | HTTP 403 mimo dodania do listy domen | IEA Global EV Outlook 2026 (raport CC BY 4.0, dane na licencji IEA innej niż CC) | sprawdzić, czy blokuje automatyczne pobieranie; ewentualnie pobrać ręcznie i podać plik |
| `www.ochp.eu` | połączenie resetowane mimo dodania do listy | strona OCHP; specyfikacja jest już z GitHuba | prawdopodobnie strona nieczynna; nic nie robić |
| `eur-lex.europa.eu` (od 2026-11-18) | HTTP 202 z `x-amzn-waf-action: challenge` (zapora CloudFront), także przez ELI `data.europa.eu/eli/…`; `publications.europa.eu` (CELLAR/SPARQL) odrzucony przez proxy | sprawdzenie, czy istnieje zmiana MID 2026/706 (MI-011, liczniki EVSE) — wg analizy pack-ev; jeśli tak, `ev-compliance-expert/references/metrologia.md` jest nieaktualny dla liczników DC; nowe akty UE z fali 3 | sprawdzić ręcznie w przeglądarce i podać plik HTML (SHA-256 policzymy) albo ponowić później; ewentualnie dodać `publications.europa.eu` do listy hostów |
| `commission.europa.eu` | połączenie odrzucone przez proxy | nota prawna Komisji: warunki ponownego wykorzystania danych Eurostatu i EAFO | dodać host; potem zastąpić „[niesprawdzone]” w `sources/eu-dane.yaml` |

Pełna lista zablokowanych hostów: `sources/niedostepne.yaml`, sekcja `hosty_zablokowane`.

## Źródła do przejrzenia (hosty działają)
- **Płatności kartą (D09.03):** polska ustawa o usługach płatniczych (transpozycja PSD2 art. 75–76, isap.sejm.gov.pl),
  rozporządzenie delegowane (UE) 2018/389 (SCA, wyjątki dla terminali bezobsługowych), EUR-Lex. Dziś skill
  `ev-billing-tariff-expert` opiera blokadę środków tylko na PSD2; PCI DSS to norma branżowa (sprawdzić dostępność).
- **Gireve OCPI 2.2.1 Implementation Guide V1.6** (www.gireve.com/download/): zasady Gireve jako huba OCPI. Licencji w
  dokumencie nie znaleziono; pobrany, nieopracowany.
- **Hubject Dynamic Pricing — Functional Guide** (support.hubject.com) i dokumentacja OpenAPI OICP 2.3.
- **CEPiK w dane.gov.pl:** rejestracje pojazdów w PL, dokładniejsze niż Eurostat (część wartości Eurostatu dla PL ma
  flagę „i”, czyli jest uzupełniona z innych źródeł).
- **Specyfikacja usługi sieciowej EIPA w BIP UDT** (art. 42 ust. 9 ustawy o elektromobilności): na bip.udt.gov.pl nie
  znaleziono. Na razie zostaje `EIPA-API` z eipa.udt.gov.pl.
- **Glosariusz Eurostatu:** definicja kategorii „Electricity” (czy to dokładnie BEV).
- **Instrukcja obsługi EIPA** (EIPA-instrukcja-obslugi-1205.pdf): pobrana, ale jeszcze nieprzejrzana.
- **EAFO:** pozostałe pliki CSV dla PL (wzrost, punkty DC, HDV). Przy pierwszym pobraniu serwer zwrócił 429, więc
  trzeba je pobierać z odstępami.
