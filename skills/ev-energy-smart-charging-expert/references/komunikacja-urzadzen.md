# Komunikacja z urządzeniami w obiekcie: liczniki, falowniki, magazyny (SunSpec; Modbus, MQTT, M-Bus/DLMS, CAN)

Źródła: definicje modeli SunSpec z repozytorium SunSpec Alliance `github.com/sunspec/models` (commit `90b4a33`, licencja
Apache 2.0 `[SUNSPEC-LIC]`): schemat modelu `[SUNSPEC-SCHEMA]`, model 1 `[SUNSPEC-M1]`, liczniki 201 i 203
`[SUNSPEC-M201]` `[SUNSPEC-M203]`, DER 701, 702, 704, 713 `[SUNSPEC-M701]` `[SUNSPEC-M702]` `[SUNSPEC-M704]`
`[SUNSPEC-M713]`, bateria 802 `[SUNSPEC-M802]`; MQTT 5.0 (OASIS Standard, 2019) `[MQTT5]` i MQTT 3.1.1 z erratą 01
(OASIS Standard Incorporating Approved Errata 01, 2015) `[MQTT311]` (`sources/oasis-mqtt.yaml`); OCPP 2.0.1 i 2.1
część 2 `[201-P2]` `[21-P2]` w miejscach, gdzie OCPP mówi o protokołach obiektu. Zdania **Wniosek** to rekomendacje.

**Najpierw ograniczenie.** Specyfikacji Modbus (Modbus Organization), dokumentów SunSpec opisujących mapowanie modeli na
rejestry Modbus (sunspec.org), M-Bus i DLMS/COSEM oraz CAN (ISO 11898) nie da się sprawdzić: strony wydawców odrzucają
pobieranie automatyczne albo są zablokowane, a część norm jest płatna (sekcja 10). Ten plik opisuje **model danych**
SunSpec, czyli co urządzenie wystawia i jak to nazywa, oraz **MQTT** jako transport komunikatów (sekcja 7). Nie
opisuje transportu Modbus, M-Bus/DLMS ani CAN: adresów rejestrów, kodów funkcji i ramek.

Pliki JSON SunSpec nie mają numerów sekcji. Znacznik wskazuje cały plik modelu, a nazwę punktu (np. `TotWhImp`) podaję w
tekście. Sprawdzasz ją w pliku, w polu `name`.

## Spis treści
1. Gdzie to się styka z OCPP
2. Budowa modelu SunSpec
3. Model 1: identyfikacja urządzenia
4. Liczniki (201, 203): pomiar przyłącza do równoważenia mocy
5. Falownik i DER (701, 702, 704)
6. Magazyn energii (713, 802)
7. MQTT: transport komunikatów między urządzeniami a EMS
8. Wnioski dla EMS i równoważenia mocy
9. Rozbieżności i luki w modelach i dokumentach
10. Czego nie da się sprawdzić

## 1. Gdzie to się styka z OCPP
- OCPP nie definiuje komunikacji z licznikiem, falownikiem ani EMS w obiekcie. System zewnętrzny łączy się ze stacją
  „with any protocol that is supported by the Charging Station for this purpose, like Modbus, EEBUS, and even OCPP”.
  Stacja zapisuje taki limit jako profil `ChargingStationExternalConstraints` `[201-P2 K §2.4]`. Co dalej robi stacja
  i CSMS (K11–K13, `NotifyChargingLimitRequest`), opisuje `references/sterowanie-i-topologie.md`, sekcja 3.
- OCPP 2.1 (K27, EMS i lokalna generacja): gdy system zewnętrzny podaje limit protokołem innym niż OCPP („e.g.
  ModBus”), stacja może go odwzorować jako profil `Absolute` wymieniany przy każdej zmianie albo jako profil `Dynamic`
  z jednym okresem i `operationMode = ExternalLimits`. Wybór należy do implementacji stacji `[21-P2 K27]`. Sterowanie
  zewnętrzne przy V2X (Q05, Q06) opisuje `references/v2x-der-ocpp21.md`, sekcja 7.
- OCPP 2.1 przy sterowaniu DER wymienia za IEEE 1547 „IEEE 1815 DNP3 and SunSpec Modbus” jako standardowe interfejsy.
  Nie odwołuje się do nich dalej, ale nie wyklucza ich między operatorem sieci a CSO `[21-P2 R §2.1]`.
  Interfejsem CSO–stacja jest OCPP `[21-P2 R §1]`.
- Jednostki i fazy limitu po stronie OCPP (`W` łącznie, `A` na fazę): `references/profile-ocpp.md`, sekcja 5.

**Wniosek:** odczyt licznika i falownika przez Modbus/SunSpec to sprawa stacji, Local Controllera albo EMS. Do CSMS
trafia już wynik: profil zewnętrzny i zgłoszenie OCPP. Specyfikacje OCPP nie mówią, jak często czytać licznik ani jak
liczyć limit z pomiaru.

## 2. Budowa modelu SunSpec `[SUNSPEC-SCHEMA]`
- Model ma liczbowe `id` (od 1 do 65535) i grupę główną (`group`). Grupa ma typ `group` albo `sync`, liczbę powtórzeń
  `count` (domyślnie 1), listę punktów i podgrup.
