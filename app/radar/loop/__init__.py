"""LOOP -- the radar in the loop (roadmap step 6.4, Documentation/radar/Radar_in_the_loop_specification.md).

The radar executes the plan of the mission preparation against a scenario, look by look. This package is the radar's
side: it never imports the world (sim/); the run driver (sim/radar_run.py) hands it the navigation stream and the
oracle as plain functions (interface.py).
"""
