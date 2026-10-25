# Prompts für KI-Assistenten

[English](PROMPTS.md) · **Deutsch** · [Zurück zur Readme](README.de.md) · [Beispiele](BEISPIELE.md)

Du lässt dir Automationen lieber von einer KI bauen (z. B. Claude, ChatGPT oder Assist in Home Assistant)? Hier sind fertige Prompts zum Kopieren.

> [!NOTE]
> Geschrieben von Claude (KI), nicht von Greenworks. Die KI kann sich irren – prüfe den Vorschlag, bevor du ihn speicherst.

**So geht's:** Kopiere zuerst den **Kontext-Block** in den Chat und ersetze darin `mein_maeher` durch den Namen deines Mähers. Danach einen der Prompts darunter. Die genauen Entity-IDs findest du unter *Einstellungen → Geräte & Dienste → Greenworks → dein Mäher*.

**Inhalt:** [Kontext-Block](#kontext-block) · [Fehler melden](#fehler-melden) · [Wochenübersicht](#wochenubersicht) · [Einwintern und Saisonstart](#einwintern-und-saisonstart) · [Zeitumstellung](#zeitumstellung) · [Messerwechsel](#messerwechsel) · [Dashboard-Karte](#dashboard-karte) · [Automation prüfen](#automation-prufen) · [Datenschutz](#datenschutz)

## Kontext-Block

```text
Ich nutze in Home Assistant die Integration "Greenworks" (HACS, github.com/paberke/GreenWorks-HA)
für meinen Greenworks-Mähroboter. Wichtig:
- Die Integration kann NUR LESEN. Es gibt keine Befehle zum Starten, Parken oder Einstellen.
  Schlage keine Aktionen am Mäher vor, nur Benachrichtigungen, Helfer und Anzeigen.
- Mein Mäher heißt "mein_maeher", Home Assistant ist auf Deutsch. Entitäten (bitte nur diese nutzen):
  lawn_mower.mein_maeher (Attribute: status, status_code, park_reason_code, sub_status_code)
  sensor.mein_maeher_status (Werte u. a.: mowing, charging, parked_by_schedule, parked_by_user,
    parked_by_rain_guard, parked_by_frost_guard, searching_station, error, fatal_error, alarm,
    offline, winter_pause)
  sensor.mein_maeher_statustext (Text wie in der App, z. B. "Nach Zeitplan geparkt bis Mo. 09:00")
  sensor.mein_maeher_batterie (%), binary_sensor.mein_maeher_ladt, binary_sensor.mein_maeher_online
  sensor.mein_maeher_nachster_start, sensor.mein_maeher_mahende (Zeitstempel)
  binary_sensor.mein_maeher_problem (Attribut reason)
  event.mein_maeher_fehler (löst bei jedem neuen Fehler einmal aus; Attribute code, text, time)
  sensor.mein_maeher_messer_laufzeit (h), binary_sensor.mein_maeher_messerwechsel_fallig
    (Attribute limit, remaining)
  switch.mein_maeher_winterpause (ändert nur die Anzeige in Home Assistant, nichts am Mäher)
  Optional, wenn eingeschaltet: sensor.mein_maeher_letzte_fehlermeldung, sensor.mein_maeher_mahplan,
    calendar.mein_maeher_mahplan, device_tracker.mein_maeher_position
- Der Mäher stellt Sommer-/Winterzeit nicht selbst um; das passiert nur in der Greenworks-App.
Schreibe vollständiges YAML für den UI-Editor (Automation → In YAML bearbeiten), nutze
entity_id statt device_id und nichts in configuration.yaml.
```

## Fehler melden

```text
Erstelle eine Automation, die mir bei jedem neuen Fehler des Mähers eine Nachricht an
notify.mobile_app_MEIN_HANDY schickt, mit Fehlertext und Code. Nutze dafür das Ereignis
event.mein_maeher_fehler.
```

<a id="wochenubersicht"></a>

## Wochenübersicht

```text
Sammle jeden Fehler des Mähers in einer To-do-Liste und schicke mir sonntags um 18 Uhr eine
Übersicht der Woche an notify.mobile_app_MEIN_HANDY. Danach soll die Liste geleert werden.
Sag mir, welche To-do-Liste ich vorher als Helfer anlegen muss.
```

## Einwintern und Saisonstart

```text
Erinnere mich ab Mitte Oktober samstags, den Mäher einzuwintern, wenn Frost vorhergesagt ist
(Wetter-Entität: weather.MEIN_WETTER). Schalte die Winterpause ein, wenn der Mäher im Winter
24 Stunden offline ist, und wieder aus, sobald er online ist – mit einer Nachricht, dass ich
in der App die Uhrzeit bestätigen und die Ladekontakte prüfen soll.
```

## Zeitumstellung

```text
Erinnere mich am Tag der Zeitumstellung, die Uhr des Mähers in der Greenworks-App zu stellen
(Seite Zeitplan, Meldung "Fehlerhafte Uhrzeit" mit OK bestätigen). Nicht in der Winterpause.
Die Automation soll die Zeitumstellung selbst erkennen, ohne feste Daten.
```

## Messerwechsel

```text
Schick mir eine Nachricht, sobald binary_sensor.mein_maeher_messerwechsel_fallig auf an geht,
mit der aktuellen Messer-Laufzeit. Und eine zweite Nachricht, wenn nur noch 10 Stunden übrig
sind (Attribut remaining).
```

## Dashboard-Karte

```text
Baue mir eine Dashboard-Karte für den Mäher mit Statustext, Batterie, nächstem Start, Problem
(mit Grund) und Messer-Laufzeit. Nur Standard-Karten von Home Assistant.
```

<a id="automation-prufen"></a>

## Automation prüfen

```text
Meine Automation für den Mäher löst nicht aus. Hier ist das YAML: [YAML einfügen].
Prüfe Entity-IDs, Zustände und Bedingungen anhand des Kontext-Blocks und sag mir, was falsch ist.
```

## Datenschutz

- Gib einer KI **keine** Seriennummer, SIM-Nummer (ICCID), Position oder E-Mail-Adresse.
- Die Diagnosedaten der Integration schwärzen das meiste, prüfe sie trotzdem vor dem Einfügen.