- Punkt ma wymagane `name`, `type` i `size` oraz opcjonalne `sf` (współczynnik skali), `units`, `access`, `mandatory`,
  `static`, `symbols` (wartości wyliczeń i bitów) i opisy.
- Typy punktów: `int16`, `int32`, `int64`, `raw16`, `uint16`, `uint32`, `uint64`, `acc16`, `acc32`, `acc64`,
  `bitfield16`, `bitfield32`, `bitfield64`, `enum16`, `enum32`, `float32`, `float64`, `string`, `pad`, `ipaddr`,
  `ipv6addr`, `eui48`, `sunssf`, `count`.
- `access`: `R` albo `RW`, domyślnie `R`. `mandatory`: `M` albo `O`, domyślnie `O`. `static`: `D` albo `S`, domyślnie
  `D`.
- `sf` to liczba od −10 do 10 albo nazwa punktu typu `sunssf`. Tak jest w modelach: `W` ma `sf = W_SF`
  `[SUNSPEC-M203]`.
- **Czego schemat nie określa:** jak przeliczyć wartość ze współczynnikiem skali, co znaczą litery `D`/`S`, w jakich
  jednostkach jest `size` i jak oznacza się punkt niezaimplementowany. To definiuje dokument SunSpec spoza
  repozytorium (sekcja 10). **Wniosek:** w modelu 1 punkt `Md` ma `size = 16` i opis „32 chars” `[SUNSPEC-M1]`, co
  pasuje do rejestrów 16-bitowych. To jednak wniosek z jednego pola, a nie reguła ze specyfikacji.

## 3. Model 1: identyfikacja urządzenia `[SUNSPEC-M1]`
- Opis grupy: „All SunSpec compliant devices must include this as the first model”.
- Punkty obowiązkowe (`M`): `ID` (stała 1), `L` (długość modelu), `Mn` (producent: „Well known value registered with
  SunSpec for compliance”), `Md` (model), `SN` (numer seryjny). `Opt` i `Vr` (wersja) są opcjonalne.
- `DA` (RW) to „Modbus device address”. Według pola `detail` jest obowiązkowy dla urządzeń SunSpec RTU, które muszą
  obsługiwać wartości 1–247.

**Wniosek:** przy uruchomieniu obiektu zapisuj `Mn`, `Md`, `SN` i `Vr` każdego urządzenia w konfiguracji EMS lub stacji.
Wymiana licznika albo falownika zmienia wtedy dane identyfikacyjne, co pozwala wykryć urządzenie, którego model
nie był sprawdzony.

## 4. Liczniki (201, 203): pomiar przyłącza do równoważenia mocy
- Model 201 to licznik jednofazowy („single phase (AN or AB) meter”) `[SUNSPEC-M201]`, a model 203 trójfazowy w
  gwiazdę („wye-connect three phase (abcn) meter”) `[SUNSPEC-M203]`.
- Obowiązkowe w 203: prąd całkowity `A` i prądy faz `AphA`, `AphB`, `AphC`; napięcia `PhV`, `PhVphA`–`PhVphC`, `PPV`,
  `PhVphAB`–`PhVphCA`; `Hz`; moc czynna całkowita `W` (`int16`, W); energia `TotWhExp` i `TotWhImp` (`acc32`, Wh);
  flagi zdarzeń `Evt`. Wspólne współczynniki skali: `A_SF`, `V_SF`, `W_SF`, `TotWh_SF` `[SUNSPEC-M203]`.
- **Opcjonalne w 203** są moce czynne faz `WphA`–`WphC`, moce pozorna i bierna, współczynnik mocy i energie fazowe
  `[SUNSPEC-M203]`. W modelu 201 obowiązkowe są `A`, `AphA`, `Hz`, `W`, `W_SF`, `TotWhExp`, `TotWhImp`, a napięcie
  `PhV` jest opcjonalne `[SUNSPEC-M201]`.
- Flagi `Evt` w 203 obejmują m.in. `M_EVENT_Power_Failure`, `M_EVENT_Under_Voltage`, `M_EVENT_Over_Current`,
  `M_EVENT_Over_Voltage`, `M_EVENT_Missing_Sensor` `[SUNSPEC-M203]`.
- Model 203 **nie określa znaku** `W` (opis: „Total Real Power”) ani kierunku import/eksport względem punktu
  pomiaru. Energię rozdziela na `TotWhImp` („Total Real Energy Imported”) i `TotWhExp` `[SUNSPEC-M203]`.

**Wniosek:**
- do limitu przyłącza w `A` na fazę (OCPP AC) potrzebujesz prądów fazowych, a te są w 203 obowiązkowe. Moc fazowa
  `WphX` jest opcjonalna, więc nie zakładaj jej bez sprawdzenia konkretnego urządzenia;
- znak `W` i strona przyłącza (sieć czy obiekt) ustalasz przy uruchomieniu, np. testem z obciążeniem o znanym
  kierunku, i zapisujesz w konfiguracji. Model tego nie rozstrzyga;
- `M_EVENT_Missing_Sensor` albo `M_EVENT_Power_Failure` to sygnał, że pomiar nie nadaje się do sterowania. Wtedy
  stacja albo EMS przechodzi na bezpieczny limit stały (por. `ChargingStationMaxProfile` w
  `references/profile-ocpp.md`, sekcja 7).

