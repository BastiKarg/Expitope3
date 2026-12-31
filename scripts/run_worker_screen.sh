#!/usr/bin/env bash
# Start the persistent worker in a detached screen session, keeping models and
# the sequence database loaded between jobs. Run from any directory.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
session=${EXPITOPE_SCREEN:-expitope3-worker}
command -v screen >/dev/null 2>&1 || { echo 'screen is not installed.' >&2; exit 2; }

# main.py holds no lock and claiming a job file is not atomic, so a second
# worker on the same queue would race the first for the same job. Refuse to
# start one. This checks only sessions of the invoking account; a worker
# started by the service account is invisible here.
if screen -ls "$session" 2>/dev/null | grep -qE "[0-9]+\.${session}([[:space:]]|$)"; then
    echo "Session '$session' already exists; refusing to start a second worker." >&2
    echo "Attach with: screen -r $session" >&2
    exit 3
fi

mkdir -p logs
log=logs/${session}-$(date +%Y%m%d-%H%M%S).log
printf -v quoted '%q ' bash scripts/run_worker.sh "$@"
screen -dmS "$session" bash -c "exec ${quoted}>>${log@Q} 2>&1"

printf 'Worker started in screen session %s.\n' "$session"
printf 'Attach:  screen -r %s\n' "$session"
printf 'Log:     %s\n' "$log"
printf 'Startup loads the models and takes a while before jobs are consumed.\n'
