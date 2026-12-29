# BenchDeploy

BenchDeploy turns a Windows 11 x64 ISO into a single-edition Windows deployment WIM. You can bundle company-approved MSI installers into the image and select them offline after Windows starts. The same WIM can be applied from Windows PE or used with the optional Windows Setup USB workflow.

## WIM workflow

### 1. Drop the ISO and build the WIM

1. Extract the kit to a trusted local folder. Launch `BenchDeploy.cmd` normally so a drag from Explorer reaches the window; the build itself requests elevation.
2. Drop a Microsoft Windows 11 x64 `.iso` onto the drop area, or click the area to select it. To bundle offline apps, choose a folder containing standalone machine-wide `.msi` installers approved by your company. Use the offline installer distributions; web installers and MSIs that depend on sibling CAB files are unsuitable. BenchDeploy copies those MSIs into the image with an integrity catalog. The release contains no Windows media or third-party installers.
3. Click **Build deployment WIM**, save to a new `.wim` path on a local NTFS volume with room for the export, mounted image and installers, and authorize the administrator prompt. In the build console, enter the number for your licensed edition. The output contains that edition at index **1**.

Command-line equivalent (run in elevated Windows PowerShell 5.1, substitute the edition index printed by the tool if unsure, and omit `-Index` to choose interactively):

```powershell
.\BenchDeploy.ps1 -Action Wim -Source 'C:\ISO\Windows11.iso' `
    -OutputWim 'C:\Images\Company.wim' -AppsFolder 'C:\ApprovedApps' -Index 6