## 5. Falownik i DER (701, 702, 704)
- **701 DER AC Measurement** `[SUNSPEC-M701]`:
  - `W`: „Active power is positive for DER generation and negative for absorption”. Znak współczynnika mocy „should be
    the sign of active power”;
  - energia rozdzielona na `TotWhInj` (oddana, kwadranty 1 i 4) i `TotWhAbs` (pobrana, kwadranty 2 i 3), typ `uint64`;
  - stan: `St` (`OFF`, `ON`), `InvSt` (m.in. `RUNNING`, `THROTTLED`, `FAULT`, `STANDBY`), `ConnSt` (`DISCONNECTED`,
    `CONNECTED`), alarmy `Alrm`;
  - ograniczenie mocy: `ThrotPct` (procent mocy maksymalnej) i `ThrotSrc` (źródło, m.in. `MAX_W`, `FIXED_W`,
    `VOLT_WATT`, `FREQ_WATT`, `SCHEDULED`, `DERATED`);
  - moce i napięcia faz `WL1`–`WL3`, `VL1`–`VL3`. W 701 wszystkie punkty pomiarowe są opcjonalne, a obowiązkowe są
    tylko `ID`, `L` i `ACType`. W 704 obowiązkowe są tylko `ID` i `L`.
- **702 DER Capacity** `[SUNSPEC-M702]`: znamionowe `WMaxRtg`, `WChaRteMaxRtg`, `WDisChaRteMaxRtg` (tylko odczyt) oraz
  nastawy `WMax`, `WChaRteMax`, `WDisChaRteMax` (RW), opisane jako ustawienia korygujące wartości znamionowe.
- **704 DER AC Controls** `[SUNSPEC-M704]` (wszystkie punkty sterujące opcjonalne):
  - limit mocy maksymalnej w procentach: `WMaxLimPctEna`, `WMaxLimPct`;
  - zadana moc czynna: `WSetEna`, `WSetMod` (`W_MAX_PCT` albo `WATTS`), `WSet` (`int32`, W), `WSetPct`. Komentarz w
    modelu: „Set Active Power Level (may be negative for charging)”;
  - każda nastawa ma **powrót po czasie** (reversion): wartość zapasową (`…Rvrt`), czas (`…RvrtTms`, s), pozostały czas
    (`…RvrtRem`) i włącznik (`…EnaRvrt`);
  - rampa `WRmp` (`%Max/Sec`), moc bierna `VarSet…`, współczynnik mocy `PFWInj…`/`PFWAbs…`, `AntiIslEna`.

**Wniosek:**
- falownik i licznik przyłącza mają w SunSpec **różnie opisany znak mocy**: 701 określa `W` jako dodatnie przy
  generacji, a 203 znaku nie określa. W EMS sprowadzaj obie wielkości do jednej konwencji, zanim policzysz moc dostępną
  dla ładowania;
- nastawę falownika ustawianą z EMS ustawiaj z czasem powrotu (`WMaxLimPctRvrtTms` albo `WSetRvrtTms`). Dzięki temu po
  utracie łączności falownik sam wraca do wartości zapasowej. To ten sam wzorzec co `maxOfflineDuration` w OCPP 2.1
  (`references/v2x-der-ocpp21.md`, sekcja 11).

## 6. Magazyn energii (713, 802)
- **713 DER Storage Capacity** `[SUNSPEC-M713]`: `WHRtg` (energia znamionowa), `WHAvail` z definicją „WHAvail = WHRtg *
  SoC * SoH”, `SoC`, `SoH`, `Sta` (`OK`, `WARNING`, `ERROR`). „SOC shall be fixed to 0% for DER without storage
  capabilities”.
- **802 Battery Base Model** `[SUNSPEC-M802]`:
  - obowiązkowe są m.in.: `AHRtg`, `WHRtg`, `WChaRteMax`, `WDisChaRteMax` („Nameplate Max Charge/Discharge Rate”, W DC), `SoC`,
    `LocRemCtl` (`REMOTE` = 0, `LOCAL` = 1; „Maps to DRCC.LocRemCtl in IEC 61850”), `Typ`, `State`, zdarzenia `Evt1`,
    napięcie `V`, prąd `A`, moc `W`, `AlmRst`, `SetOp` (`CONNECT`, `DISCONNECT`) i `SetInvState`;
  - rezerwy SoC ustawiane z zewnątrz (RW, opcjonalne): `SoCRsvMin`, `SocRsvMax`, w procentach `WHRtg`;
  - sygnały życia: `Hb` (bateria) i `CtrlHb` (sterownik, RW), opisane jako „incremented every second with periodic
    resets to zero”;
  - chwilowe limity prądu `AChaMax` i `ADisChaMax` (zawsze bez znaku). Gdy ich brak, bateria musi mieć `VMax` i
    `VMin`, i odwrotnie.

**Wniosek:**
- energię, którą magazyn może oddać na ładowanie, licz z `WHAvail` (713), gdy jest dostępny. W przeciwnym razie z `WHRtg`
  i `SoC` pomniejszonych o rezerwę `SoCRsvMin`, nie z samego `SoC`;
- przed sterowaniem sprawdź `LocRemCtl`. W trybie `LOCAL` sterowanie z EMS nie powinno działać (to wniosek z nazwy i
  odwzorowania na IEC 61850, model nie opisuje zachowania);
- `CtrlHb` daje baterii sposób wykrycia utraty sterownika. Model nie mówi jednak, co bateria ma wtedy zrobić.

