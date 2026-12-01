# Komunikacja z urządzeniami w obiekcie: liczniki, falowniki, magazyny (SunSpec; Modbus, MQTT, M-Bus/DLMS, CAN)

Źródła: definicje modeli SunSpec z repozytorium SunSpec Alliance `github.com/sunspec/models` (commit `90b4a33`, licencja
Apache 2.0 `[SUNSPEC-LIC]`): schemat modelu `[SUNSPEC-SCHEMA]`, model 1 `[SUNSPEC-M1]`, liczniki 201 i 203
`[SUNSPEC-M201]` `[SUNSPEC-M203]`, DER 701, 702, 704, 713 `[SUNSPEC-M701]` `[SUNSPEC-M702]` `[SUNSPEC-M704]`
`[SUNSPEC-M713]`, bateria 802 `[SUNSPEC-M802]`; OCPP 2.0.1 i 2.1 część 2 `[201-P2]` `[21-P2]` w miejscach, gdzie OCPP
mówi o protokołach obiektu. Zdania **Wniosek** to rekomendacje.

**Najpierw ograniczenie.** Specyfikacji Modbus (Modbus Organization), dokumentów SunSpec opisujących mapowanie modeli na
rejestry Modbus (sunspec.org), MQTT 3.1.1 i 5.0 (OASIS), M-Bus i DLMS/COSEM oraz CAN (ISO 11898) nie da się sprawdzić:
hosty wydawców są zablokowane, a część norm jest płatna (sekcja 9). Ten plik opisuje tylko **model danych** SunSpec,
czyli co urządzenie wystawia i jak to nazywa. Nie opisuje transportu: adresów rejestrów, kodów funkcji, ramek, QoS
ani zabezpieczeń.

Pliki JSON SunSpec nie mają numerów sekcji. Znacznik wskazuje cały plik modelu, a nazwę punktu (np. `TotWhImp`) podaję w
tekście. Sprawdzasz ją w pliku, w polu `name`.

## Spis treści
1. Gdzie to się styka z OCPP
2. Budowa modelu SunSpec
3. Model 1: identyfikacja urządzenia
4. Liczniki (201, 203): pomiar przyłącza do równoważenia mocy
5. Falownik i DER (701, 702, 704)
6. Magazyn energii (713, 802)
7. Wnioski dla EMS i równoważenia mocy
8. Rozbieżności i luki w modelach
9. Czego nie da się sprawdzić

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
  repozytorium (sekcja 9). **Wniosek:** w modelu 1 punkt `Md` ma `size = 16` i opis „32 chars” `[SUNSPEC-M1]`, co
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

## 7. Wnioski dla EMS i równoważenia mocy
- **Wniosek:** minimalny zestaw do równoważenia mocy na przyłączu z PV i magazynem: prądy fazowe i `W` z licznika
  przyłącza (201/203), `W` z falownika (701), `SoC` i limity mocy magazynu (713/802), stan łączności każdego
  urządzenia. Wynik przekazujesz stacji jako limit zewnętrzny albo CSMS-owi jako dane do profili
  (`references/sterowanie-i-topologie.md`, sekcje 1–3).
- **Wniosek:** przy każdym punkcie sprawdzaj, czy jest `M` czy `O`. Model SunSpec gwarantuje tylko punkty obowiązkowe,
  a w 701 i 704 prawie wszystko jest opcjonalne `[SUNSPEC-M701]` `[SUNSPEC-M704]`.
- **Wniosek:** brak odczytu z licznika traktuj jak awarię pomiaru, a nie jak zero poboru. Zero dałoby całą moc
  przyłącza do ładowania.

