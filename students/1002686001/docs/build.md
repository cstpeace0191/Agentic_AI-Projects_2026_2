# Build

There is nothing to compile. Python runs the code directly.

## Environment

| Item | Value |
|---|---|
| OS | Windows 11 x64 |
| Python | 3.12 or newer (developed with 3.14) |
| Main packages | google-adk 2.15.1, google-genai 2.34.0, python-dotenv 1.2.4 |

## Install

```bash
cd src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Remake the data (optional)

The data files are already included. These commands make the same files again. Run them in this order.

```bash
python data/make_data.py
python data/extend_test.py
python data/make_fresh_test.py
```

## Executable

`execution_files/` is empty because this project has no executable file.