## 7. MQTT: transport komunikatów między urządzeniami a EMS
Źródła: MQTT 5.0 `[MQTT5]` i MQTT 3.1.1 z erratą 01 `[MQTT311]`. Gdy nie piszę inaczej, opis dotyczy 5.0, a różnice
3.1.1 podaję osobno. Identyfikatory wymagań w nawiasach, np. (MQTT-3.1.2-4), to oznaczenia z MQTT 5.0. W 3.1.1 te
same reguły mają często inne numery. Znacznik wskazuje sekcję, w której stoi wymaganie. MQTT 3.1.1 jest też normą ISO/IEC 20922:2016 `[MQTT5 §1.8.1]`; tekstu ISO nie
porównywałem.

### 7.1 Role i model publish/subscribe
- **Client** otwiera połączenie sieciowe do serwera, publikuje komunikaty aplikacyjne, subskrybuje komunikaty, które
  chce odbierać, wypisuje się z subskrypcji i zamyka połączenie. **Server** pośredniczy między klientami, które
  publikują, a klientami, które subskrybują: przyjmuje połączenia i komunikaty, obsługuje subskrypcje i przekazuje
  komunikaty pasujące do subskrypcji `[MQTT5 §1.2]`. Oba wydania mówią „Server”. Słowo „broker” w ich tekście nie
  występuje.
- Komunikat aplikacyjny niesie dane (payload), QoS, właściwości i nazwę tematu (Topic Name). Subskrypcja to filtr
  tematów (Topic Filter) i maksymalny QoS, związana z jedną sesją `[MQTT5 §1.2]`.
- Subskrypcje współdzielone (Shared Subscription: komunikat trafia tylko do jednej z sesji) są nowe w 5.0. We
  wcześniejszych wersjach wszystkie subskrypcje są niewspółdzielone `[MQTT5 §1.2]` `[MQTT5 §4.8]`.
- Transport: MQTT wymaga uporządkowanego, bezstratnego strumienia bajtów w obu kierunkach. Komentarz nienormatywny
  wymienia TCP/IP, TLS i WebSocket. Porty TCP 8883 (TLS) i 1883 (bez TLS) są zarejestrowane w IANA. Transport
  bezpołączeniowy, np. UDP, sam w sobie się nie nadaje `[MQTT5 §4.2]` `[MQTT311 §4.2]`.

### 7.2 QoS: gwarancje dostarczenia
- QoS dotyczy jednego odcinka, od nadawcy do odbiorcy. Klient i serwer mogą być jednym i drugim. Serwer dostarcza
  komunikat każdemu subskrybentowi osobno, a QoS na wyjściu może być inny niż na wejściu `[MQTT5 §4.3]`.
- **QoS 0 (at most once):** odbiorca nie odpowiada, nadawca nie ponawia. Komunikat dociera raz albo wcale
  `[MQTT5 §4.3.1]`.
- **QoS 1 (at least once):** PUBLISH ma Packet Identifier i jest potwierdzany pakietem PUBACK. Po wysłaniu PUBACK
  odbiorca traktuje kolejny PUBLISH z tym samym identyfikatorem jako nowy komunikat (MQTT-4.3.2-5) `[MQTT5 §4.3.2]`.
  Duplikaty są więc możliwe.
- **QoS 2 (exactly once):** „for use when neither loss nor duplication of messages are acceptable”, kosztem większego
  narzutu. Potwierdzenie ma dwa kroki: PUBREC, potem PUBREL i PUBCOMP `[MQTT5 §4.3.3]`.
- QoS komunikatu dostarczonego subskrybentowi to minimum z QoS publikacji i maksymalnego QoS przyznanego przez serwer
  (MQTT-3.8.4-8) `[MQTT5 §3.8.4]`.
- Ponowne wysłanie niepotwierdzonych PUBLISH (QoS > 0) i PUBREL jest wymagane tylko po ponownym połączeniu z
  Clean Start = 0 i istniejącą sesją. W innym momencie ponawiać nie wolno (MQTT-4.4.0-1) `[MQTT5 §4.4]`.
- Kolejność: przy subskrypcjach niewspółdzielonych serwer domyślnie traktuje każdy temat jako uporządkowany (Ordered
  Topic). Komunikaty od jednego klienta, w jednym temacie i z tym samym QoS, przekazuje w kolejności otrzymania
  (MQTT-4.6.0-5, MQTT-4.6.0-6) `[MQTT5 §4.6]`.
- Przykład z samego standardu (nienormatywny): system odczytu liczników energii może używać QoS 1, by chronić odczyty
  przed utratą w sieci `[MQTT5 §4.1.2]`.

**Wniosek:**
- cykliczny pomiar przyłącza wysyłaj z QoS 0 albo 1. Kolejny odczyt i tak zastąpi poprzedni, a EMS musi sam ocenić
  świeżość danych, bo QoS nie mówi nic o wieku komunikatu;
- polecenie (limit, nastawa) wysyłaj z QoS 1 i z treścią, której powtórzenie niczego nie psuje, np. wartość
  bezwzględna zamiast „zmniejsz o”. QoS 2 wybierz tylko wtedy, gdy duplikat byłby szkodliwy i obie strony go obsługują.

