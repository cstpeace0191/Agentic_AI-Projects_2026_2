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

## Files in execution_files/

These are Windows start scripts written by hand. There is no build step, so there is no `.exe`.

| File | What it does |
|---|---|
| `run_web.bat` | Starts the web page |
| `train.bat` | Starts training |
| `train_quick.bat` | Starts a short training check |
| `run_web_quick.bat` | Starts the web page with the result of the short check |
| `key.bat` | The others call it. If there is no API key yet, it makes `src/.env` and opens it in Notepad. |
| `setup.bat` | The others call it. The first time, it installs the packages in `%LOCALAPPDATA%\ace1002686001` (about 1 minute or more). You can delete that folder later. It needs Python 3.12 or newer (or uv). |
