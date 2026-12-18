# Deploy: retry the image pull from ghcr.io

## What shipped
The API deploy (`.github/actions/deploy-stack/action.yml`, step `[2/6]`, used by both staging and production CD)
now retries `docker pull` up to **4 times**, waiting 10, 20 and 30 s between attempts. After the 4th failure it
prints `::error::[<env>] docker pull failed 4 times; the running stack was not touched` and fails, as before.
Branch `ci/deploy-pull-retry`. The FE deploy script (`deploy/web-deploy.sh` in the FE repo) gets the same change
in its own PR.

## Why
Two deploys failed on 2026-12-18 at the pull step, with no code at fault:

| Run | Repo | Error |
|---|---|---|
| FE CD (staging) 50366468916, `5f430827` | FE | `failed to copy: read tcp [2a02:c207:…]:33794->[2606:50c0:8002::154]:443: read: connection reset by peer` |
| API CD (staging) 50397680049, `d0c46ee3` | API | the same error, to `[2606:50c0:8001::154]:443` |

The VPS's IPv6 connection to ghcr.io drops mid-layer now and then. Both succeeded on a manual "re-run failed
jobs". The step ran `docker pull` once, so a single reset failed the whole deploy.

## How
| Decision | Choice | Why |
|---|---|---|
| Retry the pull only | yes | It is the step that failed; a pull by digest is idempotent and keeps the layers it already has, so a retry resumes |
| Attempts / waits | 4, waits 10/20/30 s (≤60 s extra) | Enough for a transient reset; well inside the 15 min `command_timeout` |
| `set -euo pipefail` | kept | `docker pull … && break` inside the loop is not subject to `-e`; the explicit `exit 1` after the last attempt keeps a real outage failing loudly |
| Force IPv4 on the VPS (`gai.conf`) | not done | A host-wide network change for every site on the VPS; out of scope for a pipeline fix |
| Retry the whole job in Actions | not done | Would redo the build and the scp; the failure is only the pull |

## What's involved
- `.github/actions/deploy-stack/action.yml`: the `[2/6]` block (loop after `docker login`).
- No secrets, variables or workflow inputs change.

## Verification
- The loop was run locally under `set -euo pipefail` with a fake `docker` that fails N times: succeeds on attempt
  1, 3 and 4 (exit 0), and on 4 failures prints the error and exits 1.
- YAML parses. CI checks the workflow files; the real proof is the next staging deploy, which runs this step.

## Operate / roll back
Nothing to run. To roll back, revert the PR; the step goes back to a single `docker pull`. If a pull fails all 4
times, the running stack is untouched (the swap happens in later steps); re-run the failed job once the network
is back.

## Follow-ups
- If resets keep happening, consider preferring IPv4 for ghcr.io on the VPS (a host-level change, Adebayo's call).
