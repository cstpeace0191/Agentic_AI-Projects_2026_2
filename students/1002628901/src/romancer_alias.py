"""Import shim used only for the verification runs (no repository file is modified).
environment.py:6 imports `romancer.romancer.supervisor.supervisor`, which does not exist
when the package is installed as README says (pip install -r requirements.txt -> -e romancer).
This finder maps every `romancer.romancer.X` name onto the already-installed `romancer.X` module,
so both spellings refer to the very same module objects."""
import importlib, importlib.abc, importlib.util, sys

class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    PREFIX = 'romancer.romancer'
    def find_spec(self, name, path, target=None):
        if name == self.PREFIX or name.startswith(self.PREFIX + '.'):
            return importlib.util.spec_from_loader(name, self)
        return None
    def create_module(self, spec):   # the installed romancer.X itself
        real = 'romancer' + spec.name[len(self.PREFIX):]
        return importlib.import_module(real)
    def exec_module(self, module):
        pass

def install():
    if not any(isinstance(f, _Alias) for f in sys.meta_path):
        sys.meta_path.insert(0, _Alias())