### 7.3 Komunikaty zachowane (retained)
- Gdy klient wyśle PUBLISH z RETAIN = 1, serwer zastępuje poprzedni zachowany komunikat w tym temacie i przechowuje
  nowy dla przyszłych subskrybentów (MQTT-3.3.1-5). Pusty payload usuwa zachowany komunikat (MQTT-3.3.1-6)
  `[MQTT5 §3.3.1.3]` `[MQTT311 §3.3.1.3]`.
- Zachowany komunikat z QoS 0 serwer SHOULD przechować, ale MAY go w każdej chwili odrzucić. W 5.0 zachowany komunikat
  może też wygasnąć `[MQTT5 §3.3.1.3]`.
- Tylko w 5.0: opcja subskrypcji Retain Handling (0: wysyłaj zachowane, 1: tylko przy nowej subskrypcji, 2: nie
  wysyłaj) i Retain As Published `[MQTT5 §3.3.1.3]`.
- Zachowane komunikaty nie należą do stanu sesji i nie znikają, gdy sesja się kończy `[MQTT5 §4.1]`
  `[MQTT311 §3.1.2.4]`. Komentarz nienormatywny: przydają się, gdy wydawca publikuje stan nieregularnie. Nowy
  subskrybent dostaje wtedy od razu ostatni stan `[MQTT5 §3.3.1.3]`.

**Wniosek:** stan urządzenia (online/offline, tryb pracy, konfigurację) publikuj jako komunikat zachowany. Polecenia
sterujące z flagą RETAIN są ryzykowne: urządzenie po restarcie dostanie ostatni zachowany limit, nawet bardzo stary.
Jeśli już go używasz, w 5.0 ustaw Message Expiry Interval (sekcja 7.4), a w 3.1.1 dodaj znacznik czasu w payloadzie.

### 7.4 Sesja, Clean Start i wygasanie
- Stan sesji po stronie serwera obejmuje: samo istnienie sesji, subskrypcje, niepotwierdzone komunikaty QoS 1 i 2,
  komunikaty QoS 1 i 2 czekające na wysłanie (opcjonalnie także QoS 0) oraz, w 5.0, komunikat Will z opóźnieniem.
  Klient przechowuje swoje niepotwierdzone komunikaty QoS 1 i 2 `[MQTT5 §4.1]`.
- **MQTT 3.1.1, Clean Session:** przy wartości 1 sesja trwa tyle, co połączenie. Przy 0 serwer wznawia sesję
  identyfikowaną przez Client Identifier, a po rozłączeniu przechowuje komunikaty QoS 1 i 2 pasujące do subskrypcji
  (MQTT-3.1.2-5) `[MQTT311 §3.1.2.4]`. Jak długo, standard nie określa. Komentarz nienormatywny mówi tylko o limitach
  pamięci i politykach administracyjnych, np. maksymalnym czasie przechowywania stanu `[MQTT311 §4.1]`.
- **MQTT 5.0, Clean Start i Session Expiry Interval:** Clean Start = 1 odrzuca istniejącą sesję (MQTT-3.1.2-4). Przy 0
  serwer wznawia sesję albo tworzy nową `[MQTT5 §3.1.2.4]`. Session Expiry Interval podaje się w sekundach. Brak
  albo 0 oznacza koniec sesji razem z połączeniem, 0xFFFFFFFF sesję, która nie wygasa. Przy wartości > 0 stan jest
  przechowywany po rozłączeniu (MQTT-3.1.2-23) `[MQTT5 §3.1.2.11.2]`.
- Odpowiedniki według komentarza nienormatywnego w 5.0: Clean Start = 1 z Session Expiry Interval = 0 odpowiada
  CleanSession = 1 z 3.1.1, a Clean Start = 0 bez Session Expiry Interval odpowiada CleanSession = 0. Klient z
  przerywaną łącznością może ustawić krótki Session Expiry Interval. Jeśli nie wróci przed wygaśnięciem, komunikaty
  przepadają `[MQTT5 §3.1.2.11.2]`.
- **Message Expiry Interval (tylko 5.0):** właściwość PUBLISH, czas życia komunikatu w sekundach. Jeśli upłynie, zanim
  serwer zacznie przekazywać komunikat subskrybentowi, serwer usuwa jego kopię dla tego subskrybenta (MQTT-3.3.2-5).
  Bez tej właściwości komunikat nie wygasa `[MQTT5 §3.3.2.3.3]`. W tekście MQTT 3.1.1 z erratą nie ma wygasania
  sesji ani komunikatów: słowo „expiry” w nim nie występuje `[MQTT311]`.
- **Kody przyczyny (tylko 5.0):** CONNACK, PUBACK, PUBREC, PUBREL, PUBCOMP, DISCONNECT i AUTH niosą jednobajtowy
  Reason Code, a SUBACK i UNSUBACK listę takich kodów. Wartości poniżej 0x80 oznaczają sukces, od 0x80 wzwyż błąd
  `[MQTT5 §2.4]`. MQTT 3.1.1 nie ma Reason Code. CONNACK niesie kod odpowiedzi połączenia (Connect Return code)
  `[MQTT311 §3.2.2.3]`, a SUBACK listę kodów odpowiedzi dla filtrów tematów `[MQTT311 §3.9.3]`.

