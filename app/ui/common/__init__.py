"""
COMMON -- the interface parts shared by the three apps (Scenario Editor, Radar Mission Preparation, Radar Mission
Player): the mission preparation's window and tabs, the scenario editor's tab, the 3D views, the radar layer and its
engine process, the controls. Formerly ui/suite/, the code the finished tools moved into for Radar Suite (dropped by
the user, 13 December 2026); it imports radar/, sim/, truth/, PyQt5 and pyvista, never ui/gui/ nor an app's entry
point (tests/test_segments.py).
"""
