#!/bin/bash
# Runs the real checks in a real terminal for the screen recording. Commands are echoed with a "$ " prefix, then executed for real.
cd /workspace/rayls-w6-canton-vs-ethereum
run(){ printf '\033[1;33m$\033[0m \033[1m%s\033[0m\n' "$1"; sleep 0.5; eval "$1"; echo; sleep 0.9; }
clear; sleep 0.6
run "python3 verify.py"; sleep 2.6
clear
run "python3 show_proofs.py raylspn2"; sleep 2.4
run "python3 verify.py | tail -n 1"
touch /tmp/real_run_done
sleep 30