**Wniosek:** urządzenie, które ma odebrać polecenie wysłane podczas jego przerwy w łączności, potrzebuje sesji
trwałej (3.1.1: CleanSession = 0, w 5.0 Session Expiry Interval > 0) i subskrypcji z QoS ≥ 1. Do tego w 5.0 polecenie
z Message Expiry Interval krótszym niż czas, po którym limit traci sens. Pamiętaj, że w sesji czekają komunikaty, nie
tylko ostatni stan.

### 7.5 Keep Alive i Will: wykrywanie utraty urządzenia
- **Keep Alive** to liczba sekund (16 bitów): najdłuższy dopuszczalny odstęp między pakietami wysyłanymi przez
  klienta. Gdy klient nie ma nic do wysłania, wysyła PINGREQ (MQTT-3.1.2-20). Jeśli serwer nie dostanie od klienta
  żadnego pakietu w ciągu 1,5 × Keep Alive, zamyka połączenie tak, jakby padła sieć (MQTT-3.1.2-22). Wartość 0
  wyłącza mechanizm. Maksimum to 18 h 12 min 15 s, a typowa wartość według komentarza nienormatywnego to „a few
  minutes” `[MQTT5 §3.1.2.10]` `[MQTT311 §3.1.2.10]`. Tylko w 5.0 serwer może podać w CONNACK własny Server Keep
  Alive, którego klient musi użyć (MQTT-3.1.2-21) `[MQTT5 §3.1.2.10]`.
- **Will Message** to komunikat, który serwer publikuje po zamknięciu połączenia, gdy nie zostało zamknięte normalnie
  `[MQTT5 §1.2]`. Klient podaje go w CONNECT: Will Flag, Will QoS, Will Retain, Will Topic i treść (w 5.0 pole Will
Payload, w 3.1.1 Will Message). Przykładowe
  sytuacje: błąd wejścia/wyjścia lub sieci, brak komunikacji w czasie Keep Alive, zamknięcie połączenia przez klienta
  bez DISCONNECT (w 5.0: bez DISCONNECT z kodem 0x00), zamknięcie przez serwer (w 3.1.1: z powodu błędu protokołu).
  Po DISCONNECT (w 5.0 z kodem 0x00) serwer usuwa Will bez publikacji `[MQTT5 §3.1.2.5]` `[MQTT311 §3.1.2.5]`.
- Will Retain = 1 każe opublikować Will jako komunikat zachowany (MQTT-3.1.2-15) `[MQTT5 §3.1.2.7]`.
- Serwer SHOULD opublikować Will niezwłocznie. Przy awarii albo wyłączeniu serwera MAY to odłożyć do ponownego
  uruchomienia `[MQTT5 §3.1.2.5]` `[MQTT311 §3.1.2.5]`.
- Tylko w 5.0: **Will Delay Interval** opóźnia publikację Will. Jeśli klient połączy się ponownie przed jego upływem,
  serwer Will nie wysyła (MQTT-3.1.3-9) `[MQTT5 §3.1.3.2.2]`. DISCONNECT z kodem 0x04 (Disconnect with Will Message)
  kończy połączenie z publikacją Will `[MQTT5 §3.1.2.5]`.

**Wniosek:**
- wzorzec stanu łączności: urządzenie po połączeniu publikuje w swoim temacie statusu zachowany komunikat „online”, a
  jako Will z Will Retain = 1 ustawia „offline” w tym samym temacie. EMS subskrybuje te tematy i przy „offline”
  przechodzi na bezpieczny limit stały (sekcje 4 i 8);
- utratę urządzenia wykryjesz najwcześniej po 1,5 × Keep Alive, w 5.0 jeszcze plus Will Delay Interval. Dobierz Keep
  Alive do tego, jak szybko EMS musi zareagować;
- Will nie zastępuje kontroli świeżości pomiaru: przy awarii serwera publikacja może się opóźnić, a urządzenie może
  być połączone i wysyłać stare albo błędne wartości.

### 7.6 Bezpieczeństwo: co jest normatywne, a co nie
- **Normatywne (tylko 5.0):** implementacje klienta i serwera SHOULD oferować uwierzytelnianie, autoryzację i
  bezpieczną komunikację, np. opisane w rozdziale 5. Zastosowania w infrastrukturze krytycznej i z danymi osobowymi
  są „strongly advised” z nich korzystać `[MQTT5 §1.6]`. W 3.1.1 odpowiednika tego zdania nie znalazłem.
- **Rozdział 5 jest nienormatywny w obu wydaniach.** 5.0 ma tytuł „Security (non-normative)” i mówi, że daje ogólne
  wskazówki, by nie ograniczać wyboru. Dobór technologii bezpieczeństwa należy do implementującego `[MQTT5 §5.1]`.
  3.1.1: „provided for guidance only and is Non Normative”. MQTT jako protokół transportowy dotyczy tylko przesyłania
  komunikatów, a zabezpieczenia zapewnia implementujący, „commonly” przez TLS `[MQTT311 §5.1]`.
- TLS w obu wydaniach to odwołanie do RFC 5246. Serwer z TLS powinien używać portu TCP 8883 `[MQTT5 §5.1]`
  `[MQTT311 §5.1]`. Status tego zalecenia w 3.1.1: sekcja 9.
