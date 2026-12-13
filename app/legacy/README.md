# Legacy UI (backup)

The three tools' UI as it was on main before the mission-software UI was merged (user, 13 December 2026): `ui/`
(common, gui) and the three launchers, copied from commit 7af4a72. Kept as a backup, not maintained.

Run from this folder: `python main.py` (Mission Preparation), `python scenario_tool.py` (Scenario Editor),
`python radar_player.py` (Player). They use this folder's `ui/` and the app's segments (truth, radar, cms, sim,
infra) and data (scenarios, assets, radar_system.toml) from the folder above.
