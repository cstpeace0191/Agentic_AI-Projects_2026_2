# Runs demo/hotline/hotline_demo.py exactly as its __main__ block does, with the import shim.
import os, sys, runpy
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
demo_dir = sys.argv[1]
os.chdir(demo_dir); sys.path.insert(0, demo_dir)
runpy.run_path(os.path.join(demo_dir, 'hotline_demo.py'), run_name='__main__')