- **Uwierzytelnianie klienta:** CONNECT ma pola User Name i Password, a ich użycie zależy od implementacji (własny
  mechanizm, LDAP, tokeny OAuth). Przesyłanie danych uwierzytelniających jawnym tekstem naraża na ataki
  man-in-the-middle i powtórzenia. Serwer może uwierzytelnić klienta certyfikatem TLS `[MQTT5 §5.4.1]`. 5.0 pozwala
  wysłać hasło bez nazwy użytkownika, czego 3.1.1 nie dopuszczał `[MQTT5 §3.1.2.9]`. Tylko 5.0 ma uwierzytelnianie
  rozszerzone (pakiety AUTH, challenge/response) `[MQTT5 §4.12]`.
- **Autoryzacja:** serwer powinien sprawdzić, czy klient może używać danego Client Identifier, bo identyfikator daje
  dostęp do stanu sesji. Powinien też ograniczać publikację i subskrypcję tematów, zwłaszcza filtrów o szerokim
  zakresie, takich jak `#` `[MQTT5 §5.4.2]`.
- **Uwierzytelnienie serwera:** protokół nie jest symetryczny. Przy podstawowym uwierzytelnianiu klient nie ma jak
  uwierzytelnić serwera. Może to zrobić certyfikatem serwera w TLS (z SNI, gdy kilka nazw dzieli adres IP) albo
  uwierzytelnianiem rozszerzonym 5.0 `[MQTT5 §5.4.3]`.
- **Poufność:** TLS może szyfrować transmisję, ale istnieją zestawy szyfrów z szyfrowaniem NULL, których należy
  unikać. Szyfrowanie samego payloadu nie chroni nazwy tematu `[MQTT5 §5.4.5]` `[MQTT311 §5.4.5]`.
- Implementacje z TLS powinny sprawdzać, czy certyfikat odpowiada nazwie hosta. Mogą sprawdzać CRL i OCSP
  `[MQTT5 §5.4.7]`. Profile bezpieczeństwa (przykład warstw): komunikacja jawna, sieć zabezpieczona (VPN), transport
  zabezpieczony TLS, profile branżowe `[MQTT5 §5.4.12]`.

**Wniosek:** standard nie wymusza TLS ani żadnej metody uwierzytelniania. W specyfikacji projektu albo umowie z
dostawcą zapisz więc wprost: TLS na porcie 8883, weryfikacja certyfikatu serwera przez urządzenie, uwierzytelnienie
urządzenia (certyfikat klienta albo dane w CONNECT, nigdy jawnym tekstem bez TLS) i lista dostępu do tematów dla
każdego Client Identifier. Urządzenie w obiekcie nie powinno móc subskrybować `#`.

### 7.7 Czego MQTT nie określa
- **Treści komunikatu:** „The content and format of the data is application specific” `[MQTT5 §3.3.3]`. 5.0 dodaje
  tylko Payload Format Indicator (nieokreślone bajty albo UTF-8) i Content Type, którego wartość ustalają aplikacja
  wysyłająca i odbierająca `[MQTT5 §3.3.2.3.2]` `[MQTT5 §3.3.2.3.9]`.
- **Struktury tematów:** standard określa tylko składnię. Separator poziomów to `/`, `#` pasuje do dowolnej liczby
  poziomów, `+` do jednego `[MQTT5 §4.7.1.1]` `[MQTT5 §4.7.1.2]` `[MQTT5 §4.7.1.3]`. Wielkość liter ma znaczenie, a
  temat może zdefiniować administrator albo serwer może go utworzyć przy pierwszym użyciu `[MQTT5 §4.7.3]`. Tematy
  zaczynające się od `$` nie pasują do filtrów zaczynających się od wieloznacznika. `$SYS/` to według komentarza
  nienormatywnego przyjęty zwyczajowo prefiks informacji serwera `[MQTT5 §4.7.2]`.
- MQTT nie definiuje więc tematów ani formatu danych dla stacji ładowania, liczników, falowników czy magazynów: nazw,
  jednostek, znaku mocy, znaczników czasu. W źródłach z rejestru takiego profilu nie ma.

**Wniosek:** schemat tematów i payloadu ustalasz w projekcie albo bierzesz z dokumentacji producenta. Zapisz w nim
jednostki, znak mocy (por. sekcje 4 i 5), znacznik czasu pomiaru i wersję schematu. Nazwy punktów SunSpec (sekcje
3–6) mogą posłużyć jako nazwy pól, ale to wybór projektu, a nie reguła SunSpec ani MQTT.

## 8. Wnioski dla EMS i równoważenia mocy
- **Wniosek:** minimalny zestaw do równoważenia mocy na przyłączu z PV i magazynem: prądy fazowe i `W` z licznika
  przyłącza (201/203), `W` z falownika (701), `SoC` i limity mocy magazynu (713/802), stan łączności każdego
  urządzenia. Wynik przekazujesz stacji jako limit zewnętrzny albo CSMS-owi jako dane do profili
  (`references/sterowanie-i-topologie.md`, sekcje 1–3).
- **Wniosek:** przy każdym punkcie sprawdzaj, czy jest `M` czy `O`. Model SunSpec gwarantuje tylko punkty obowiązkowe,
  a w 701 i 704 prawie wszystko jest opcjonalne `[SUNSPEC-M701]` `[SUNSPEC-M704]`.
- **Wniosek:** brak odczytu z licznika traktuj jak awarię pomiaru, a nie jak zero poboru. Zero dałoby całą moc
  przyłącza do ładowania.
