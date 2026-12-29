$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3

$root = Join-Path ([IO.Path]::GetTempPath()) ("BenchDeploy-Smoke-" + [Guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $root
$scriptPath = Join-Path $PSScriptRoot 'BenchDeploy.ps1'
$windowsPowerShell = Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe'
. (Join-Path $PSScriptRoot 'Imaging.ps1')

function Invoke-Case([int]$Expected, [string[]]$Arguments) {
    $text = & $windowsPowerShell -NoProfile -File $scriptPath @Arguments | Out-String
    if ($LASTEXITCODE -ne $Expected) { throw "Expected $Expected, got ${LASTEXITCODE}: $text" }
    return $text
}

try {
    $source = Join-Path $root 'Mock Setup'
    foreach ($directory in @('sources', 'efi\boot')) {
        $null = New-Item -ItemType Directory -Path (Join-Path $source $directory) -Force
    }
    foreach ($file in @('setup.exe', 'sources\boot.wim', 'sources\install.esd', 'efi\boot\bootx64.efi')) {
        Set-Content -LiteralPath (Join-Path $source $file) -Value 'fixture'
    }
    $stock = Join-Path $root 'Stock Media'
    $stockArgs = @('-Action', 'Media', '-Source', $source, '-OutputFolder', $stock)
    $null = Invoke-Case 0 $stockArgs
    foreach ($file in @('sources\install.esd', 'sources\boot.wim', 'efi\boot\bootx64.efi', 'BenchDeploy\BenchDeploy.cmd', 'BenchDeploy\Imaging.ps1')) {
        if (-not (Test-Path -LiteralPath (Join-Path $stock $file) -PathType Leaf)) { throw "Missing staged $file" }
    }
    $null = Invoke-Case 1 $stockArgs
    $null = Invoke-Case 1 @('-Action', 'Media', '-Source', $source, '-OutputFolder', (Join-Path $source 'nested'))

    $custom = Join-Path $root 'Company Image.wim'
    Set-Content -LiteralPath $custom -Value 'company-image'
    $staged = Join-Path $root 'Company Media'
    $null = Invoke-Case 0 @('-Action', 'Media', '-Source', $source, '-OutputFolder', $staged, '-Image', $custom)
    if ((Get-Content -LiteralPath (Join-Path $staged 'sources\install.wim')) -ne 'company-image' -or
        (Test-Path -LiteralPath (Join-Path $staged 'sources\install.esd'))) {
        throw 'Custom WIM did not replace the stock ESD.'
    }
    $plan = Invoke-Case 0 @('-Action', 'Plan', '-Profile', 'Workshop')
    if ($plan -notmatch 'VideoLAN\.VLC') { throw 'Workshop did not resolve its app list.' }
    $null = Invoke-Case 1 @('-Action', 'Plan', '-Profile', 'Missing')
    $null = Invoke-Case 1 @('-Action', 'Plan', '-Drivers', $source)
    Write-Host 'PASS: stock/custom staging, destination guards, Workshop preview, invalid profile and empty driver folder.'

    $null = Invoke-Case 1 @('-Action', 'Wim', '-Source', (Join-Path $root 'missing.iso'))
    if (-not (Test-Path -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT')) {
        $blocked = Invoke-Case 1 @('-Action', 'Apply', '-Image', $custom, '-WindowsDrive', 'W:', '-EfiDrive', 'S:')
        if ($blocked -notmatch 'only run from Windows PE') { throw 'Apply did not enforce the WinPE boundary.' }
    }

    # Fake DISM operations to exercise the real copy, checksum, and output publication paths.
    function Assert-Administrator {}
    function Get-Folder([string]$Path) { (Get-Item -LiteralPath $Path).FullName }
    function Get-WindowsImage([string]$ImagePath) {
        if ($ImagePath -ne (Join-Path $source 'sources\install.esd')) { throw "Wrong source image: $ImagePath" }
        [pscustomobject]@{ ImageIndex = 3; ImageName = 'Fixture Edition' }
    }
    function Invoke-Dism([string[]]$Arguments) {
        switch ($Arguments[0]) {
            '/Export-Image' {
                if ($Arguments -notcontains '/SourceIndex:3') { throw 'Wrong source edition index.' }
                $path = ($Arguments -like '/DestinationImageFile:*').Substring('/DestinationImageFile:'.Length)
                Set-Content -LiteralPath $path -Value 'mock exported WIM'
            }
            '/Mount-Image' {
                if ($Arguments -notcontains '/Index:1') { throw 'Wrong exported image index.' }
                $path = ($Arguments -like '/MountDir:*').Substring('/MountDir:'.Length)
                $null = New-Item -ItemType Directory -Path (Join-Path $path 'Windows')
            }
            '/Unmount-Image' {
                if ($Arguments -notcontains '/Commit') { throw 'Expected bundled image commit.' }
                $path = ($Arguments -like '/MountDir:*').Substring('/MountDir:'.Length)
                $kit = Join-Path $path 'Windows\BenchDeploy'
                $catalog = Get-Content -LiteralPath (Join-Path $kit 'OfflineApps.json') -Raw | ConvertFrom-Json
                if ($catalog.file -ne 'Example App.msi' -or $catalog.sha256 -ne (Get-FileHash $msi).Hash -or
                    -not (Test-Path (Join-Path $kit 'Apps\Example App.msi'))) {
                    throw 'Bundled app or checksum missing in mounted image.'
                }
            }
            default { throw "Unexpected DISM operation: $($Arguments[0])" }
        }
    }
    $kitFiles = @('BenchDeploy.cmd', 'BenchDeploy.ps1', 'Imaging.ps1', 'Profiles.json', 'README.md')
    $AppsFolder = (New-Item -ItemType Directory -Path (Join-Path $root 'Offline Apps')).FullName
    $msi = Join-Path $AppsFolder 'Example App.msi'
    Set-Content -LiteralPath $msi -Value 'fake MSI payload'
    $OutputWim = Join-Path $root 'Exported Image.wim'
    $Index = 3
    New-DeploymentWim -MediaRoot $source
    if ((Get-Content -LiteralPath $OutputWim) -ne 'mock exported WIM') { throw 'Exported WIM not published.' }
    $picks = @(Select-OfflinePackages '2, 1, 2' @('one', 'two'))
    if (($picks -join ',') -ne 'two,one') { throw 'Offline app selection returned the wrong packages.' }
    $rejected = $false
    try { $null = Select-OfflinePackages '3' @('one', 'two') } catch { $rejected = $true }
    if (-not $rejected) { throw 'Out-of-range offline app selection was accepted.' }
    Write-Host 'PASS: WIM export/mount orchestration with fake DISM, embedded MSI checksum, offline selection and WinPE guard.'
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force
}
