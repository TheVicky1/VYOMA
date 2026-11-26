#!/usr/bin/env bash
# One-command constrained Linux Docker rehearsal for macOS (Apple Silicon & Intel).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
cd "$REPO_ROOT"

HOST_ARCH="$(uname -m)"
TARGET_PLATFORM="${MONSOON_DOCKER_PLATFORM:-linux/amd64}"
EMULATED="false"
if [[ "$HOST_ARCH" == "arm64" || "$HOST_ARCH" == "aarch64" ]] && [[ "$TARGET_PLATFORM" == "linux/amd64" ]]; then
  EMULATED="true"
fi

PREBUILT_IMAGE="${MONSOON_REHEARSAL_IMAGE:-}"
IMAGE_TAG="${PREBUILT_IMAGE:-monsoon-rehearsal:amd64}"
RUN_ID="run-$(date -u +%Y%m%dT%H%M%SZ)-$$"
CONTAINER_NAME="monsoon-rehearsal-${RUN_ID}"
OUT_DIR="reports/platform/linux-runs/${RUN_ID}"
mkdir -p "$OUT_DIR"
OUT_DIR_ABS="$(cd "$OUT_DIR" && pwd)"

git rev-parse HEAD > "$OUT_DIR/source-commit.txt" 2>/dev/null || echo "unknown" > "$OUT_DIR/source-commit.txt"
git status --short > "$OUT_DIR/source-status.txt" 2>/dev/null || true

echo "=== Monsoon Twin Linux Rehearsal (macOS) ==="
echo "Host arch      : $HOST_ARCH"
echo "Target platform: $TARGET_PLATFORM (emulated=$EMULATED)"
echo "Image          : $IMAGE_TAG"
echo "Run ID         : $RUN_ID"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is not installed or not on PATH." | tee "$OUT_DIR/build-error.txt" >&2
  exit 2
fi

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker daemon is not running. Start Docker Desktop and retry." | tee "$OUT_DIR/build-error.txt" >&2
  exit 2
fi

MEM_BYTES="$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0)"
if [[ "$MEM_BYTES" =~ ^[0-9]+$ ]] && (( MEM_BYTES > 0 && MEM_BYTES < 6710886400 )); then
  MEM_GIB="$(awk "BEGIN {printf \"%.2f\", $MEM_BYTES / 1073741824}")"
  echo "ERROR: Docker VM memory is ${MEM_GIB} GiB (< 6.25 GiB). Increase Docker Desktop Memory to >= 8 GB." | tee "$OUT_DIR/build-error.txt" >&2
  exit 2
fi

set +e
if [[ -n "$PREBUILT_IMAGE" ]]; then
  echo "[1/4] Pulling prebuilt rehearsal image ($IMAGE_TAG)..."
  docker pull --platform "$TARGET_PLATFORM" "$IMAGE_TAG" 2>&1 | tee "$OUT_DIR/build.log"
  BUILD_EXIT=${PIPESTATUS[0]}
else
  echo "[1/4] Building rehearsal image locally ($TARGET_PLATFORM)..."
  if docker buildx version >/dev/null 2>&1; then
    docker buildx build --platform "$TARGET_PLATFORM" --load -f scripts/platform/linux/Dockerfile -t "$IMAGE_TAG" . 2>&1 | tee "$OUT_DIR/build.log"
    BUILD_EXIT=${PIPESTATUS[0]}
  else
    DOCKER_DEFAULT_PLATFORM="$TARGET_PLATFORM" docker build -f scripts/platform/linux/Dockerfile -t "$IMAGE_TAG" . 2>&1 | tee "$OUT_DIR/build.log"
    BUILD_EXIT=${PIPESTATUS[0]}
  fi
fi
set -e