- **Wniosek:** gdy pomiary i polecenia idą przez MQTT, stan łączności każdego urządzenia bierz z Will i Keep Alive, a
  świeżość pomiaru ze znacznika czasu w payloadzie. QoS i sesja tego nie zapewniają (sekcje 7.2 i 7.5).

## 9. Rozbieżności i luki w modelach i dokumentach
| Miejsce | Co mówi model lub dokument | Rozstrzygnięcie |
|---|---|---|
| 802 `W` i `W_SF` `[SUNSPEC-M802]` | `W`: „Total power flowing to/from the battery bank”, `detail`: „DC Measurement.”; `W_SF`: „Scale factor for AC power request.” (wspólny dla `W` i `ReqW`) | nierozstrzygnięte; specyfikacja SunSpec niedostępna. Znak `W` (ładowanie czy rozładowanie) nie jest określony |
| 802 `W` (`M`) a `W_SF` (`O`) `[SUNSPEC-M802]`; 203 `Hz` (`M`) a `Hz_SF` (`O`) `[SUNSPEC-M203]` | punkt obowiązkowy ma opcjonalny współczynnik skali | nierozstrzygnięte; jak traktować brak współczynnika, określa specyfikacja SunSpec (niedostępna) |
| 203 `W` a 701 `W` | 203 bez znaku, 701 „positive for DER generation” `[SUNSPEC-M203]` `[SUNSPEC-M701]` | to nie sprzeczność, tylko brak definicji w 203; ustalasz przy uruchomieniu (sekcja 4) |
| 704 `WSet` `[SUNSPEC-M704]` | znak tylko w polu `comments` punktu `WSetEna` („Set Active Power Level (may be negative for charging)”), opis `WSet` go nie podaje | przyjmij ujemne = ładowanie magazynu, zgodnie z komentarzem i z 701 |
| MQTT 3.1.1, rozdział 5 a słowa kluczowe `[MQTT311 §5.1]` `[MQTT311 §1.2]` | §5.1: „This Chapter is provided for guidance only and is Non Normative. However, it is strongly recommended that Server implementations that offer TLS [RFC5246] SHOULD use TCP port 8883”; §1.2: słowa MUST, SHOULD itd. interpretuje się według RFC 2119, bez wyjątku dla tekstu nienormatywnego | traktuj port 8883 jako zalecenie, nie wymaganie. W 5.0 §1.2 wyłącza słowa kluczowe w tekście oznaczonym jako nienormatywny, a §5.1 mówi „should use TCP port 8883” małymi literami `[MQTT5 §1.2]` `[MQTT5 §5.1]` |

## 10. Czego nie da się sprawdzić
Stan na 2026-12-01. Nic z tych dokumentów nie jest w bazie, więc nie opisuję ich z pamięci. Hosty `www.modbus.org` i
`sunspec.org` są dopuszczone w sieci środowiska, ale same strony odrzucają pobieranie automatyczne (HTTP 403). Dokumenty
może dostarczyć człowiek ręcznie. Pozostałe hosty odrzuca proxy sesji: „403 Forbidden (agent proxy: no rule or
network setting allows this host)”.

| Temat | Dokument (wydawca) | Dlaczego niedostępny |
|---|---|---|
| Modbus RTU i Modbus TCP | Modbus Application Protocol Specification, Modbus over Serial Line, Modbus Messaging on TCP/IP Implementation Guide (Modbus Organization) | `www.modbus.org` odpowiada HTTP 403 „This request has been blocked by the Web Application Firewall policy.”; warunków licencji nie sprawdzono |
| SunSpec Modbus | dokumenty SunSpec opisujące mapowanie modeli na rejestry, współczynniki skali i wartości „niezaimplementowane” (SunSpec Alliance) | `sunspec.org` odpowiada HTTP 403 (wyzwanie Cloudflare „Just a moment...”); w repozytorium `sunspec/models` są tylko definicje modeli |
| M-Bus | norma europejska M-Bus (CEN); numeru normy nie ustalono ze źródła | normy CEN są sprzedawane przez krajowe jednostki normalizacyjne; `www.cencenelec.eu` i `www.m-bus.com` odrzucone |
| DLMS/COSEM, OBIS | IEC 62056 (IEC); dokumenty DLMS User Association | OCMF przywołuje IEC 62056-6-1 i -6-2 dla kodów OBIS `[OCMF #References]` `[OCMF #Extension to Billing Relevant OBIS Representation]`; normy IEC są płatne (`webstore.iec.ch` odrzucony), warunków dostępu do dokumentów DLMS UA nie sprawdzono (`www.dlms.com` odrzucony) |
| CAN w urządzeniach DC | ISO 11898 (ISO); profile CiA (CAN in Automation) | normy ISO są płatne (`www.iso.org` odrzucony); warunków dostępu do profili CiA nie sprawdzono (`www.can-cia.org` odrzucony) |

Skutek: w odpowiedzi o adresach rejestrów, kodach funkcji Modbus, kolejności słów, odczycie liczników M-Bus/DLMS albo
ramkach CAN mówisz w pierwszym zdaniu, którego dokumentu nie da się sprawdzić i dlaczego. Z tego pliku podajesz wtedy
tylko model danych SunSpec, MQTT (sekcja 7) i stronę OCPP. MQTT jest w rejestrze (`sources/oasis-mqtt.yaml`), ale
tematów i formatu danych dla urządzeń w obiekcie nie określa (sekcja 7.7).
