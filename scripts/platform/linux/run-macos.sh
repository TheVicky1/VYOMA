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

IMAGE_TAG="monsoon-rehearsal:amd64"
RUN_ID="run-$(date -u +%Y%m%dT%H%M%SZ)-$$"
CONTAINER_NAME="monsoon-rehearsal-${RUN_ID}"
OUT_DIR="reports/platform/linux-runs/${RUN_ID}"

echo "=== Monsoon Twin Linux Rehearsal (macOS) ==="
echo "Host arch      : $HOST_ARCH"
echo "Target platform: $TARGET_PLATFORM (emulated=$EMULATED)"
echo "Run ID         : $RUN_ID"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is not installed or not on PATH. Install Docker Desktop first." >&2
  exit 2
fi

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker daemon is not running. Start Docker Desktop and retry." >&2
  exit 2
fi

MEM_BYTES="$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0)"
if [[ "$MEM_BYTES" =~ ^[0-9]+$ ]] && (( MEM_BYTES > 0 && MEM_BYTES < 6710886400 )); then
  MEM_GIB="$(awk "BEGIN {printf \"%.2f\", $MEM_BYTES / 1073741824}")"
  echo "ERROR: Docker VM memory is ${MEM_GIB} GiB (< 6.25 GiB). Increase Docker Desktop Memory to at least 8 GB in Settings -> Resources." >&2
  exit 2
fi

echo "[1/4] Building rehearsal image ($TARGET_PLATFORM)..."
if docker buildx version >/dev/null 2>&1; then
  docker buildx build --platform "$TARGET_PLATFORM" --load -f scripts/platform/linux/Dockerfile -t "$IMAGE_TAG" .
else
  DOCKER_DEFAULT_PLATFORM="$TARGET_PLATFORM" docker build -f scripts/platform/linux/Dockerfile -t "$IMAGE_TAG" .
fi

echo "[2/4] Running constrained container ($CONTAINER_NAME)..."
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
  "$IMAGE_TAG"
CONTAINER_EXIT=$?
set -e

echo "[3/4] Collecting evidence into $OUT_DIR..."
mkdir -p "$OUT_DIR"
docker cp "${CONTAINER_NAME}:/tmp/rehearsal/." "$OUT_DIR/" 2>/dev/null || true
docker inspect "$CONTAINER_NAME" --format '{{json .State}}' > "$OUT_DIR/container-state.json" 2>/dev/null || true
docker inspect "$CONTAINER_NAME" --format '{{json .HostConfig}}' > "$OUT_DIR/container-limits.json" 2>/dev/null || true
docker image inspect "$IMAGE_TAG" --format '{{.Id}}' > "$OUT_DIR/image-id.txt" 2>/dev/null || true
git rev-parse HEAD > "$OUT_DIR/source-commit.txt" 2>/dev/null || echo "unknown" > "$OUT_DIR/source-commit.txt"
git status --short > "$OUT_DIR/source-status.txt" 2>/dev/null || true
cat > "$OUT_DIR/host-info.json" <<EOF
{
  "host_os": "$(uname -s)",
  "host_arch": "$HOST_ARCH",
  "container_platform": "$TARGET_PLATFORM",
  "emulated": $EMULATED,
  "docker_vm_mem_bytes": $MEM_BYTES,
  "container_name": "$CONTAINER_NAME",
  "container_exit_code": $CONTAINER_EXIT
}
EOF

echo "[4/4] Summary:"
if [[ "$CONTAINER_EXIT" -eq 0 ]] && [[ -f "$OUT_DIR/summary.json" ]]; then
  echo "PASS: Rehearsal succeeded. Share folder: $OUT_DIR"
else
  echo "FAIL (exit=$CONTAINER_EXIT): Inspect $OUT_DIR (summary.json, error.txt, server.log) and share folder: $OUT_DIR" >&2
fi
exit "$CONTAINER_EXIT"
