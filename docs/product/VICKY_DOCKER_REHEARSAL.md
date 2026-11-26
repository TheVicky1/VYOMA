# Vicky handoff for constrained Linux Docker rehearsal

## Why this is needed

Our genuine model passes local macOS CPU smoke and HTTP tests. That does not prove Linux compatibility, execution under a 6 GB memory cap, read-only filesystems, no network, or a clean installed environment. Docker can test those properties without changing the scientific model. It is a rehearsal tool; the organizer still launches root serve.py and does not require our Dockerfile.

Harshita's current computer has neither docker nor podman on PATH, and no Docker desktop application was found. Therefore the Linux rehearsal has NOT executed here. This is an environment blocker, not a demonstrated model failure. Do not mark the phase complete until an actual container run produces evidence.

## Already verified and still pending

- Genuine current model hashes/metadata and 1/10/14 day smoke pass locally. Model reference is recorded in reports/platform/real_engine_smoke.json; do not assume a newer checkpoint passed without rerunning.
- H1 adversarial lifecycle suite:17 tests pass, including worker failure recovery, slow body timeout recovery, client-wait cancellation while compute continues, busy admission and responsive health. These are in-process tests, not a process kill/restart supervisor proof.
- Unchanged pinned official repository scanner ran locally:15/15, no flags. Saved in reports/platform/official_repo_scan.json. Rerun after final merges.
- Official HTTP validator still needs the real container run. It tests both list and base64 requests; it does NOT test forecast skill, exact null equality, or scientific propagation. Our separate smoke covers null equality.
- Linux CPU/memory constraints, offline/read-only run and Linux dependency resolution remain pending. The image/harness below is prepared but not Docker-executed on Harshita's machine.

## Before running

1. Install/start Docker Desktop using Linux containers on Windows, or Docker Engine on Linux. WSL2 backend on Windows is suitable.
2. Confirm `docker version` shows both client and server, and `docker info` works. Allocate at least4 CPUs and more than6 GB RAM to the Docker VM so a6 GB container can start; host/Docker overhead requires extra memory.
3. Work from repository root after merging the H1 changes and these rehearsal files. Use a clean feature branch and preserve other work. Do not edit checkpoints merely to make the harness pass.
4. Confirm serve.py, artifacts, checkpoints, demo_inputs and scripts/platform/linux files are present. Resolve Git LFS objects if used.
5. Build has internet access to install dependencies and fetch official tooling. The actual runtime has none. No secrets, credentials or external training archives are needed in the image.

## Commands for Windows PowerShell

Run each command separately from the repository root:

```powershell
docker version
docker info
docker build --pull -f scripts/platform/linux/Dockerfile -t monsoon-h1-rehearsal .
docker image inspect monsoon-h1-rehearsal --format '{{.Id}}'
```

Use a new container name for every run. Do not add --rm: stopped containers retain /tmp evidence for docker cp.

```powershell
docker run --name monsoon-h1-run-01 --network none --cpus 4 --memory 6g --memory-swap 6g --pids-limit 128 --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,nodev,size=128m --mount "type=bind,source=$($PWD.Path),target=/sub,readonly" monsoon-h1-rehearsal
```

Even if it exits with failure, collect the evidence:

```powershell
New-Item -ItemType Directory -Force reports/platform/linux-run-01
docker cp monsoon-h1-run-01:/tmp/rehearsal/. reports/platform/linux-run-01/
docker inspect monsoon-h1-run-01 --format '{{json .State}}' | Out-File reports/platform/linux-run-01/container-state.json -Encoding utf8
docker inspect monsoon-h1-run-01 --format '{{json .HostConfig}}' | Out-File reports/platform/linux-run-01/container-limits.json -Encoding utf8
docker image inspect monsoon-h1-rehearsal --format '{{.Id}}' | Out-File reports/platform/linux-run-01/image-id.txt -Encoding utf8
git rev-parse HEAD | Out-File reports/platform/linux-run-01/source-commit.txt -Encoding utf8
git status --short | Out-File reports/platform/linux-run-01/source-status.txt -Encoding utf8
```

Read summary.json, official_validator.txt, server.log, official_repo_scan.json and any error.txt. After copying and checking evidence, optional cleanup:

```powershell
docker rm monsoon-h1-run-01
```

On Bash/Linux use the same docker run command with `--mount "type=bind,source=$PWD,target=/sub,readonly"`; substitute mkdir -p and ordinary `>` redirection for PowerShell file commands. All other container arguments are the same.

## What the harness does

