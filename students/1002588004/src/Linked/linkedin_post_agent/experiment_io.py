"""UTF-8 JSON and newline-delimited records for both comparison CLIs."""
import json


def emit(value):
    return json.dumps(value, ensure_ascii=False)


def write_record(output, record):
    if output:
        output.write(emit(record) + "\n")
        output.flush()
