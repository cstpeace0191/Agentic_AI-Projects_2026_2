"""Defect 18 check: rewind an ImprovedRomancerObject, then replay forward (forward_simulation ->
reassert_logpoint). One case per log type that the static review flagged."""
import os, sys, traceback
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
from romancer.environment.object import ImprovedRomancerObject, LoggedSet, LoggedDict, LoggedList

def case(label, setup, change):
    o = ImprovedRomancerObject(environment=None, time=0.0)
    setup(o)
    o.forward_simulation(10.0)
    change(o)                 # logged at t=10
    o.forward_simulation(20.0)
    try:
        o.rewind(5.0)         # revert_logpoint path
        back = 'rewind ok'
    except Exception as e:
        print(f"{label:<34} rewind  -> {type(e).__name__}: {e}"); return
    try:
        o.forward_simulation(20.0)  # reassert_logpoint path (replay of the stored future)
        print(f"{label:<34} {back}; replay ok")
    except Exception as e:
        fr = traceback.extract_tb(e.__traceback__)[-1]
        print(f"{label:<34} {back}; replay -> {type(e).__name__}: {e}  (object.py:{fr.lineno})")

case('attribute set (AttrSetLog)', lambda o: setattr(o, 'x', 1), lambda o: setattr(o, 'x', 2))
case('attribute added (AttrAdditionLog)', lambda o: None, lambda o: setattr(o, 'y', 1))
case('LoggedList append', lambda o: setattr(o, 'l', LoggedList([], o, 'l')), lambda o: o.l.append(1))
case('LoggedSet add', lambda o: setattr(o, 's', LoggedSet(set(), o, 's')), lambda o: o.s.add(1))
case('LoggedDict new key', lambda o: setattr(o, 'd', LoggedDict({}, o, 'd')), lambda o: o.d.__setitem__('k', 1))