- Uses Linux Python3.12 and PyTorch CPU wheels; records installed versions and runs pip check.
- Fetches unchanged official modules at commit689c8798bbff7f318a1e74878a6985abc646080a during BUILD and records their hashes.
- Runs as non-root uid10001, root filesystem read-only, repo mounted read-only, only /tmp writable.
- Explicitly proves a repository write is denied. Reads cgroup CPU/memory configuration for evidence.
- Starts genuine `python /sub/serve.py --port 8000`; no mock flag.
- Polls readiness with official client, then runs unchanged official schema validator inside the container.
- Scans the exact mounted repository with official scanner.
- Runs observed-input 1/10/14-day calls, checks complete response times below5s and repeated ten-day equality, records sizes and memory peak where available.
- Terminates the server and writes summary and logs, including on ordinary failures.

Both validator and server are in the same container. `--network none` still provides loopback. Do not publish ports or call localhost from the host: that is not a valid way to reach this network-isolated container.

## Pass criteria

Container exit0; summary passed=true; genuine model identity; readiness<=120s; all official checks pass; no scanner flags; observed HTTP calls<5s; repeated outputs equal; repo write denied; confirmed4 CPU and6g memory settings; container State.OOMKilled=false. Inspect records rather than assuming a printed success line means every release requirement is met.

Docker6g is6 GiB. The organizer text says6 GB without defining units; leave margin well below either interpretation. Container memory includes server, validator, logs and tmpfs, so this is stricter than measuring model tensors alone. CPU quota limits CPU time, not necessarily thread count. Engine also sets Torch threads4.

## Failure interpretation and ownership

| Symptom | Meaning and next action | Owner |
| --- | --- | --- |
| Cannot connect to Docker daemon | Docker Desktop stopped, wrong Windows-container mode, missing permissions or VM resources; fix host setup | Vicky running rehearsal |
| Image dependency/download failure | Build-time network, index/wheel or dependency conflict; keep log; do not count as engine failure | Harshita packaging, Vicky engine pins |
| Container exits137 or OOMKilled=true | Memory/pids pressure; inspect cgroup/container state, do not simply raise limits for a passing result | Vicky engine; Harshita serving overhead |
| Metadata/hash/checkpoint error | Incomplete or mismatched artifact bundle; deliver exact compatible files | Vicky |
| Ready timeout | Startup import/load/warmup failure; inspect server.log | Split by traceback owner |
| HTTP500 physical validation | Scientific output invalid or transport contract error; reproduce exact input | Vicky output; Harshita wrapper |
| Schema/base64/redirect failure | Official wire incompatibility | Harshita |
| Response>=5s | Full path too slow, not just model compute; profile parsing/serialization and engine | Both, respective files |
| Read-only error | Runtime writes outside /tmp or relative-path assumptions | File owner |
| Repo scanner flags | Review actual flagged files; do not conceal code or archives | File owner, Harshita final audit |
| Other process cannot see endpoint | Host networking expectations conflict with network none | Run client inside same container |

## Important limits

This image is not claimed to be the organizer image. Matching constraints improves confidence but cannot guarantee identical hardware speed or hidden scores. Dependency versions are resolved at build time; retain image ID and package snapshot, and rebuild/retest after dependency changes. Native Windows torch timings are not Linux rehearsal evidence. On Apple Silicon emulation changes performance; prefer native Linux x86_64/Windows WSL2 x86_64 for closer hardware architecture alignment where available.

No scientific architecture changes, production fallback, artificial shock response or relaxed validator rules are authorized by a rehearsal failure. H2 skill/causality scores, product/dashboard defects, package build portability, dependency vulnerability advisories and final brief remain separate acceptance work.

Send Harshita the evidence folder, image ID, source commit/status, exact command and any failures. Do not send only a screenshot or claim pass without artifacts.

## Strengthened release harness

The current harness also records the source/artifact release manifest and Linux environment constraints, verifies exact official source digests, enforces a four-core quota and memory limit, validates physical responses, runs at least ten repeated ten-day requests and records p50/p95/max. A memory peak below the conservative 6 GB boundary is required; missing cgroup evidence fails rather than silently passing. Git is installed in the rehearsal image for source identity. Repository inventory is reverified at the end.

Export `docker inspect monsoon-h1-run-01` as `container-inspect.json` alongside summary/logs. Preserve the image ID and full commands. Review the generated `linux.constraints.txt`, use it as requirements/release-linux.constraints.txt and rebuild/retest before claiming pinned Linux dependency reproducibility. The macOS snapshots do not certify Linux. Root LICENSE/NOTICE now cover original code under MIT; Vicky still needs to confirm data/static-field provenance and redistribution terms.

Final reviewed evidence must reference the clean final commit, checkpoint and complete inventory, not the current development working tree. See docs/submission/reviewed-evidence.example.json. No Docker execution has been established by preparing these files.
