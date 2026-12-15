"""List the exact model names the key can use. Makes no generation calls.

The run script needs exact API names (for example "gemma-4-31b-it"), which the
AI Studio quota page does not show. Listing models reads metadata only.

Usage: .venv/bin/python list_models.py
"""


import signal
# Let "| head" end this script quietly instead of with a BrokenPipeError.
signal.signal(signal.SIGPIPE, signal.SIG_DFL)

from google import genai

from pas import keys


client = genai.Client(api_key=keys.first_key())
for m in client.models.list():
    name = m.name.removeprefix("models/")
    if any(k in name for k in ("gemma-4", "flash-lite", "3.5-flash")):
        print(f"{name:40} in={m.input_token_limit} out={m.output_token_limit} "
              f"thinking={getattr(m, 'thinking', None)} actions={m.supported_actions}")
