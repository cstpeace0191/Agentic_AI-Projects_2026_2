# Vendored ADK sample (unmodified)

`rewind_session_agent.py` is the `agent.py` of Google ADK's official `rewind_session` sample, copied byte for byte:

- Source: <https://github.com/google/adk-python/blob/v2.16.0/contributing/samples/context_management/rewind_session/agent.py>
- Git blob SHA: `4628cfe38a3954a2f938fdf9b8428b2fec76aa15` (matches the file at tag `v2.16.0`)
- License: Apache License 2.0, Copyright 2026 Google LLC. The full text is in [`LICENSE`](LICENSE), copied from the `google-adk==2.16.0` wheel.

`../replay_rewind_sample.py` imports this agent, swaps its Gemini model for a scripted one, and replays the ten requests of the sample's `main.py`. The sample itself needs a Gemini key and asserts nothing.
