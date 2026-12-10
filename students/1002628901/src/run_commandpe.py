"""Runs demo/commandpe/CommandPE.py (copied) with the import shim; plt.show is a no-op.
usage: python run_commandpe.py <copied commandpe dir>"""
import os, sys, runpy, traceback
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
d = sys.argv[1]; os.chdir(d); sys.path.insert(0, d)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt; plt.show = lambda *a, **k: None
try:
    g = runpy.run_path(os.path.join(d, 'CommandPE.py'), run_name='__main__')
    for name, ts, rs in zip(g['_scenario_names'], g['plot_times'], g['plot_rungs']):
        changes = [(round(float(t), 1), r) for i, (t, r) in enumerate(zip(ts, rs)) if i == 0 or rs[i-1] != r]
        print(f"[rungs] {name}: max rung index {max(rs)}; changes {changes}")
    e = g['elcbr']
    print(f"[cbr] last scenario ELCBR: stored={e.scenario_cnt}, duplicates skipped={e.duplicate_scenario_cnt}")
except Exception:
    traceback.print_exc(); sys.exit(3)
