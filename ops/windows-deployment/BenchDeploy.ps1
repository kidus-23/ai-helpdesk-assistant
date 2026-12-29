[CmdletBinding()]
param(
    [ValidateSet('Builder', 'Menu', 'Wim', 'Apply', 'Offline', 'Media', 'Plan', 'Deploy', 'Inventory')]
    [string]$Action = 'Builder',
    [string]$Source,
    [string]$OutputFolder,
    [string]$Image,
    [string]$OutputWim,
    [int]$Index,
    [string]$AppsFolder,
    [string]$WindowsDrive,
    [string]$EfiDrive,
    [string]$Profile = 'Office',
    [string]$Drivers
)

Set-StrictMode -Version 3
$ErrorActionPreference = 'Stop'
$system = [Environment]::SystemDirectory
$localAppData = [Environment]::GetFolderPath('LocalApplicationData')
$reportFolder = if ($localAppData) { Join-Path $localAppData 'BenchDeploy\Reports' }
$fat32Limit = 4GB - 1
$kitFiles = @('BenchDeploy.cmd', 'BenchDeploy.ps1', 'Imaging.ps1', 'Profiles.json', 'README.md')
. (Join-Path $PSScriptRoot 'Imaging.ps1')

function Assert-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Open PowerShell as administrator and try again.'
    }
}

function Get-Folder([string]$Path) {
    if (-not $Path) { throw 'An existing folder path is required.' }
    $item = Get-Item -LiteralPath $Path
    if ($item -isnot [IO.DirectoryInfo]) { throw "Expected a filesystem folder: $Path" }
    return $item.FullName
}

function New-InstallMedia {
    $sourcePath = Get-Folder $Source
    $sourcePrefix = $sourcePath.TrimEnd('\') + '\'
    if (-not $OutputFolder) { throw 'Specify a new output folder.' }
    $destination = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputFolder))
    if (Test-Path -LiteralPath $destination) { throw "Output already exists: $destination" }
    $parent = [IO.DirectoryInfo](Get-Folder (Split-Path -Parent $destination))
    for ($folder = $parent; $null -ne $folder; $folder = $folder.Parent) {
        if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Output must not traverse a junction or symbolic link: $($folder.FullName)"
        }
    }
    if ($destination.StartsWith($sourcePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Output must be outside the Windows Setup source.'
    }
    foreach ($required in @('setup.exe', 'sources\boot.wim', 'efi\boot\bootx64.efi')) {
        if (-not (Test-Path -LiteralPath (Join-Path $sourcePath $required) -PathType Leaf)) {
            throw "Expected Windows x64 Setup media; missing $required."
        }
    }
    if (Test-Path -LiteralPath (Join-Path $sourcePath 'BenchDeploy')) {
        throw 'Use unmodified Windows Setup media as the source.'
    }
    $sources = Join-Path $sourcePath 'sources'
    $payloads = @(Get-ChildItem -LiteralPath $sources -File -Force | Where-Object {
        $_.Name -match '^install(?:\.wim|\.esd|\d*\.swm)$'
    })
    $rootImages = @($payloads | Where-Object Name -in @('install.wim', 'install.esd', 'install.swm'))
    if (-not $Image -and ($rootImages.Count -ne 1 -or
            ($rootImages[0].Extension -ne '.swm' -and $payloads.Count -ne 1))) {
        throw 'Setup must contain one install image: install.wim, install.esd, or an install.swm set.'
    }
    $replacement = $null
    if ($Image) {
        $replacement = Get-Item -LiteralPath $Image
        if ($replacement -isnot [IO.FileInfo] -or $replacement.Extension -ne '.wim' -or $replacement.Length -eq 0) {
            throw 'A custom image must be an existing, nonempty WIM file.'
        }
    }
    elseif ($rootImages[0].Length -gt $fat32Limit) {
        if ($rootImages[0].Extension -ne '.wim') {
            throw 'The install image exceeds the FAT32 file limit. Supply a compatible custom WIM.'
        }
        $replacement = $rootImages[0]
    }
    $split = $null -ne $replacement -and $replacement.Length -gt $fat32Limit
    if ($split) { Assert-Administrator }
    $copyOptions = @('/E', '/XJ', '/SL', '/R:1', '/W:1', '/COPY:DAT', '/DCOPY:DAT', '/NP', '/NFL', '/NDL')
    if ($null -ne $replacement -and $payloads.Count) { $copyOptions += '/XF'; $copyOptions += $payloads.FullName }

    $null = New-Item -ItemType Directory -Path $destination
    Write-Host "Staging Windows Setup in $destination"
    & (Join-Path $system 'robocopy.exe') $sourcePath $destination @copyOptions | Out-Host
    if ($LASTEXITCODE -ge 8) { throw "Robocopy failed ($LASTEXITCODE). Discard the incomplete output folder." }
    $targetSources = Join-Path $destination 'sources'
    if ($split) {
        $splitTarget = Join-Path $targetSources 'install.swm'
        & (Join-Path $system 'dism.exe') /Split-Image "/ImageFile:$($replacement.FullName)" "/SWMFile:$splitTarget" /FileSize:3800 | Out-Host
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $splitTarget -PathType Leaf)) {
            throw "DISM split failed ($LASTEXITCODE). Discard the incomplete output folder."
        }
    }
    elseif ($null -ne $replacement) {
        Copy-Item -LiteralPath $replacement.FullName -Destination (Join-Path $targetSources 'install.wim')
    }
    $oversized = Get-ChildItem -LiteralPath $destination -Recurse -File -Force | Where-Object Length -gt $fat32Limit | Select-Object -First 1
    if ($oversized) { throw "$($oversized.FullName) exceeds FAT32 limits. Discard the incomplete output folder." }

    $kit = New-Item -ItemType Directory -Path (Join-Path $destination 'BenchDeploy')
    foreach ($name in $kitFiles) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $kit.FullName
    }
    Write-Host 'Media staged. Copy its contents to the root of an empty FAT32 USB prepared for UEFI boot.'
}

