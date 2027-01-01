# Prompts for AI assistants

**English** · [Deutsch](PROMPTS.de.md) · [Back to the README](README.md) · [Examples](EXAMPLES.md)

You'd rather have an AI build your automations (e.g. Claude, ChatGPT or Assist in Home Assistant)? Here are ready-to-copy prompts.

> [!NOTE]
> Written by Claude (AI), not by Greenworks. The AI can be wrong – check its suggestion before you save it.

**How to use:** first paste the **context block** into the chat, then one of the prompts below.

- **AI with access to Home Assistant** (e.g. Assist or an AI connected to Home Assistant): paste the context block as it is. The AI finds your mower and your phone by itself and asks you to confirm them.
- **AI without access** (e.g. ChatGPT or Claude in the browser): replace `my_mower` in the context block with the name of your mower. You find the exact entity IDs under *Settings → Devices & services → Greenworks → your mower*. The AI will then ask for your phone.

**Contents:** [Context block](#context-block) · [Error notification](#error-notification) · [Weekly summary](#weekly-summary) · [Winterising and start of season](#winterising-and-start-of-season) · [Clock change](#clock-change) · [Blade change](#blade-change) · [Park when it rains](#park-when-it-rains) · [Dashboard card](#dashboard-card) · [Check an automation](#check-an-automation) · [Privacy](#privacy)

## Context block

```text
I use the Home Assistant integration "Greenworks" (HACS, github.com/paberke/GreenWorks-HA)
for my Greenworks robotic mower. Important:
- Control is optional. Default is "Read only": then no actions on the mower, only
  notifications, helpers and displays. If "Read and control" is set under Configure (ask me
  if you can't see it), there are: lawn_mower.start_mowing (start / resume schedule),
  lawn_mower.pause, lawn_mower.dock (park until further notice), greenworks.park (hours 1–24)
  and greenworks.mow_continuously (days 1–24, 0 = off), plus
  binary_sensor.my_mower_mow_without_interruption (attribute until). The schedule is set with
  greenworks.set_schedule (weekdays: list monday–sunday, start_1/end_1, optional start_2/end_2
  as "HH:MM", no times = no mowing on those days; test phase, locked while mowing without
  interruption). Other mower settings cannot be changed. Start only works when the mower is paused or parked by the user
  (status parked_by_user).
- If you have access to my Home Assistant: look up the entities of the "greenworks" integration
  and my phone's notify service yourself and let me confirm them before you build anything.
  Otherwise: ask me for my notify service. Example entities (mower "my_mower", Home Assistant
  in English; my names may differ):
  lawn_mower.my_mower (attributes: status, status_code, park_reason_code, sub_status_code)
  sensor.my_mower_status (values include: mowing, charging, parked_by_schedule, parked_by_user,
    parked_by_rain_guard, parked_by_frost_guard, searching_station, error, fatal_error, alarm,
    offline, winter_pause)
  sensor.my_mower_status_text (text as in the app, e.g. "Parked by schedule until Mon 09:00")
  sensor.my_mower_battery (%), binary_sensor.my_mower_charging, binary_sensor.my_mower_online
  sensor.my_mower_next_start, sensor.my_mower_mowing_end (timestamps)
  binary_sensor.my_mower_problem (attribute reason)
  event.my_mower_error (fires once per new error; attributes code, text, time)
  sensor.my_mower_blade_time (h), binary_sensor.my_mower_blade_change_due
    (attributes limit, remaining)
  switch.my_mower_winter_pause (only changes what Home Assistant shows, nothing on the mower)
  binary_sensor.my_mower_geofence only shows whether anti-theft protection is switched on, NOT
    whether the mower has left the area (that probably shows as sensor.my_mower_status = alarm,
    not yet confirmed live)
  Optional, if enabled: sensor.my_mower_last_error_message, sensor.my_mower_mowing_schedule,
    calendar.my_mower_mowing_schedule, device_tracker.my_mower_position
- The mower does not switch between summer and winter time by itself; only the Greenworks app does.
Write complete YAML for the UI editor (automation → Edit in YAML), use entity_id instead of
device_id and nothing in configuration.yaml.
```

## Error notification

```text
Create an automation that sends a message to my phone for every new error of the mower,
with error text and code. Use the mower's error event.
```

## Weekly summary

```text
Collect every error of the mower in a to-do list and send me a summary of the week on Sundays
at 18:00 to my phone. Then clear the list. Tell me which to-do list helper
I have to create first.
```

## Winterising and start of season

```text
From mid-October, remind me on Saturdays to winterise the mower if frost is forecast
(use my weather entity). Switch on the winter pause when the mower has been
offline for 24 hours in winter, and off again as soon as it is online – with a message to
confirm the time in the app and check the charging contacts.
```

## Clock change

```text
Remind me on the day the clocks change to set the mower's clock in the Greenworks app
(Schedule page, confirm "Incorrect time" with OK). Not during the winter pause.
The automation should detect the change by itself, without fixed dates.
```

## Blade change

```text
Send a message to my phone as soon as "Blade change due" turns on, with the
current blade time. And a second message when only 10 hours are left (attribute remaining).
```

## Park when it rains

```text
I have "Read and control" switched on. When my weather station reports rain, the mower should
park until further notice. After one dry hour the schedule should be resumed, but only if the
automation parked it itself (use a toggle helper for that and tell me how to create it).
Look up my rain sensor or ask me for it.
```

## Dashboard card

```text
Build me a dashboard card for the mower with status text, battery, next start, problem
(with reason) and blade time. Only standard Home Assistant cards.
```

## Check an automation

```text
My automation for the mower does not trigger. Here is a shortened example with made-up names and values: [paste example YAML].
Check entity IDs, states and conditions against the context block and tell me what is wrong.
```

## Privacy

- Do **not** give an AI your serial number, SIM number (ICCID), position or e-mail address.
- Do not paste diagnostics files, logs or screenshots either. Describe the state in your own words.
