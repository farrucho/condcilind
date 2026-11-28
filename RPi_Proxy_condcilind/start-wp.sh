#!/bin/bash
# Starts the video stream and the proxy. Uses .venv if it exists, otherwise the system python3.
# Only the process started by this script (pid in .proxy.pid) is stopped: other experiments on the Pi are not touched.
cd "$(dirname "$0")"

sh ./video-stream.sh > /dev/null 2>&1 &

PY=python3
[ -x .venv/bin/python3 ] && PY=.venv/bin/python3

if [ -f .proxy.pid ]; then
    kill "$(cat .proxy.pid)" 2>/dev/null
    rm -f .proxy.pid
fi
$PY main.py > /dev/null 2>&1 &
echo $! > .proxy.pid