function Get-DeploymentPlan {
    $profiles = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Profiles.json') -Raw | ConvertFrom-Json
    $selected = $profiles.PSObject.Properties[$Profile]
    if ($null -eq $selected -or $selected.Value -isnot [array] -or $selected.Value.Count -eq 0) {
        throw "Unknown or empty profile: $Profile. Available: $($profiles.PSObject.Properties.Name -join ', ')"
    }
    $seen = @{}
    foreach ($id in $selected.Value) {
        if ($id -isnot [string] -or $id -notmatch '\A[A-Za-z0-9][A-Za-z0-9_+-]*(\.[A-Za-z0-9][A-Za-z0-9_+-]*)+\z' -or $seen.ContainsKey($id)) {
            throw "Invalid or duplicate WinGet package ID in profile '$Profile'."
        }
        $seen[$id] = $true
    }
    $driverFolder = $null
    if ($Drivers) {
        $driverFolder = Get-Folder $Drivers
        if (-not (Get-ChildItem -LiteralPath $driverFolder -Recurse -File -Filter '*.inf' | Select-Object -First 1)) {
            throw "No extracted INF driver files found under $driverFolder."
        }
    }
    return [pscustomobject]@{ Profile = $Profile; Apps = $selected.Value; Drivers = $driverFolder }
}

function Get-Inventory {
    $computer = Get-CimInstance Win32_ComputerSystem
    $bios = Get-CimInstance Win32_BIOS
    $os = Get-CimInstance Win32_OperatingSystem
    return [ordered]@{
        computer = $computer.Name
        manufacturer = $computer.Manufacturer
        model = $computer.Model
        serial = $bios.SerialNumber
        memoryBytes = $computer.TotalPhysicalMemory
        windows = $os.Caption
        build = $os.BuildNumber
        disks = @(Get-CimInstance Win32_DiskDrive | Select-Object Model, Size)
    }
}

