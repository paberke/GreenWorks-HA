# Greenworks for Home Assistant

[![Release](https://img.shields.io/github/v/release/paberke/GreenWorks-HA)](https://github.com/paberke/GreenWorks-HA/releases)
[![Tests](https://github.com/paberke/GreenWorks-HA/actions/workflows/tests.yaml/badge.svg)](https://github.com/paberke/GreenWorks-HA/actions/workflows/tests.yaml)
[![HACS](https://github.com/paberke/GreenWorks-HA/actions/workflows/validate.yaml/badge.svg)](https://github.com/paberke/GreenWorks-HA/actions/workflows/validate.yaml)
[![Hassfest](https://github.com/paberke/GreenWorks-HA/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/paberke/GreenWorks-HA/actions/workflows/hassfest.yaml)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz)
![Home Assistant 2025.1+](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-blue.svg)

**English** · [🇩🇪 Deutsche Version](README.de.md)

> [!WARNING]
> - This integration was written by **Claude (AI assistant by Anthropic)** together with [paberke](https://github.com/paberke). It is a private hobby project, **not** an official Greenworks product.
> - By default it only **reads** the mower. Start, pause and park are only available if you switch on [control](#control) under *Configure*. It changes the mowing schedule only when you use the action [Set schedule](#set-schedule). It never changes other settings.
> - You will often be **logged out of the Greenworks app** if Home Assistant uses the same account ([details](#you-will-often-be-logged-out-of-the-greenworks-app)).
> - **No warranty, no support.** Use at your own risk and make a backup first.

The integration reads your Greenworks robotic mower via the Greenworks cloud and shows the values in Home Assistant: status, battery, next start, errors in plain text, blade runtime, mowing schedule and more. If you want, it can also start, pause and park the mower – like the buttons in the app – and set the mowing schedule (test phase). Other settings are still changed in the Greenworks app.

**Contents:** [Tested mowers](#tested-mowers) · [Installation](#installation) · [What you get](#what-you-get) · [Settings](#settings-configure) · [Control](#control) · [Winter pause](#winter-pause) · [Repairs](#notices-under-repairs) · [Updates](#how-data-is-updated) · [Troubleshooting](#troubleshooting) · [Limitations](#limitations) · [Clock change](#clock-after-daylight-saving-time-changes) · [App logout](#you-will-often-be-logged-out-of-the-greenworks-app) · [Planned](#planned) · [Removal](#removal)

**More:** 📋 [Error codes](ERRORS.md) · 🛠️ [Examples: automations and dashboard](EXAMPLES.md) · 🤖 [AI prompts](PROMPTS.md)

## Tested mowers

| Mower | Read | Read and control | Tested |
|---|:---:|:---:|---|
| Greenworks **Optimow 10** | ✅ | ✅ (test phase) | daily use |
| Cramer **RM1000** and **RM1500** (with the Greenworks app) | ✅ | ✅ RM1000 with [PIN](#pin) (test phase), RM1500 not tested | reported by users |

Other Greenworks/Cramer robotic mowers that use the Greenworks app will probably work too. [Control](#control) is in a **test phase** and has been tested with the **Optimow 10** and the **Cramer RM1000** so far. **Cramer fleet accounts** (`fleet.cramertools.com`) are a separate service and are **not** supported. If you try another model, please [tell us](https://github.com/paberke/GreenWorks-HA/issues/new/choose).

## Installation

**Requirement:** Home Assistant **2025.1 or newer**. Automatically tested on every change with 2025.2, 2026.2 and 2026.10; additionally tested by hand with 2026.12.3. Running live on 2026.12.3.

Greenworks is in the official **HACS default store** (since 19 Nov 2026). You no longer need to add a link.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=paberke&repository=GreenWorks-HA&category=integration)

**Home Assistant 2026.11 and newer (Marketplace)** – from 2026.11 HACS is built into Home Assistant as **Marketplace**:

1. Settings → **Marketplace** → **Browse** (in German **Durchstöbern**) → search for **Greenworks**
2. Download **Greenworks** and restart Home Assistant

**Older versions (HACS)**

1. Open **HACS** → search for **Greenworks**
2. Download **Greenworks** and restart Home Assistant

If you already added it via link or as a custom repository, you don't need to change anything.

**Set up**

1. Settings → Devices & services → **Add integration** → *Greenworks*
2. Enter the email and password of the Greenworks app
3. Choose what you want to see in addition to the standard entities (see below). You can change this at any time under **Configure**.

## What you get

The **standard entities** are always created. Everything else is grouped and can be switched on and off – when installing or later under **Configure**. Switched-off entities are only *disabled*, not deleted, so their entity IDs stay the same when you switch them on again.

| Standard | What it shows |
|---|---|
| **Mower** | *Docked*, *Mowing*, *Returning* or *Error*; *unavailable* while the mower is offline |
| **Status** | Detailed state with the app's wording, e.g. *Parked by schedule*, *Charging*, *Searching station*, *Fatal error*, *Offline* or *Winter pause* |
| **Status text** | The status line of the app, e.g. *Parked by schedule until Mon 09:00*, *Mowing until 12:30* or *Parked by user until further notice* – handy for dashboards and notifications |
| **Battery** | Battery level in % |
| **Charging** | On while the mower is charging |
| **Next start** / **Mowing end** | When the mower starts next / when the current mowing window ends |
| **Online** | Whether the mower is connected to the cloud |
| **Problem** | *Problem* or *No problem*. The attribute *Reason* says why, e.g. *Too high inclination (error 13)*, *Offline* or *Winter pause* |
| **Error** (event) | Fires once for every new error, with code, text and time – ideal for notification automations |
| **Winter pause** (switch) | See [Winter pause](#winter-pause) |
| **Blade time** | Mowing hours since the blade time was last reset in the app (same as the app) |
| **Mow without interruption** | *On* with attribute *Until* while the mower mows non-stop without schedule ([control](#control)) |
| **Blade change due** | *Due* when the blade time reaches the limit (default 150 h) |

<details>
<summary><b>Optional groups</b> (click to open)</summary>

| Group | Entities |
|---|---|
| **Detailed errors** | Last error code, Last error (time), Last error message (plain text, with the app's error history as attribute), Fatal errors |
| **Statistics** | Total cutting time, Total running time, Total charging time, Statistics as of, Last status report |
| **Settings from the app** | Mowing schedule (e.g. *Mon–Fri 09:00–12:30*), Drive past wire distance, Follow wire distance, Starting points, Rain protection, Frost protection, **PIN protection** and **Geofence** (anti-theft, as set in the app) – display only. *Geofence* shows whether the protection is **switched on**, not whether the mower has left the area |
| **Diagnostics** | Software (with cutting unit and charging station), Signal quality |
| **Calendar** | The mowing schedule as calendar events ("Mowing") |
| **Position** | The mower on the map (GPS) |

Existing installations from before 0.3.0 keep all their entities; only the calendar is new and switched off.

The device page also shows the mower's part number (*Model ID*) and hardware revision with production month, e.g. *Rev. 1 (2019-02)*.

</details>

<details>
<summary><b>Extra details (attributes)</b></summary>

Tap an entity → **⋮** → **Details** → **Attributes**. In automations and templates use `state_attr()`.

| Entity | Attributes |
|---|---|
| **Status** | *Last state* – only while the mower is offline: the state before it went offline |
| **Problem** | *Reason* |
| **Error** (event) | *Error code*, *Text*, *Time* |
| **Last error code** | *Meaning* – the error as plain text |
| **Last error message** | *Text*, *History* (the app's error list with dates), *History updated* |
| **Mowing schedule** | *Monday* to *Sunday* with the mowing times, *Updated* |
| **Software** | *Cutting unit*, *Charging station*, *Reported by the mower* (when the mower last sent its software version itself) |
| **Follow wire distance** | *Guide wire 1*, *Guide wire 2*, *Updated* |
| **Starting points** | *Point 1* to *Point 5* (wire, distance, share of starts), *Charging station*, *Updated* |
| **Blade change due** | *Limit (h)*, *Remaining (h)* |
| **Total cutting time**, **Blade time** | *Counted since last statistics*, *Last real statistics* (see [limitations](#limitations)) |
| **Mower** | *status*, *status_code*, *park_reason_code*, *sub_status_code* – raw values for automations |

*Updated* shows when the app last read the value from the mower.

</details>

### Error codes

All 69 error codes with their meaning and a short tip what to do: **[ERRORS.md](ERRORS.md)**.

## Settings (Configure)

Settings → Devices & services → Greenworks → **Configure**:

| Setting | Default | Meaning |
|---|---|---|
| Additional entities | – | Which optional groups are shown |
| Control | Read only | *Read and control* enables [start, pause, park and schedule](#control) |
| PIN | empty | Only needed if **PIN protection** is on at the mower and *Start* is refused. 4 digits, as in the app. See [PIN](#pin) |
| Update interval | 60 s | How often the cloud is asked (30–600 s) |
| Keep last values during drops | 5 min | Short cloud outages are bridged (1–60 min) |
| Blade change after | 150 h | Limit for *Blade change due* (0 = off). Greenworks gives no fixed interval; a common recommendation is every 6–10 weeks of mowing |
| Repair notice when offline for | 1 h | See [Notices under Repairs](#notices-under-repairs) (0 = off) |

<a id="control"></a>

## Control (optional)

By default the integration only reads. If you set **Control** to *Read and control* under **Configure**, you can operate the mower from Home Assistant – with the same commands the Greenworks app sends:

The device page offers the same choices as the app:

| Button | As in the app |
|---|---|
| **Start mowing / resume schedule** | Play button |
| **Pause** | Pause button |
| **Park until further notice** / **for 2 hours** / **for the rest of the day** / **for custom time** | Dialog *Park mower* |
| **Mow without interruption: 2 days** / **1 week** / **custom time** / **off** | ∞ on the *Schedule* page |

- Set the **custom time** in the number fields *Park for custom time: hours* (1–24) and *Mow without interruption: custom time, days* (1–24), as in the app. They sit right below their button.
- **Locked like in the app:** buttons that don't work in the current state are *unavailable*. Example: while the mower is parked *by schedule*, *rain guard* or *frost guard*, only *Park until further notice* works. *Start* is only offered when the mower is paused or parked by the user, *Pause* only while it is on its way.
- **Start means "resume schedule":** outside the mowing window the mower stays in the station and leaves at the next slot. If the battery is not full enough yet, it keeps charging first (status *Charging*); the mower decides that itself.
- For automations there are the actions `greenworks.park` (`hours` 1–24, empty: until further notice) and `greenworks.mow_continuously` (`days` 1–24, 0 = off). The mower entity also has the usual start, pause and dock buttons.
- Home Assistant waits for the **mower's confirmation**. If none arrives (e.g. mower offline) or the mower refuses, you get an error message.
- After a command it can take **up to about a minute** until status and buttons in Home Assistant show the new state. The app is sometimes faster because it gets the answer directly.
- The buttons are only available while the mower is **online**.
- If **PIN protection** is on at the mower, it refuses *Start* without the PIN. Enter the PIN under **Configure**, see [PIN](#pin).
- **Mow without interruption: off** while the mower is mowing: it stops and returns to the station. After that it continues by schedule.
- Setting it back to *Read only* switches everything off again: the buttons are disabled and the command connection is closed.
- The **Mow without interruption** sensor (always there, also in *Read only*) shows whether it is on and until when. This matters because the app hides it while the mower is *parked by the user*: as soon as you release it, it mows non-stop.

<a id="set-schedule"></a>

### Set schedule (test phase)

The action `greenworks.set_schedule` (*Set schedule*) sets the mowing schedule like the app's *Edit schedule* page. In *Developer tools → Actions* or in an automation you get a form:

| Field | Meaning |
|---|---|
| **Days** | Which days to change. The other days stay as they are |
| **Window 1 start / end** | First time window, e.g. 14:00 to 19:00 |
| **Window 2 start / end** | Optional second time window |

```yaml
action: greenworks.set_schedule
target:
  entity_id: lawn_mower.my_mower
data:
  weekdays: [monday, thursday]
  start_1: "14:00"
  end_1: "19:00"
```

- **Without times** the selected days are set to no mowing.
- **Checked like in the app:** the end must be after the start on the same day (no window past midnight), and the two windows must not overlap.
- **Safeguarded:** before saving, Home Assistant reads the current schedule fresh from the mower and changes only the selected days. If reading fails, nothing is sent. After saving it reads the schedule again and reports an error if it does not match.
- **Locked** while *Mow without interruption* is on (as in the app).
- The *Mowing schedule* sensor and calendar show the new schedule within about a minute.
- **Test phase:** tested on an Optimow 10 and a Cramer RM1000.

<a id="pin"></a>

### PIN

If **PIN protection** is on at the mower, the app asks for the PIN when starting. Home Assistant cannot ask. So you enter the PIN once under **Configure** (4 digits). Without a PIN the integration sends the start command as before.

- The PIN is stored in Home Assistant. When starting, it is sent encrypted to the Greenworks cloud and from there to the mower, just like in the app. It is hidden in logs and diagnostics ([Privacy](#privacy)).
- **Test phase:** confirmed on a Cramer RM1000 with PIN protection (start after pause and after *parked by user*).

## Winter pause

In winter the mower is switched off and therefore offline. Without the winter pause you would get offline notices for months and **Problem** would always show *Problem*.

Switch on **Winter pause** (a switch on the mower's device page):

- no offline notice under *Repairs*
- **Problem** shows *No problem*, reason *Winter pause*
- **Status** shows *Winter pause* instead of *Offline*

The switch only changes what Home Assistant shows – **nothing is changed on the mower**. Tip: an automation can switch it on and off by date, e.g. on 1 November and 15 March – [ready-made example](EXAMPLES.md#winter-pause-by-date). Or automatically once the mower is stored, with a reminder to winterise it: [example](EXAMPLES.md#winterising-and-start-of-season).

**Winterising:** Greenworks recommends **fully charging** the battery before winter storage and storing the mower **dry and frost-free** – a roof over the charging station is not enough, frost harms the battery. If possible, bring the charging station and power supply inside too; the wires stay in the ground, protect their ends against moisture. In spring, check the charging contacts for corrosion and set the [time](#clock-after-daylight-saving-time-changes) in the app.

## Privacy

The integration is built so that it does not output anything that leads back to you or your garden – not even when something goes wrong. This is not a guarantee: the cloud may deliver new fields we do not know yet.

- **Hidden** in logs (including the debug log), error messages, notices under Repairs or the diagnostics: e-mail, password, access tokens, PIN, serial number, SIM number, **position**, mower name, cloud user and device ID, IP address.
- The entry is just called **Greenworks**, without your e-mail address (since 0.6.6; older entries are renamed automatically).
- **Diagnostics file:** since **0.6.7** the raw data is cleaned too – it used to contain position, serial number and codes as hex numbers. Mowers are only listed as `mower_1`, `mower_2` … The file is still meant for you only.
- Since **0.6.10** the diagnostics file no longer contains the cloud device ID while an offline notice is active.
- **Please attach nothing publicly:** no diagnostics file, no log and no screenshots, not even redacted ones. They can contain the serial number, name, location or details about your Home Assistant. Describe the problem in your own words. If something is missing, we ask for single, impersonal details.
- **What goes where:** e-mail and password go to the Greenworks cloud for signing in, commands and the PIN only with [control](#control) switched on. The integration sends nothing anywhere else.
- Automated tests check the known values, including their hex form. They are a help, not a proof.

## Notices under Repairs

Under Settings → System → **Repairs** a notice appears when

- the mower has been **offline** for longer than the set time (default 1 hour, not during the winter pause), or
- the **Greenworks cloud** has not been reachable for that long.

Both notices disappear by themselves as soon as everything works again. If the password is no longer accepted, Home Assistant asks for it again as usual (*Re-authenticate*).

**Dashboard:** [example dashboard card](EXAMPLES.md#dashboard-card)

## How data is updated

- **Polling the cloud:** every **60 seconds** (adjustable 30–600 s under [Configure](#settings-configure)). The mower sends its state to the Greenworks cloud, Home Assistant reads it from there.
- **Short cloud outages** are bridged: the last values stay for up to 5 minutes, after that the entities become *unavailable*.
- **Schedule, statistics, error history and settings** are as current as the app last requested them (see [Limitations](#limitations)).
- **After a command** (only with [control](#control)) state and buttons show the new state within about a minute.
- **New mower in the account:** detected on the next poll and added automatically.

## Troubleshooting

| What you see | What you can do |
|---|---|
| All entities *unavailable*, notice *mower offline* | Check the mower in the app: does it have power and mobile signal? During the [winter pause](#winter-pause) this is normal. |
| Notice *Greenworks cloud not reachable* | Usually an outage at Greenworks. Clears on its own. If the app does not work either, you can only wait. |
| Home Assistant asks for the password (*Reauthenticate*) | The password was changed in the app. Enter the new one, don't delete anything. |
| You keep getting logged out of the app | Normal with one account – see [App logout](#you-will-often-be-logged-out-of-the-greenworks-app). |
| Start is rejected | PIN protection on the mower? Then enter the [PIN](#pin) under Configure. |
| Schedule shifted by one hour | Set the [clock after the time change](#clock-after-daylight-saving-time-changes). |
| Mower sold, device still listed | Settings → Devices & services → Greenworks → open the device → **⋮** → **Delete**. Only works for mowers no longer in the account. |
| Something else | Open an [issue](https://github.com/paberke/GreenWorks-HA/issues/new/choose) and describe the problem in your own words, **without** diagnostics, log or screenshot ([why](#privacy)). |

## Limitations

- **Settings only in the app:** [control](#control) can start, pause, park and [set the schedule](#set-schedule). The integration does not change the rain sensor, cutting settings etc.
- **Statistics only update when the app asks for them:** the mower sends cutting, running and charging time only when the statistics are opened in the app. To keep **Total cutting time** and **Blade time** current anyway, the integration counts the minutes in which the mower is *mowing* and adds them to the last real value (attribute *Counted since last statistics*). When new real statistics arrive, they take over again.
- **Schedule, error history and settings are only as current as the app:** the cloud updates them when you open the respective page in the app (attribute *Updated*).
- **No software update notice:** whether there is new mower software is only shown by the Greenworks app (page *Software*). Its update server does not answer requests from outside the app.
- **Software version may differ from the app:** the **Software** sensor shows the version the mower reports itself regularly. The app's *Software* page sometimes shows an **old, stored value** (on our Optimow 10 version 6.53 from 2022, although it has long been running 6.65). The attribute *Reported by the mower* shows when the mower last sent it.
- **Last error message may differ from the app's error list:** Home Assistant shows the most recently reported event, which is sometimes a short warning the app does not list.

## Clock after daylight saving time changes

The mower has its own clock with a **fixed time zone**. It does **not** switch between summer and winter time by itself – only the Greenworks app sets its time zone. This only matters in countries with daylight saving time (e.g. the EU, the UK, most of the US, Canada and Australia); the dates differ by country.

**What happens:** after the clocks change, the mower still calculates its schedule in the old time. When the clocks go back it therefore starts **one hour early**, when they go forward one hour late. Home Assistant shows what the mower reports, e.g. *Parked by schedule until Mon 08:00* instead of 09:00. The integration's calculation is correct.

**How to fix it:** open the **Schedule** page in the Greenworks app. The app reports *"Incorrect time"* and asks whether to take over the time from your phone – confirm with **OK**. Shortly afterwards Home Assistant shows the correct time again. The mower has to be online for this.

So you don't forget: [example automation that reminds you on the day the clocks change](EXAMPLES.md#reminder-when-the-clocks-change).

## You will often be logged out of the Greenworks app

A Greenworks account can apparently only be logged in at **one** place at a time. When you log in to the app, Home Assistant's login becomes invalid; Home Assistant silently logs back in within a minute – and that logs the app out. Home Assistant itself keeps working.

If that bothers you, disable the integration while you use the app (*Settings → Devices & services → Greenworks → ⋮ → Disable*) and enable it again afterwards. Greenworks support suggested using a **second account** for Home Assistant and sharing the mower with it; we have not tested this yet.

## Planned

What we want to tackle next. **Whether and when this works out is not certain yet.** We try it and test everything on our own mower first.

- Set the mower's **clock** automatically after daylight saving time changes
- **Switch accounts** without setting up the integration again

Ideas and wishes are welcome as an [issue](https://github.com/paberke/GreenWorks-HA/issues/new/choose).

**More languages:** the integration is available in English and German (otherwise Home Assistant shows English). Would you like it in your language? Let us know in an [issue](https://github.com/paberke/GreenWorks-HA/issues/new/choose) – ideally if you can proofread the translation.

## Removal

1. Settings → Devices & services → Greenworks → **⋮** → **Delete**
2. In HACS / Marketplace: Greenworks → **⋮** → **Remove**, then restart Home Assistant

## Versions

What changed in each version: [Releases](https://github.com/paberke/GreenWorks-HA/releases).

## Contributors

- **[paberke](https://github.com/paberke)** – idea, feature decisions, contact with Greenworks, project maintenance
- **Users** – testing and feedback. Thank you!
- **Claude (AI assistant by Anthropic)** – programming, automated tests, documentation

## Credits

Started as a fork of [Boes24/GreenWorks-HA](https://github.com/Boes24/GreenWorks-HA). The code has since been completely rewritten; the Greenworks cloud address and login flow originally come from [Boes24/GreenWorks-Core](https://github.com/Boes24/GreenWorks-Core). Thanks to Boes24 for the starting point. License text of GreenWorks-Core: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
