"""SINC (and any headless need): the exact calculation of a work file at its t_nav, as the mission preparation does it
(ui/common/prep_tab._on_run -> main_window._run -> CalcWorker -> store_result), the result kept in the file's
"results" section (a copy <file>.bak_before_exact is made first). Progress printed with the elapsed time and written
to <file>.progress.txt by the optimiser. Run from app/: python tools/sinc/exact_workfile.py "scenarios/TEST_MOON_RV_ATTACK.json"
"""
import copy
import shutil
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")
from radar.plan import optimizer as mo  # noqa: E402
from radar.rf import radar_model as rm  # noqa: E402
from ui.common import kept_results              # noqa: E402
from sim import document as d             # noqa: E402


def main(path: str) -> int:
    shutil.copy2(path, path + ".bak_before_exact")
    doc = d.load(path)
    mission = d.working_mission(doc, path)
    used_full = copy.deepcopy({k: v for k, v in mission.items() if k not in d.DERIVED_KEYS})
    t0 = time.perf_counter()
    result = mo.run(copy.deepcopy(used_full),
                    progress_cb=lambda done, total, sid: print(
                        f"[exact] sectors {done}/{total} {sid} | elapsed {(time.perf_counter() - t0) / 60:.1f} min",
                        flush=True),
                    stage_cb=lambda text: print(f"[exact] {text} | elapsed {(time.perf_counter() - t0) / 60:.1f} min",
                                                flush=True))
    result.setdefault("_computed_local", datetime.now().strftime("%d %b %H:%M"))
    result.setdefault("_model_version", rm.MODEL_VERSION)
    link = used_full.get(d.LINK_KEY) or {}
    used = {k: v for k, v in used_full.items() if k not in d.DERIVED_KEYS + (d.FLIGHT_PLAN_KEY,)}
    entry = {"exact": result, "computed": result.get("_computed_local", ""), "t_s": link.get("t_s"),
             "mission_sig": d.mission_signature(used_full), "mission": copy.deepcopy(used)}
    section = kept_results.add(mission.get(d.RESULTS_KEY), entry)
    d.save_sections(path, {"results": section})
    print(f"[exact] done in {(time.perf_counter() - t0) / 60:.1f} min, verdict "
          f"{result.get('verdict', {}).get('state')}, kept {len(d.kept_entries(section))}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
