# Prompts für KI-Assistenten

[English](PROMPTS.md) · **Deutsch** · [Zurück zur Readme](README.de.md) · [Beispiele](BEISPIELE.md)

Du lässt dir Automationen lieber von einer KI bauen (z. B. Claude, ChatGPT oder Assist in Home Assistant)? Hier sind fertige Prompts zum Kopieren.

> [!NOTE]
> Geschrieben von Claude (KI), nicht von Greenworks. Die KI kann sich irren – prüfe den Vorschlag, bevor du ihn speicherst.

**So geht's:** Kopiere zuerst den **Kontext-Block** in den Chat, danach einen der Prompts darunter.

- **KI mit Zugriff auf Home Assistant** (z. B. Assist oder eine KI mit Home-Assistant-Anbindung): Kontext-Block einfach so einfügen. Die KI sucht deinen Mäher und dein Handy selbst und lässt sie dich bestätigen.
- **KI ohne Zugriff** (z. B. ChatGPT oder Claude im Browser): Ersetze im Kontext-Block `mein_maeher` durch den Namen deines Mähers. Die genauen Entity-IDs findest du unter *Einstellungen → Geräte & Dienste → Greenworks → dein Mäher*. Nach deinem Handy fragt die KI dann selbst.

**Inhalt:** [Kontext-Block](#kontext-block) · [Fehler melden](#fehler-melden) · [Wochenübersicht](#wochenubersicht) · [Einwintern und Saisonstart](#einwintern-und-saisonstart) · [Zeitumstellung](#zeitumstellung) · [Messerwechsel](#messerwechsel) · [Bei Regen parken](#bei-regen-parken) · [Dashboard-Karte](#dashboard-karte) · [Automation prüfen](#automation-prufen) · [Datenschutz](#datenschutz)

## Kontext-Block

```text
Ich nutze in Home Assistant die Integration "Greenworks" (HACS, github.com/paberke/GreenWorks-HA)
für meinen Greenworks-Mähroboter. Wichtig:
- Steuerung ist optional. Standard ist "Nur lesen": dann keine Aktionen am Mäher, nur
  Benachrichtigungen, Helfer und Anzeigen. Ist unter Konfigurieren "Lesen und steuern"
  eingestellt (frag mich, falls du es nicht siehst), gibt es: lawn_mower.start_mowing
  (Mähen starten / Zeitplan fortsetzen), lawn_mower.pause, lawn_mower.dock (parken bis auf
  Weiteres), greenworks.park (hours 1–24) und greenworks.mow_continuously (days 1–24, 0 = aus),
  dazu binary_sensor.mein_maeher_mahen_ohne_unterbrechung (Attribut until). Den Mähplan setzt
  greenworks.set_schedule (weekdays: Liste monday–sunday, start_1/end_1, optional
  start_2/end_2 als "HH:MM", ohne Zeiten = an diesen Tagen nicht mähen; Testphase, gesperrt
  während Mähen ohne Unterbrechung). Andere Einstellungen des Mähers lassen sich nicht ändern. Starten nur, wenn der Mäher pausiert
  oder vom Benutzer geparkt ist (status parked_by_user).
- Hast du Zugriff auf mein Home Assistant: Suche die Entitäten der Integration "greenworks" und
  meinen notify-Dienst fürs Handy selbst und lass sie mich bestätigen, bevor du baust.
  Sonst: Frag mich nach meinem notify-Dienst. Beispiel für die Entitäten (Mäher "mein_maeher",
  Home Assistant auf Deutsch; bei mir können die Namen anders sein):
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
  binary_sensor.mein_maeher_geofence zeigt nur, ob der Diebstahlschutz eingeschaltet ist, NICHT ob
    der Mäher den Bereich verlassen hat (das zeigt sich vermutlich als sensor.mein_maeher_status = alarm,
    noch nicht live bestätigt)
  Optional, wenn eingeschaltet: sensor.mein_maeher_letzte_fehlermeldung, sensor.mein_maeher_mahplan,
    calendar.mein_maeher_mahplan, device_tracker.mein_maeher_position
- Der Mäher stellt Sommer-/Winterzeit nicht selbst um; das passiert nur in der Greenworks-App.
Schreibe vollständiges YAML für den UI-Editor (Automation → In YAML bearbeiten), nutze
entity_id statt device_id und nichts in configuration.yaml.
```

## Fehler melden

```text
Erstelle eine Automation, die mir bei jedem neuen Fehler des Mähers eine Nachricht aufs Handy
schickt, mit Fehlertext und Code. Nutze dafür das Fehler-Ereignis des Mähers.
```

<a id="wochenubersicht"></a>

## Wochenübersicht

```text
Sammle jeden Fehler des Mähers in einer To-do-Liste und schicke mir sonntags um 18 Uhr eine
Übersicht der Woche aufs Handy. Danach soll die Liste geleert werden.
Sag mir, welche To-do-Liste ich vorher als Helfer anlegen muss.
```

## Einwintern und Saisonstart

```text
Erinnere mich ab Mitte Oktober samstags, den Mäher einzuwintern, wenn Frost vorhergesagt ist
(nimm meine Wetter-Entität). Schalte die Winterpause ein, wenn der Mäher im Winter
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
Schick mir eine Nachricht aufs Handy, sobald "Messerwechsel fällig" auf an geht,
mit der aktuellen Messer-Laufzeit. Und eine zweite Nachricht, wenn nur noch 10 Stunden übrig
sind (Attribut remaining).
```

<a id="bei-regen-parken"></a>

## Bei Regen parken

```text
Ich habe "Lesen und steuern" eingeschaltet. Wenn meine Wetterstation Regen meldet, soll der
Mäher bis auf Weiteres parken. Ist es eine Stunde trocken, soll der Zeitplan fortgesetzt werden,
aber nur, wenn die Automation selbst geparkt hat (nimm dafür einen Schalter-Helfer und sag mir,
wie ich ihn anlege). Such meinen Regen-Sensor bzw. frag mich danach.
```

## Dashboard-Karte

```text
Baue mir eine Dashboard-Karte für den Mäher mit Statustext, Batterie, nächstem Start, Problem
(mit Grund) und Messer-Laufzeit. Nur Standard-Karten von Home Assistant.
```

<a id="automation-prufen"></a>

## Automation prüfen

```text
Meine Automation für den Mäher löst nicht aus. Hier ist ein gekürztes Beispiel mit erfundenen Namen und Werten: [Beispiel-YAML einfügen].
Prüfe Entity-IDs, Zustände und Bedingungen anhand des Kontext-Blocks und sag mir, was falsch ist.
```

## Datenschutz

- Gib einer KI **keine** Seriennummer, SIM-Nummer (ICCID), Position oder E-Mail-Adresse.
- Füge auch keine Diagnose-Datei, kein Protokoll und keine Screenshots ein. Beschreibe den Zustand in eigenen Worten.
