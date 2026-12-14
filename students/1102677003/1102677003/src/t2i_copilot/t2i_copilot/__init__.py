"""Re-implementation of T2I-Copilot (Chen et al., ICCV 2025) with Google ADK and Gemini.

The package has two layers:

* ``copilot.py`` - the three agents as plain Python, driven by an ``LLMBackend``.
  Used by the experiment runner because it is fast, deterministic in control flow
  and easy to ablate.
* ``agent.py`` - the same agents wired as a Google ADK 2.0 ``Workflow`` graph
  (``root_agent``), with a human-in-the-loop ``RequestInput`` node, for ``adk web``.
"""

__version__ = "0.1.0"

# `adk web` loads `<package>.agent.root_agent`. Import it only when ADK is installed,
# so that the experiment code and the tests also work without it.
try:  # pragma: no cover
    import google.adk  # noqa: F401
except ImportError:  # pragma: no cover
    pass
else:  # pragma: no cover
    from . import agent  # noqa: F401
