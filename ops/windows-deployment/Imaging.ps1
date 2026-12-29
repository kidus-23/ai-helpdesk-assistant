function Get-ImageFile([string]$Path, [string]$Extension) {
    if (-not $Path) { throw "Supply a $Extension file." }
    $item = Get-Item -LiteralPath $Path
    if ($item -isnot [IO.FileInfo] -or $item.Extension -ne $Extension -or $item.Length -eq 0) {
        throw "Expected a nonempty $Extension file: $Path"
    }
    return $item
}

function Invoke-WithWindowsSource([scriptblock]$Work) {
    if (-not $Source) { throw 'Supply a Windows ISO or a mounted Setup folder.' }
    if ([IO.Path]::GetExtension($Source) -ne '.iso') {
        $mediaRoot = Get-Folder $Source
        & $Work
        return
    }
    $iso = Get-ImageFile $Source '.iso'
    $openedHere = $false
    try {
        $diskImage = Get-DiskImage -ImagePath $iso.FullName
        if (-not $diskImage.Attached) {
            $diskImage = Mount-DiskImage -ImagePath $iso.FullName -StorageType ISO -PassThru
            $openedHere = $true
        }
        $volumes = @($diskImage | Get-Volume | Where-Object DriveLetter)
        if ($volumes.Count -ne 1) { throw 'The ISO did not expose exactly one drive letter.' }
        $mediaRoot = '{0}:\' -f $volumes[0].DriveLetter
        & $Work
    }
    finally {
        if ($openedHere) { Dismount-DiskImage -ImagePath $iso.FullName }
    }
}

function Invoke-Dism([string[]]$Arguments) {
    & (Join-Path $system 'dism.exe') @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "DISM $($Arguments[0]) exited with code $LASTEXITCODE." }
}