## 8. Rozbieżności i luki w modelach
| Miejsce | Co mówi model | Rozstrzygnięcie |
|---|---|---|
| 802 `W` i `W_SF` `[SUNSPEC-M802]` | `W`: „Total power flowing to/from the battery bank”, `detail`: „DC Measurement.”; `W_SF`: „Scale factor for AC power request.” (wspólny dla `W` i `ReqW`) | nierozstrzygnięte; specyfikacja SunSpec niedostępna. Znak `W` (ładowanie czy rozładowanie) nie jest określony |
| 802 `W` (`M`) a `W_SF` (`O`) `[SUNSPEC-M802]`; 203 `Hz` (`M`) a `Hz_SF` (`O`) `[SUNSPEC-M203]` | punkt obowiązkowy ma opcjonalny współczynnik skali | nierozstrzygnięte; jak traktować brak współczynnika, określa specyfikacja SunSpec (niedostępna) |
| 203 `W` a 701 `W` | 203 bez znaku, 701 „positive for DER generation” `[SUNSPEC-M203]` `[SUNSPEC-M701]` | to nie sprzeczność, tylko brak definicji w 203; ustalasz przy uruchomieniu (sekcja 4) |
| 704 `WSet` `[SUNSPEC-M704]` | znak tylko w polu `comments` punktu `WSetEna` („Set Active Power Level (may be negative for charging)”), opis `WSet` go nie podaje | przyjmij ujemne = ładowanie magazynu, zgodnie z komentarzem i z 701 |

## 9. Czego nie da się sprawdzić
Stan na 2026-12-01. Proxy odrzuca połączenie z hostami wydawców: „403 Forbidden (agent proxy: no rule or network setting
allows this host)”. Nic z tych dokumentów nie jest w bazie, więc nie opisuję ich z pamięci.

| Temat | Dokument (wydawca) | Dlaczego niedostępny |
|---|---|---|
| Modbus RTU i Modbus TCP | Modbus Application Protocol Specification, Modbus over Serial Line, Modbus Messaging on TCP/IP Implementation Guide (Modbus Organization) | host `modbus.org` / `www.modbus.org` odrzucony przez proxy; warunków licencji nie sprawdzono |
| SunSpec Modbus | dokumenty SunSpec opisujące mapowanie modeli na rejestry, współczynniki skali i wartości „niezaimplementowane” (SunSpec Alliance) | host `sunspec.org` / `www.sunspec.org` odrzucony; w repozytorium `sunspec/models` są tylko definicje modeli |
| MQTT 3.1.1 i 5.0 | OASIS Standard (OASIS MQTT TC) | host `docs.oasis-open.org` / `www.oasis-open.org` odrzucony. Repozytorium TC `github.com/oasis-tcs/mqtt` to według jego README miejsce prac komitetu, a nie publikacja standardu, więc go nie używam |
| M-Bus | norma europejska M-Bus (CEN); numeru normy nie ustalono ze źródła | normy CEN są sprzedawane przez krajowe jednostki normalizacyjne; `www.cencenelec.eu` i `www.m-bus.com` odrzucone |
| DLMS/COSEM, OBIS | IEC 62056 (IEC); dokumenty DLMS User Association | OCMF przywołuje IEC 62056-6-1 i -6-2 dla kodów OBIS `[OCMF #References]` `[OCMF #Extension to Billing Relevant OBIS Representation]`; normy IEC są płatne (`webstore.iec.ch` odrzucony), warunków dostępu do dokumentów DLMS UA nie sprawdzono (`www.dlms.com` odrzucony) |
| CAN w urządzeniach DC | ISO 11898 (ISO); profile CiA (CAN in Automation) | normy ISO są płatne (`www.iso.org` odrzucony); warunków dostępu do profili CiA nie sprawdzono (`www.can-cia.org` odrzucony) |

Skutek: w odpowiedzi o adresach rejestrów, kodach funkcji Modbus, kolejności słów, QoS i sesjach MQTT, TLS w MQTT,
odczycie liczników M-Bus/DLMS albo ramkach CAN mówisz w pierwszym zdaniu, którego dokumentu nie da się sprawdzić i
dlaczego. Z tego pliku podajesz tylko model danych SunSpec i stronę OCPP.