function Invoke-Provisioning($Plan) {
    Assert-Administrator
    $mutex = [Threading.Mutex]::new($false, 'Global\BenchDeploy.Provisioning')
    $locked = $false
    try {
        try { $locked = $mutex.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $locked = $true }
        if (-not $locked) { throw 'Another provisioning run is in progress.' }
        $report = [ordered]@{
            startedUtc = [DateTime]::UtcNow.ToString('o')
            profile = $Plan.Profile
            plannedApps = $Plan.Apps
            drivers = $Plan.Drivers
            inventory = Get-Inventory
            results = [Collections.Generic.List[object]]::new()
            status = 'running'
            error = $null
        }
        $null = New-Item -ItemType Directory -Path $reportFolder -Force
        $reportPath = Join-Path $reportFolder ("deploy-{0}.json" -f [Guid]::NewGuid())
        Write-Host "Report: $reportPath"
        $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding UTF8
        $exitCode = 0
        try {
            if ($Plan.Drivers) {
                & (Join-Path $system 'pnputil.exe') /add-driver (Join-Path $Plan.Drivers '*.inf') /subdirs /install | Out-Host
                $code = $LASTEXITCODE
                $report.results.Add(@{ step = 'Drivers'; exitCode = $code })
                if ($code -eq 3010) {
                    $report.status = 'reboot-required'
                    Write-Host 'Drivers require a reboot. Restart Windows and run the same profile again.'
                    return 3010
                }
                if ($code -ne 0) { throw "Driver installation stopped with exit code $code." }
            }
            $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
            if (-not $winget) { throw 'WinGet is missing. Install or update Microsoft App Installer for this account.' }
            foreach ($id in $Plan.Apps) {
                Write-Host "`nPackage: $id"
                & $winget.Source list --id $id --exact --scope machine --source winget --accept-source-agreements --disable-interactivity | Out-Host
                if ($LASTEXITCODE -eq 0) {
                    $report.results.Add(@{ step = $id; status = 'already-installed'; exitCode = 0 })
                    continue
                }
                & $winget.Source install --id $id --exact --source winget --scope machine --silent --no-upgrade `
                    --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
                $code = $LASTEXITCODE
                $report.results.Add(@{ step = $id; status = $(if ($code -eq 0) { 'completed' } else { 'stopped' }); exitCode = $code })
                if ($code -ne 0) { throw "WinGet stopped at $id (exit $code). See its console output and logs." }
            }
            $report.status = 'completed'
        }
        catch {
            $report.status = 'failed'
            $report.error = $_.Exception.Message
            Write-Host $report.error -ForegroundColor Red
            $exitCode = 1
        }
        finally {
            $report.finishedUtc = [DateTime]::UtcNow.ToString('o')
            $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding UTF8
        }
        Write-Host "Deployment: $($report.status)"
        return $exitCode
    }
    finally {
        if ($locked) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}

if ($Action -eq 'Menu') {
    Write-Host @'

  BENCHDEPLOY  /  WINDOWS DEPLOYMENT

  1  Stage optional Windows Setup USB media
  2  Preview a deployment profile
  3  Apply drivers and apps to this PC (administrator)
  4  Show this PC's hardware inventory
  5  Choose apps bundled inside this Windows image (administrator)
  6  Open the ISO drop window
  Q  Quit

'@
    switch (Read-Host 'Choose an action') {
        '1' {
            $Action = 'Media'
            $Source = Read-Host 'Mounted Windows ISO drive (e.g. D:\)'
            $OutputFolder = Read-Host 'New output folder (e.g. C:\WindowsMedia)'
            $Image = Read-Host 'Custom WIM path, or Enter for the stock image'
        }
        { $_ -in '2', '3' } {
            $Action = if ($_ -eq '2') { 'Plan' } else { 'Deploy' }
            $Profile = Read-Host 'Profile name (Office or Workshop)'
            $Drivers = Read-Host 'Extracted OEM driver folder, or Enter to skip drivers'
        }
        '4' { $Action = 'Inventory' }
        '5' { $Action = 'Offline' }
        '6' { $Action = 'Builder' }
        'Q' { exit 0 }
        default { Write-Host 'Unknown selection.'; exit 1 }
    }
}

try {
    switch ($Action) {
        'Builder' { Show-ImageBuilder }
        'Wim' { Invoke-WithWindowsSource { New-DeploymentWim -MediaRoot $mediaRoot } }
        'Apply' { Install-DeploymentWim }
        'Offline' { exit (Install-OfflineApps) }
        'Media' { Invoke-WithWindowsSource { $Source = $mediaRoot; New-InstallMedia } }
        'Inventory' { Get-Inventory | ConvertTo-Json -Depth 4 }
        { $_ -in 'Plan', 'Deploy' } {
            $plan = Get-DeploymentPlan
            Write-Host "Target: $env:COMPUTERNAME"
            Write-Host "Profile: $($plan.Profile)"
            Write-Host "Apps: $($plan.Apps -join ', ')"
            Write-Host "Driver pack: $($plan.Drivers)"
            if ($Action -eq 'Deploy') { exit (Invoke-Provisioning $plan) }
        }
    }
    exit 0
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
