# One-command constrained Linux Docker rehearsal for Windows (WSL2 / Docker Desktop).
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..\..")).Path
Push-Location $RepoRoot

try {
    $HostArch = $env:PROCESSOR_ARCHITECTURE
    $TargetPlatform = if ($env:MONSOON_DOCKER_PLATFORM) { $env:MONSOON_DOCKER_PLATFORM } else { "linux/amd64" }
    $PrebuiltImage = if ($env:MONSOON_REHEARSAL_IMAGE) { $env:MONSOON_REHEARSAL_IMAGE } else { "" }
    $ImageTag = if ($PrebuiltImage) { $PrebuiltImage } else { "monsoon-rehearsal:amd64" }
    $RunId = "run-" + (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ") + "-" + $PID
    $ContainerName = "monsoon-rehearsal-$RunId"
    $OutDir = Join-Path "reports\platform\linux-runs" $RunId
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $OutDirAbs = (Resolve-Path $OutDir).Path

    git rev-parse HEAD | Out-File (Join-Path $OutDir "source-commit.txt") -Encoding utf8
    git status --short | Out-File (Join-Path $OutDir "source-status.txt") -Encoding utf8

    Write-Host "=== Monsoon Twin Linux Rehearsal (Windows) ==="
    Write-Host "Host arch      : $HostArch"
    Write-Host "Target platform: $TargetPlatform"
    Write-Host "Image          : $ImageTag"
    Write-Host "Run ID         : $RunId"

    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        "Docker is not installed or not on PATH." | Out-File (Join-Path $OutDir "build-error.txt") -Encoding utf8
        exit 2
    }

    $ErrorActionPreference = "Continue"
    docker info *>&1 | Out-File (Join-Path $OutDir "docker_info.txt") -Encoding utf8
    $InfoExit = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($InfoExit -ne 0) {
        "Docker daemon is not running." | Out-File (Join-Path $OutDir "build-error.txt") -Encoding utf8
        exit 2
    }

    $ErrorActionPreference = "Continue"
    if ($PrebuiltImage) {
        Write-Host "[1/4] Pulling prebuilt rehearsal image ($ImageTag)..."
        docker pull --platform $TargetPlatform $ImageTag *>&1 | Tee-Object -FilePath (Join-Path $OutDir "build.log")
        $BuildExit = $LASTEXITCODE
    } else {
        Write-Host "[1/4] Building rehearsal image locally ($TargetPlatform)..."
        docker build --platform $TargetPlatform -f scripts/platform/linux/Dockerfile -t $ImageTag . *>&1 | Tee-Object -FilePath (Join-Path $OutDir "build.log")
        $BuildExit = $LASTEXITCODE
    }
    $ErrorActionPreference = "Stop"

    if ($BuildExit -ne 0) {
        "Build/pull failed with exit code $BuildExit (see build.log)." | Out-File (Join-Path $OutDir "build-error.txt") -Encoding utf8
        Write-Warning "FAIL (build_exit=$BuildExit): Evidence saved to $OutDir"
        exit $BuildExit
    }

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
        --mount "type=bind,source=$OutDirAbs,target=/tmp/rehearsal" `
        $ImageTag
    $ContainerExit = $LASTEXITCODE

    Write-Host "[3/4] Collecting evidence into $OutDir..."
    docker logs $ContainerName *>&1 | Out-File (Join-Path $OutDir "container-logs.txt") -Encoding utf8
    docker inspect $ContainerName --format '{{json .State}}' | Out-File (Join-Path $OutDir "container-state.json") -Encoding utf8
    docker inspect $ContainerName --format '{{json .HostConfig}}' | Out-File (Join-Path $OutDir "container-limits.json") -Encoding utf8
    docker image inspect $ImageTag --format '{{.Id}}' | Out-File (Join-Path $OutDir "image-id.txt") -Encoding utf8
    $ErrorActionPreference = "Stop"

    $OomKilled = "unknown"
    $SummaryPassed = $false
    $StatePath = Join-Path $OutDir "container-state.json"
    if (Test-Path $StatePath) {
        try {
            $StateObj = Get-Content $StatePath -Raw | ConvertFrom-Json
            $OomKilled = if ($StateObj.OOMKilled) { "true" } else { "false" }
        } catch {}
    }
    $SummaryPath = Join-Path $OutDir "summary.json"
    if (Test-Path $SummaryPath) {
        try {
            $SummaryObj = Get-Content $SummaryPath -Raw | ConvertFrom-Json
            $SummaryPassed = [bool]$SummaryObj.passed
        } catch {}
    }

    @{
        host_os = "Windows"
        host_arch = $HostArch
        container_platform = $TargetPlatform
        emulated = $false
        image_tag = $ImageTag
        container_name = $ContainerName
        build_exit_code = 0
        container_exit_code = $ContainerExit
        oom_killed = $OomKilled
        summary_passed = $SummaryPassed
    } | ConvertTo-Json | Out-File (Join-Path $OutDir "host-info.json") -Encoding utf8

    Write-Host "[4/4] Summary:"
    if ($ContainerExit -eq 0 -and $SummaryPassed -and $OomKilled -eq "false") {
        Write-Host "PASS: Rehearsal succeeded (exit=0, passed=true, OOMKilled=false). Evidence saved to: $OutDir"
        exit 0
    } else {
        Write-Warning "FAIL (exit=$ContainerExit, passed=$SummaryPassed, OOMKilled=$OomKilled): Inspect $OutDir"
        if ($ContainerExit -ne 0) { exit $ContainerExit }
        exit 1
    }
}
finally {
    Pop-Location
}
