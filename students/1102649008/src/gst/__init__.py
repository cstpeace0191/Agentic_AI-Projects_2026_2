"""Guided-Structured Templates (Dang et al., EMNLP 2025) - prompting reimplementation on Google ADK.

Modules
-------
data       load BFCL files and sample a reproducible subset
prompts    system prompts for each experimental condition
parser     turn model text into a list of function calls
checker    AST-style comparison with BFCL possible answers
validator  schema validation used by the Revalidation Loop extension
runner     model backends (Google ADK / offline mock) and per-case evaluation
run_eval   command-line entry point for experiments
report     tables, error breakdown, McNemar tests, examples
stats      exact McNemar test
"""

__version__ = "1.0.0"