if [[ "$BUILD_EXIT" -ne 0 ]]; then
  echo "Build/pull failed with exit code $BUILD_EXIT (see build.log)." > "$OUT_DIR/build-error.txt"
  cat > "$OUT_DIR/host-info.json" <<EOF
{
  "host_os": "$(uname -s)",
  "host_arch": "$HOST_ARCH",
  "container_platform": "$TARGET_PLATFORM",
  "emulated": $EMULATED,
  "docker_vm_mem_bytes": $MEM_BYTES,
  "image_tag": "$IMAGE_TAG",
  "build_exit_code": $BUILD_EXIT,
  "container_exit_code": null
}
EOF
  echo "FAIL (build_exit=$BUILD_EXIT): Evidence saved to $OUT_DIR" >&2
  exit "$BUILD_EXIT"
fi

echo "[2/4] Running constrained container ($CONTAINER_NAME)..."
chmod 0777 "$OUT_DIR" || true
set +e
docker run \
  --platform "$TARGET_PLATFORM" \
  --name "$CONTAINER_NAME" \
  --network none \
  --cpus 4 \
  --memory 6g \
  --memory-swap 6g \
  --pids-limit 128 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --mount "type=bind,source=${REPO_ROOT},target=/sub,readonly" \
  --mount "type=bind,source=${OUT_DIR_ABS},target=/tmp/rehearsal" \
  "$IMAGE_TAG"
CONTAINER_EXIT=$?
set -e
chmod 0755 "$OUT_DIR" || true

echo "[3/4] Collecting evidence into $OUT_DIR..."
docker logs "$CONTAINER_NAME" > "$OUT_DIR/container-logs.txt" 2>&1 || true
docker inspect "$CONTAINER_NAME" --format '{{json .State}}' > "$OUT_DIR/container-state.json" 2>/dev/null || true
docker inspect "$CONTAINER_NAME" --format '{{json .HostConfig}}' > "$OUT_DIR/container-limits.json" 2>/dev/null || true
docker image inspect "$IMAGE_TAG" --format '{{.Id}}' > "$OUT_DIR/image-id.txt" 2>/dev/null || true

OOM_KILLED="unknown"
SUMMARY_PASSED="false"
if command -v python3 >/dev/null 2>&1; then
  read -r OOM_KILLED SUMMARY_PASSED < <(python3 - "$OUT_DIR" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
oom = "unknown"
passed = "false"
st = d / "container-state.json"
if st.is_file():
    try:
        oom = str(bool(json.loads(st.read_text()).get("OOMKilled", False))).lower()
    except Exception:
        pass
sm = d / "summary.json"
if sm.is_file():
    try:
        passed = str(bool(json.loads(sm.read_text()).get("passed", False))).lower()
    except Exception:
        pass
print(oom, passed)
PY
)
fi

cat > "$OUT_DIR/host-info.json" <<EOF
{
  "host_os": "$(uname -s)",
  "host_arch": "$HOST_ARCH",
  "container_platform": "$TARGET_PLATFORM",
  "emulated": $EMULATED,
  "docker_vm_mem_bytes": $MEM_BYTES,
  "image_tag": "$IMAGE_TAG",
  "container_name": "$CONTAINER_NAME",
  "build_exit_code": 0,
  "container_exit_code": $CONTAINER_EXIT,
  "oom_killed": "$OOM_KILLED",
  "summary_passed": "$SUMMARY_PASSED"
}
EOF

echo "[4/4] Summary:"
if [[ "$CONTAINER_EXIT" -eq 0 ]] && [[ "$SUMMARY_PASSED" == "true" ]] && [[ "$OOM_KILLED" == "false" ]]; then
  echo "PASS: Rehearsal succeeded (exit=0, passed=true, OOMKilled=false). Share folder: $OUT_DIR"
  exit 0
else
  echo "FAIL (exit=$CONTAINER_EXIT, passed=$SUMMARY_PASSED, OOMKilled=$OOM_KILLED): Inspect $OUT_DIR and share folder: $OUT_DIR" >&2
  if [[ "$CONTAINER_EXIT" -ne 0 ]]; then
    exit "$CONTAINER_EXIT"
  fi
  exit 1
fi