function Get-OfflinePackages([string]$Folder) {
    $packages = @(Get-ChildItem -LiteralPath (Get-Folder $Folder) -File -Filter '*.msi' | Sort-Object Name)
    if ($packages.Count -eq 0) { throw "No standalone MSI installers found in $Folder." }
    foreach ($package in $packages) {
        if ($package.Length -eq 0 -or ($package.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "MSI installers must be regular, nonempty files: $($package.Name)"
        }
    }
    return $packages
}

function Select-OfflinePackages([string]$Selection, [object[]]$Packages) {
    if ($Selection.Trim() -eq 'all') { return $Packages }
    $seen = @{}
    foreach ($token in ($Selection -split ',')) {
        $number = 0
        if (-not [int]::TryParse($token.Trim(), [ref]$number) -or $number -lt 1 -or $number -gt $Packages.Count) {
            throw "Invalid app number: '$token'. Choose 1 through $($Packages.Count), or all."
        }
        if (-not $seen.ContainsKey($number)) {
            $seen[$number] = $true
            $Packages[$number - 1]
        }
    }
}

function New-DeploymentWim([string]$MediaRoot) {
    Assert-Administrator
    if (-not $OutputWim -or [IO.Path]::GetExtension($OutputWim) -ne '.wim') {
        throw 'Choose an output filename ending in .wim.'
    }
    $destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputWim)
    $parent = Get-Folder (Split-Path -Parent $destination)
    if (Test-Path -LiteralPath $destination) { throw "Output already exists: $destination" }
    if (-not (Test-Path -LiteralPath (Join-Path $MediaRoot 'efi\boot\bootx64.efi') -PathType Leaf)) {
        throw 'Use a Windows x64 Setup ISO.'
    }
    $images = @('sources\install.wim', 'sources\install.esd' | ForEach-Object { Join-Path $MediaRoot $_ } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
    if ($images.Count -ne 1) { throw 'The ISO must contain one install.wim or install.esd.' }
    $packages = @()
    if ($AppsFolder) { $packages = @(Get-OfflinePackages $AppsFolder) }

    $editions = @(Get-WindowsImage -ImagePath $images[0])
    $selectedIndex = $Index
    if ($selectedIndex -eq 0) {
        foreach ($edition in $editions) { Write-Host "$($edition.ImageIndex)  $($edition.ImageName)" }
        if (-not [int]::TryParse((Read-Host 'Windows edition number'), [ref]$selectedIndex)) {
            throw 'Enter one of the listed edition numbers.'
        }
    }
    $selected = @($editions | Where-Object ImageIndex -eq $selectedIndex)
    if ($selected.Count -ne 1) { throw "The ISO has no image at index $selectedIndex." }
    Write-Host "Building $($selected[0].ImageName) as WIM index 1."
    $work = New-Item -ItemType Directory -Path (Join-Path $parent ('.BenchDeploy-' + [Guid]::NewGuid()))
    $scratchWim = Join-Path $work.FullName 'image.wim'
    $mountPath = Join-Path $work.FullName 'mount'
    $mounted = $false
    $mountAttempted = $false
    try {
        Invoke-Dism @('/Export-Image', "/SourceImageFile:$($images[0])", "/SourceIndex:$selectedIndex",
            "/DestinationImageFile:$scratchWim", '/Compress:max', '/CheckIntegrity')
        $null = New-Item -ItemType Directory -Path $mountPath
        $mountAttempted = $true
        Invoke-Dism @('/Mount-Image', "/ImageFile:$scratchWim", '/Index:1', "/MountDir:$mountPath")
        $mounted = $true
        $offlineWindows = Get-Folder (Join-Path $mountPath 'Windows')
        $kit = New-Item -ItemType Directory -Path (Join-Path $offlineWindows 'BenchDeploy')
        foreach ($name in $kitFiles) {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $kit.FullName
        }
        if ($packages.Count) {
            $apps = New-Item -ItemType Directory -Path (Join-Path $kit.FullName 'Apps')
            $catalog = @(foreach ($package in $packages) {
                $copied = Join-Path $apps.FullName $package.Name
                Copy-Item -LiteralPath $package.FullName -Destination $copied
                [ordered]@{ file = $package.Name; sha256 = (Get-FileHash -LiteralPath $copied).Hash }
            })
            ConvertTo-Json -InputObject $catalog | Set-Content -LiteralPath (Join-Path $kit.FullName 'OfflineApps.json') -Encoding UTF8
        }
        Invoke-Dism @('/Unmount-Image', "/MountDir:$mountPath", '/Commit', '/CheckIntegrity')
        $mounted = $false
        $mountAttempted = $false
        [IO.File]::Move($scratchWim, $destination)
        Write-Host "WIM ready: $destination"
    }
    finally {
        if ($mounted) {
            try {
                Invoke-Dism @('/Unmount-Image', "/MountDir:$mountPath", '/Discard')
                $mountAttempted = $false
            }
            catch { Write-Warning $_.Exception.Message }
        }
        if ($mountAttempted) { Write-Warning "Check DISM mount state before cleaning up $($work.FullName)." }
        else { Remove-Item -LiteralPath $work.FullName -Recurse -Force }
    }
}

function Get-ApplyTarget([string]$OsLetter, [string]$BootLetter) {
    if ($OsLetter -notmatch '\A[A-WY-Z]:?\z' -or $BootLetter -notmatch '\A[A-WY-Z]:?\z') {
        throw 'Specify two assigned drive letters; X: is reserved for WinPE.'
    }
    $os = (Get-Partition -DriveLetter $OsLetter[0])
    $efi = (Get-Partition -DriveLetter $BootLetter[0])
    $disk = Get-Disk -Number $os.DiskNumber
    if ($disk.PartitionStyle -ne 'GPT' -or $disk.IsReadOnly -or $disk.IsOffline -or
        $os.DiskNumber -ne $efi.DiskNumber -or
        [guid]$os.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7' -or
        [guid]$efi.GptType -ne [guid]'c12a7328-f81f-11d2-ba4b-00a0c93ec93b' -or
        (Get-Volume -DriveLetter $OsLetter[0]).FileSystem -ne 'NTFS' -or
        (Get-Volume -DriveLetter $BootLetter[0]).FileSystem -ne 'FAT32') {
        throw 'Select an NTFS Windows partition and a FAT32 EFI partition on the same writable GPT disk.'
    }
    $osRoot = '{0}:\' -f $OsLetter[0]
    $efiRoot = '{0}:\' -f $BootLetter[0]
    foreach ($root in @($osRoot, $efiRoot)) {
        if (Get-ChildItem -LiteralPath $root -Force | Where-Object Name -ne 'System Volume Information' | Select-Object -First 1) {
            throw "Target $root is not empty. Use freshly prepared partitions."
        }
    }
    return [pscustomobject]@{ Windows = $osRoot; Efi = $efiRoot; Disk = $disk }
}

function Install-DeploymentWim {
    if (-not (Test-Path -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT')) {
        throw 'Apply can only run from Windows PE. Boot your technician WinPE environment first.'
    }
    $wim = Get-ImageFile $Image '.wim'
    $target = Get-ApplyTarget $WindowsDrive $EfiDrive
    Invoke-Dism @('/Get-ImageInfo', "/ImageFile:$($wim.FullName)", '/Index:1')
    Write-Host "Image:   $($wim.FullName)"
    Write-Host "Disk:    $($target.Disk.Number) | $($target.Disk.FriendlyName) | $([math]::Round($target.Disk.Size / 1GB)) GiB"
    Write-Host "Windows: $($target.Windows)     EFI: $($target.Efi)"
    $confirmation = "APPLY DISK $($target.Disk.Number)"
    if ((Read-Host "To write Windows to these partitions, type $confirmation") -cne $confirmation) {
        throw 'Apply cancelled.'
    }
    $checked = Get-ApplyTarget $WindowsDrive $EfiDrive
    if ($checked.Disk.Number -ne $target.Disk.Number -or $checked.Disk.UniqueId -ne $target.Disk.UniqueId) {
        throw 'Target disk changed during confirmation.'
    }
    $scratch = New-Item -ItemType Directory -Path (Join-Path $target.Windows ('BenchDeploy-Scratch-' + [guid]::NewGuid()))
    try {
        Invoke-Dism @('/Apply-Image', "/ImageFile:$($wim.FullName)", '/Index:1', "/ApplyDir:$($target.Windows)",
            "/ScratchDir:$($scratch.FullName)", '/CheckIntegrity', '/Verify')
    }
    finally { Remove-Item -LiteralPath $scratch.FullName -Force -Recurse }
    $efiLetter = $target.Efi.Substring(0, 2)
    & (Join-Path $system 'bcdboot.exe') (Join-Path $target.Windows 'Windows') /s $efiLetter /f UEFI | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Windows was applied but BCDBoot failed ($LASTEXITCODE). See the runbook before retrying." }
    Write-Host 'Windows and UEFI boot files applied. Restart into the installed Windows and complete Setup.'
}

function Install-OfflineApps {
    Assert-Administrator
    $catalogPath = Join-Path $PSScriptRoot 'OfflineApps.json'
    if (-not (Test-Path -LiteralPath $catalogPath -PathType Leaf)) {
        throw 'This image has no bundled apps. Build a WIM with an MSI folder, or use the online app profiles.'
    }
    $catalog = @(Get-Content -LiteralPath $catalogPath -Raw | ConvertFrom-Json)
    if ($catalog.Count -eq 0) { throw 'The bundled app catalog is empty.' }
    for ($i = 0; $i -lt $catalog.Count; $i++) { Write-Host "$($i + 1)  $($catalog[$i].file)" }
    $choice = Read-Host 'Choose comma-separated app numbers, all, or Enter to exit'
    if (-not $choice.Trim()) { return 0 }
    $packages = @(Select-OfflinePackages $choice $catalog)
    $folder = Join-Path $PSScriptRoot 'Apps'
    foreach ($package in $packages) {
        if ($package.file -notmatch '\A[^\\/:*?"<>|]+\.msi\z' -or $package.sha256 -notmatch '\A[0-9A-Fa-f]{64}\z') {
            throw 'The bundled app catalog has an invalid filename or checksum.'
        }
        $file = Get-ImageFile (Join-Path $folder $package.file) '.msi'
        if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint -or
            (Get-FileHash -LiteralPath $file.FullName).Hash -ne $package.sha256) {
            throw "Bundled installer did not pass its integrity check: $($package.file)"
        }
    }
    $null = New-Item -ItemType Directory -Path $reportFolder -Force
    foreach ($package in $packages) {
        $path = Join-Path $folder $package.file
        $log = Join-Path $reportFolder ("msi-{0}.log" -f [Guid]::NewGuid())
        Write-Host "Installing $($package.file). Log: $log"
        $process = Start-Process -FilePath (Join-Path $system 'msiexec.exe') -Wait -PassThru `
            -ArgumentList "/i `"$path`" /qn /norestart ALLUSERS=1 /L*v `"$log`""
        if ($process.ExitCode -in @(1641, 3010)) {
            Write-Host 'Restart Windows before selecting any remaining apps.'
            return 3010
        }
        if ($process.ExitCode -ne 0) { throw "$($package.file) failed with exit code $($process.ExitCode). See $log." }
    }
    Write-Host 'Selected bundled apps installed.'
    return 0
}

function Show-ImageBuilder {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $form = New-Object Windows.Forms.Form
    $form.Text = 'BenchDeploy | Windows image builder'
    $form.ClientSize = [Drawing.Size]::new(590, 247)
    $form.FormBorderStyle = 'FixedDialog'
    $form.MaximizeBox = $false
    $form.StartPosition = 'CenterScreen'
    $drop = New-Object Windows.Forms.Button
    $drop.Text = 'Drop a Windows ISO here or click to browse'
    $drop.SetBounds(16, 16, 558, 86)
    $drop.AllowDrop = $true
    $form.Controls.Add($drop)
    $state = @{ Iso = ''; Apps = '' }
    $drop.Add_DragEnter({
        if ($_.Data.GetDataPresent([Windows.Forms.DataFormats]::FileDrop)) {
            $_.Effect = [Windows.Forms.DragDropEffects]::Copy
        }
    })
    $drop.Add_DragDrop({
        $paths = @($_.Data.GetData([Windows.Forms.DataFormats]::FileDrop))
        if ($paths.Count -eq 1 -and [IO.Path]::GetExtension($paths[0]) -eq '.iso') {
            $state.Iso = $paths[0]
            $drop.Text = [IO.Path]::GetFileName($state.Iso)
        }
        else { [void][Windows.Forms.MessageBox]::Show($form, 'Drop one Windows ISO file.', 'BenchDeploy') }
    })
    $drop.Add_Click({
        $dialog = New-Object Windows.Forms.OpenFileDialog
        $dialog.Filter = 'Windows ISO (*.iso)|*.iso'
        try {
            if ($dialog.ShowDialog($form) -eq 'OK') {
                $state.Iso = $dialog.FileName
                $drop.Text = [IO.Path]::GetFileName($state.Iso)
            }
        }
        finally { $dialog.Dispose() }
    })
    $apps = New-Object Windows.Forms.Button
    $apps.Text = 'Choose optional offline MSI folder'
    $apps.SetBounds(16, 112, 558, 36)
    $form.Controls.Add($apps)
    $apps.Add_Click({
        $dialog = New-Object Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Choose a folder containing standalone company-approved MSI installers.'
        $dialog.ShowNewFolderButton = $false
        try {
            if ($dialog.ShowDialog($form) -eq 'OK') {
                $state.Apps = $dialog.SelectedPath
                $apps.Text = "MSI folder: $($state.Apps)"
            }
        }
        finally { $dialog.Dispose() }
    })
    $build = New-Object Windows.Forms.Button
    $build.Text = 'Build deployment WIM'
    $build.SetBounds(16, 161, 272, 36)
    $form.Controls.Add($build)
    $usb = New-Object Windows.Forms.Button
    $usb.Text = 'Stage optional USB media'
    $usb.SetBounds(302, 161, 272, 36)
    $form.Controls.Add($usb)
    $operator = New-Object Windows.Forms.Button
    $operator.Text = 'Open technician menu'
    $operator.SetBounds(16, 205, 558, 31)
    $form.Controls.Add($operator)
    $form.AcceptButton = $build
    $entryPath = Join-Path $PSScriptRoot 'BenchDeploy.ps1'
    $powershell = Join-Path $system 'WindowsPowerShell\v1.0\powershell.exe'
    $launch = {
        param([hashtable]$CommandArgs, [switch]$Elevate)
        try {
            # Single-quoted literals preserve drag-and-drop paths across the UAC launch.
            $command = "& '" + $entryPath.Replace("'", "''") + "'"
            foreach ($key in $CommandArgs.Keys) {
                $command += " -$key '" + $CommandArgs[$key].Replace("'", "''") + "'"
            }
            $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
            $start = @{ FilePath = $powershell; ArgumentList = @('-NoLogo', '-NoProfile', '-NoExit', '-EncodedCommand', $encoded) }
            if ($Elevate) { $start.Verb = 'RunAs' }
            Start-Process @start
        }
        catch { [void][Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'BenchDeploy') }
    }
    $build.Add_Click({
        if (-not $state.Iso) { [void][Windows.Forms.MessageBox]::Show($form, 'Choose a Windows ISO first.', 'BenchDeploy'); return }
        $dialog = New-Object Windows.Forms.SaveFileDialog
        $dialog.Filter = 'Windows image (*.wim)|*.wim'
        $dialog.FileName = 'Company.wim'
        $dialog.OverwritePrompt = $false
        try {
            if ($dialog.ShowDialog($form) -eq 'OK') {
                & $launch @{ Action = 'Wim'; Source = $state.Iso; OutputWim = $dialog.FileName; AppsFolder = $state.Apps } -Elevate
            }
        }
        finally { $dialog.Dispose() }
    })
    $usb.Add_Click({
        if (-not $state.Iso) { [void][Windows.Forms.MessageBox]::Show($form, 'Choose a Windows ISO first.', 'BenchDeploy'); return }
        $dialog = New-Object Windows.Forms.SaveFileDialog
        $dialog.Title = 'Name a new USB staging folder'
        $dialog.AddExtension = $false
        $dialog.FileName = 'WindowsMedia'
        $dialog.OverwritePrompt = $false
        try {
            if ($dialog.ShowDialog($form) -eq 'OK') {
                $arguments = @{ Action = 'Media'; Source = $state.Iso; OutputFolder = $dialog.FileName }
                $custom = [Windows.Forms.MessageBox]::Show($form, 'Use an existing company WIM in place of the stock image?',
                    'USB image', [Windows.Forms.MessageBoxButtons]::YesNoCancel)
                if ($custom -eq 'Cancel') { return }
                if ($custom -eq 'Yes') {
                    $picker = New-Object Windows.Forms.OpenFileDialog
                    $picker.Filter = 'Windows image (*.wim)|*.wim'
                    try {
                        if ($picker.ShowDialog($form) -ne 'OK') { return }
                        $arguments.Image = $picker.FileName
                    }
                    finally { $picker.Dispose() }
                }
                & $launch $arguments -Elevate
            }
        }
        finally { $dialog.Dispose() }
    })
    $operator.Add_Click({ & $launch @{ Action = 'Menu' } })
    try { [void]$form.ShowDialog() }
    finally { $form.Dispose() }
}
