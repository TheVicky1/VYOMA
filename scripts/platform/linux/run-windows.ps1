# One-command constrained Linux Docker rehearsal for Windows (WSL2 / Docker Desktop).
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..\..")).Path
Push-Location $RepoRoot

try {
    $HostArch = $env:PROCESSOR_ARCHITECTURE
    $TargetPlatform = if ($env:MONSOON_DOCKER_PLATFORM) { $env:MONSOON_DOCKER_PLATFORM } else { "linux/amd64" }
    $ImageTag = "monsoon-rehearsal:amd64"
    $RunId = "run-" + (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ") + "-" + $PID
    $ContainerName = "monsoon-rehearsal-$RunId"
    $OutDir = Join-Path "reports\platform\linux-runs" $RunId

    Write-Host "=== Monsoon Twin Linux Rehearsal (Windows) ==="
    Write-Host "Host arch      : $HostArch"
    Write-Host "Target platform: $TargetPlatform"
    Write-Host "Run ID         : $RunId"

    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Write-Error "Docker is not installed or not on PATH. Install Docker Desktop (WSL2) first."
        exit 2
    }

    docker info | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Docker daemon is not running. Start Docker Desktop (Linux containers) and retry."
        exit 2
    }

    Write-Host "[1/4] Building rehearsal image ($TargetPlatform)..."
    docker build --platform $TargetPlatform -f scripts/platform/linux/Dockerfile -t $ImageTag .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[2/4] Running constrained container ($ContainerName)..."
    $ErrorActionPreference = "Continue"
    docker run `
        --platform $TargetPlatform `
        --name $ContainerName `
        --network none `
        --cpus 4 `
        --memory 6g `
        --memory-swap 6g `
        --pids-limit 128 `
        --read-only `
        --cap-drop ALL `
        --security-opt no-new-privileges `
        --tmpfs /tmp:rw,nosuid,nodev,size=128m `
        --mount "type=bind,source=$RepoRoot,target=/sub,readonly" `
        $ImageTag
    $ContainerExit = $LASTEXITCODE
    $ErrorActionPreference = "Stop"

    Write-Host "[3/4] Collecting evidence into $OutDir..."
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    docker cp "${ContainerName}:/tmp/rehearsal/." "$OutDir\" 2>$null
    docker inspect $ContainerName --format '{{json .State}}' | Out-File (Join-Path $OutDir "container-state.json") -Encoding utf8
    docker inspect $ContainerName --format '{{json .HostConfig}}' | Out-File (Join-Path $OutDir "container-limits.json") -Encoding utf8
    docker image inspect $ImageTag --format '{{.Id}}' | Out-File (Join-Path $OutDir "image-id.txt") -Encoding utf8
    git rev-parse HEAD | Out-File (Join-Path $OutDir "source-commit.txt") -Encoding utf8
    git status --short | Out-File (Join-Path $OutDir "source-status.txt") -Encoding utf8
    @{
        host_os = "Windows"
        host_arch = $HostArch
        container_platform = $TargetPlatform
        emulated = $false
        container_name = $ContainerName
        container_exit_code = $ContainerExit
    } | ConvertTo-Json | Out-File (Join-Path $OutDir "host-info.json") -Encoding utf8

    Write-Host "[4/4] Summary:"
    if ($ContainerExit -eq 0 -and (Test-Path (Join-Path $OutDir "summary.json"))) {
        Write-Host "PASS: Rehearsal succeeded. Evidence saved to: $OutDir"
    } else {
        Write-Warning "FAIL (exit=$ContainerExit): Inspect $OutDir (summary.json, error.txt, server.log)"
    }
    exit $ContainerExit
}
finally {
    Pop-Location
}
