# Server access and operations

## Find RStudio Server

Connect to the university host using your existing SSH access in MobaXterm.
From its terminal run `bash scripts/check_server_access.sh` in the checkout.
The script reports the hostname, R executables, service state and listening TCP
ports. If the checkout is not present yet, copy the commands from the script into
the SSH terminal. These checks do not require changing server configuration.

An active `rstudio-server` service and a listening port usually indicate RStudio
Server or Posit Workbench. A service may also be managed by the university under
a different name or behind a proxy. Ask the administrator for the public URL if
the service is not visible to your account.

If the service listens on port 8787 on the host and SSH forwarding is allowed,
create an SSH tunnel from your computer:

```bash
ssh -N -L 8787:127.0.0.1:8787 USER@HOST
```

Open http://127.0.0.1:8787 while the tunnel is running. Replace USER and HOST
with the SSH login and hostname. In MobaXterm use Tunneling, New SSH tunnel,
local port 8787, remote server 127.0.0.1, remote port 8787, and your SSH host.
If the service uses another port or a separate host, use the actual values.
The university may require VPN, SSO or its own proxy URL.

RStudio is an optional development interface. Shiny can run as its own process.
For deployment, follow `online_server/README.md` in the private checkout and
coordinate HTTPS and WebSocket routing with the server operator.

## Local configuration

`EXPITOPE_WORKERS` limits child processes per job. It defaults to 8 and is capped
at the CPU count reported by Python. Set it in the worker environment, for
example `EXPITOPE_WORKERS=4 bash scripts/run_worker.sh`. This limit does not cap
threads created by other libraries or total RAM. Choose a value appropriate to
the allocation provided by the university scheduler.

Both database search modes divide the number of entries by the effective worker
count and distribute any remainder across the first blocks. There is one block
per worker, or fewer if the database has fewer entries. Offsets preserve the
original entry positions.

The private app accepts `EXPITOPE_ACTIVE_JOBS_PER_USER` (default 2) and
`EXPITOPE_QUEUE_LIMIT` (default 100). These are admission checks and are not
atomic across multiple Shiny processes. A single worker should use each queue.

The interface shows job state and elapsed time. It does not estimate remaining
time because the worker does not report a reliable fraction complete. Failed
desktop jobs can restore their input settings for manual resubmission. After an
unexpected worker exit, inspect the job log and queue before resubmitting.
Running jobs cannot currently be cancelled from the interface.

Jobs are selected by oldest queue file modification time. Result manifests include
the code revision, data release when available, input settings and configured
worker limit. The limit may exceed the actual CPU count.