```

### 2. Apply the WIM to a target PC

A `.wim` is the image, not boot media. Boot a separate x64 Windows PE environment, for example over the company's existing PXE service or from a WinPE ISO in a VM. Create that environment using the Microsoft ADK and WinPE add-on with WinPE-WMI, WinPE-NetFX, WinPE-Scripting, WinPE-PowerShell and WinPE-StorageWMI. Give WinPE access to both the BenchDeploy kit and the WIM, for example using a technician-only network share.

1. On the intended **blank GPT disk**, prepare a FAT32 EFI system partition (`S:`), a Microsoft Reserved partition, and an NTFS Windows partition (`W:`). Use your company's standard Windows partition layout, including its recovery partition where required. The letters are WinPE assignments only. Use `Get-Disk`, `Get-Partition` and `Get-Volume` in WinPE to verify the disk and letters. BenchDeploy never formats, repartitions or overwrites nonempty volumes.
2. If the kit and WIM are on a mapped share such as `Z:`, run:

   ```powershell
   Z:\BenchDeploy\BenchDeploy.ps1 -Action Apply -Image 'Z:\Images\Company.wim' -WindowsDrive W: -EfiDrive S:
   ```

3. Verify the displayed disk, image and partition letters, then type the requested `APPLY DISK` confirmation. BenchDeploy applies the WIM and writes UEFI boot files with BCDBoot. Restart into the installed Windows and complete the initial Windows setup. If the firmware does not list Windows Boot Manager, use its boot-from-file option for `\EFI\Microsoft\Boot\bootmgfw.efi` on the EFI partition.

If DISM fails after it starts writing, the Windows partition can contain a partial image. Diagnose the console and DISM log first, then reprepare the target using your standard process on the verified disk. If only BCDBoot failed, troubleshoot BCDBoot and repair boot files in WinPE without applying the WIM again. Direct apply does not configure a recovery partition or a PXE service.

### 3. Select apps from the deployed image

After sign-in, right-click `%SystemRoot%\BenchDeploy\BenchDeploy.cmd` and choose **Run as administrator**. It opens the offline app picker when the image has a bundled app catalog. Enter app numbers (for example, `1,3`) or `all`. The picker checks the selected MSIs against the image catalog, runs them silently with restart suppressed, and prints the path to each MSI log. No WinGet download is needed for bundled packages. If an app needs a reboot, reboot and select the remaining apps afterward.

For the existing WinGet profiles, drivers, or inventory, use `BenchDeploy.cmd -Action Menu` or invoke the PowerShell action directly.

## Optional Windows Setup USB

1. Mount a licensed, unmodified Microsoft Windows 11 x64 ISO on the technician PC. Use the drive letter Windows assigns, such as `D:\`.
2. In the ISO drop window, click **Stage optional USB media** and choose a **new** staging folder. When prompted, select the finished company WIM to keep its embedded app picker, or select **No** to use the stock image. The command-line `Media` action accepts either an ISO path or a mounted drive.
3. If supplying a custom WIM, use a generalized Windows x64 image built for that version of Windows Setup and first test its editions and boot on a VM. BenchDeploy substitutes it for the stock `install.wim`, `install.esd`, or `.swm` files. A WIM over 4 GiB minus one byte requires running BenchDeploy as administrator so DISM can split it. Media creation may leave a partial staging folder if it fails; use a fresh path after correcting the failure.
4. Once staging succeeds, copy **the contents** of the staging folder to the root of an empty FAT32 USB prepared for x64 UEFI boot. Copy hidden/system files as well. For example, after verifying that `E:` is the intended empty USB:

   ```powershell
   robocopy C:\WindowsMedia E:\ /E /R:1 /W:1
   ```

   Robocopy codes 0–7 are nonfatal; 8 or higher means copying failed. The USB should contain `efi\boot\bootx64.efi`, `sources\boot.wim`, and `BenchDeploy\BenchDeploy.cmd`.

### Install Windows from USB

Boot the target PC from the USB in UEFI mode. Follow Windows Setup to select the licensed edition and destination disk. Confirm the target disk and backup status before changing any partitions. BenchDeploy does not choose disks automatically.

### Provision using online profiles or external drivers

1. Complete Windows Setup and sign in to a technician account. Copy the USB's `BenchDeploy` folder to a trusted local folder writable only by authorized technicians. Use native x64 PowerShell on x64 Windows.
2. If needed, obtain the vendor's signed driver pack for that exact model, extract it to a trusted local folder, and provide that folder to BenchDeploy. Windows chooses matching drivers through PnPUtil. For online app installation, the PC needs network access and a working `winget.exe` from Microsoft App Installer.
3. Open Windows PowerShell **as administrator** in the local BenchDeploy folder. Preview first, then apply the profile:

   ```powershell
   .\BenchDeploy.ps1 -Action Plan -Profile Office
   .\BenchDeploy.ps1 -Action Deploy -Profile Office
   ```

   To install the driver pack before apps, add `-Drivers 'C:\OEM\ModelDrivers'` to both commands. If the driver step requests a restart, restart Windows and run the same profile again. BenchDeploy doesn't reboot the PC itself.

4. Read the final status and JSON report under `%LOCALAPPDATA%\BenchDeploy\Reports` for the administrator who ran the tool. Reports include hardware inventory, machine serial, planned packages, attempted steps and exit codes. `-Action Inventory` prints hardware inventory without installing anything. The deployment process returns `0` on completion, `1` on error and `3010` when the driver step requires a reboot. If WinGet reports an installer restart or error, follow its output and rerun the profile; successful machine-wide installs are recognized on repeat runs.

## Profiles and operation

| Profile | Apps |
| --- | --- |
| `Office` | Google Chrome, 7-Zip, Notepad++ |
| `Workshop` | Office profile apps plus VLC |

Edit the reviewed `Profiles.json` to add company profiles. Each profile is an ordered JSON array of exact WinGet package IDs. Use packages your company has approved for **silent machine-wide** installation; the script accepts package and source agreements and uses the latest available version from the `winget` source. Existing detected machine-wide packages are skipped. No downloads occur in preview mode.

If Windows blocks the scripts, have IT review and approve the release and use the company's normal PowerShell execution policy. On a test PC, if company policy permits it, use `Set-ExecutionPolicy -Scope Process RemoteSigned` in the PowerShell session that runs the local `.ps1` files. This leaves machine and user policy settings untouched. For a downloaded release, use your approved signing or unblocking process.

### Command-line media example

```powershell
.\BenchDeploy.ps1 -Action Media -Source 'D:\' -OutputFolder 'C:\WindowsMedia'
```

Use `-Image 'C:\Images\Company.wim'` to supply a company image. A split image belongs in the staged `sources` folder; keep all its parts together when copying the USB.

## Verification scope

`SmokeTest.ps1` exercises staging, custom image substitution, existing-folder rejection, profile validation, WinPE-only apply, WIM build orchestration using fake DISM, and offline selection. The fixture cannot boot. Before rollout, build from a real ISO, apply the WIM to a blank UEFI VM, verify it boots, and check that your approved MSI packages install with networking disabled. If distributing by USB, also test Windows Setup from the staged media. Pilot OEM drivers on a spare device of each model.
