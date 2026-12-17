# ALARMS column (Player)

User, 13 December 2026. Code: `ui/common/alarms_panel.py`. Was placed by `ui/gui/player_window.py` as the second column,
right of the options column; since removed from the Player (comment in `ui/gui/player_window.py`: "ALARMS removed,
ui/common/alarms_panel.py kept unused"): the module is kept but nothing places it.

## Purpose

Messages for the operator: the CMS's recommendations, the orders received by data link (TDL), the equipment's alarms.
No message source is wired yet: the column is the display and its API (`AlarmsPanel.add(kind, text, decision)`,
signal `answered(id, True / False / None)`).

## Categories

| Kind | Title | Colours (frame / fill) | Keys |
|---|---|---|---|
| `fire` | FIRE CONTROL | `WARNING` #ff5a52 / `WARNING_FILL` #3d1412 | YES / NO when a decision is asked, else ACK |
| `tactical` | TACTICAL ALARM | `ALARM_BLUE` #4a8cff / `ALARM_BLUE_FILL` #10264a **[D]** | same |
| `technical` | TECHNICAL ALARM | `CAUTION` #f0b23a / `CAUTION_FILL` #3a2b0c | same |

Newest on top **[D]**; a key pressed removes the box **[D]**; empty when there is none (no "NO ALARMS": user,
13 December 2026). Width 300 px at HMI SIZE 100 % **[D]**, following HMI SIZE; on a narrow screen the Player may
narrow the column down to its content's least width (`Rationalised_UI_spec.md` 13.1).

## Terminology (user, 13 December 2026)

English "classification" = French "caractérisation" (the type: RV, decoy...); English "identification" = French
"classification" (the alignment: pending, friend, hostile...). Messages follow the English terms.

## Open points

- Message sources: the CMS (engagement proposals, semi-automatic classification / identification), the data link
  (C2 orders), the equipment (array overheat...).
- Time stamp per message, priority order, a sound, a history of the answered messages.
