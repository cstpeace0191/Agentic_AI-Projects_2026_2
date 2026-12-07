#!/bin/bash
# Live demo launcher (see docs/run.md). Usage: JETSON_HOST=<ssh-alias> ./run_demo.sh start|stop
exec "$(dirname "$0")/../src/demo/demo_thor.sh" "${1:-start}"
