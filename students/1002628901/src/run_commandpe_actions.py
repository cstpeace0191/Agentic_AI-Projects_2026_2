"""Defect 2 check: the shipped CommandPE ladder has `actions = []` on every rung, so the demo never
takes an action. Here the rung reached at t=600 s gets one of the action tuples that
CommandPEscenarios.py itself defines (low_stress_action), then CommandPE.py runs unchanged.
usage: python run_commandpe_actions.py <copied commandpe dir>"""
import os, sys, runpy, traceback
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
d = sys.argv[1]; os.chdir(d); sys.path.insert(0, d)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt; plt.show = lambda *a, **k: None
import CommandPEscenarios as sc
sc.rung2.actions = [sc.low_stress_action]
try:
    runpy.run_path(os.path.join(d, 'CommandPE.py'), run_name='__main__')
    print('[result] finished without error')
except Exception as e:
    tb = traceback.extract_tb(e.__traceback__)
    print(f'[result] {type(e).__name__}: {e}')
    for fr in tb[-4:]:
        print('   ', fr.filename.split('romancer/')[-1], fr.lineno, fr.line)
