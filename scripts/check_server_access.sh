#!/usr/bin/env bash
# Read-only diagnostics for a Linux host. Run in your SSH terminal.
printf 'Host: '
hostname -f 2>/dev/null || hostname
printf '\nR: '
command -v R || true
printf 'Rscript: '
command -v Rscript || true
printf '\nRStudio Server service: '
if command -v systemctl >/dev/null 2>&1; then
  systemctl is-active rstudio-server 2>/dev/null || true
else
  printf 'systemctl unavailable\n'
fi
if command -v rstudio-server >/dev/null 2>&1; then
  rstudio-server status 2>&1 || true
fi
printf '\nListening TCP ports:\n'
if command -v ss >/dev/null 2>&1; then
  ss -ltn
else
  printf 'ss unavailable\n'
fi
