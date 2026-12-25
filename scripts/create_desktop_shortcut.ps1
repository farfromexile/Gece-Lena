$ErrorActionPreference = "Stop"

$desktopPath = [Environment]::GetFolderPath("Desktop")
if (-not $desktopPath -or -not (Test-Path $desktopPath)) {
    $desktopPath = "C:\Users\exile\Desktop"
}

$shortcutPath = Join-Path $desktopPath "Gece Lena.lnk"
$targetPath = "S:\GeceLena\start_gece_lena.bat"
$workingDir = "S:\GeceLena"
$iconPath = "S:\GeceLena\windows_app\assets\gece_lena_icon.ico"

if (-not (Test-Path $targetPath)) {
    throw "Hedef baslatici bulunamadi: $targetPath"
}
if (-not (Test-Path $iconPath)) {
    throw "Ikon dosyasi bulunamadi: $iconPath"
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetPath
$shortcut.WorkingDirectory = $workingDir
$shortcut.IconLocation = "$iconPath,0"
$shortcut.WindowStyle = 7
$shortcut.Description = "Gece Lena - Kisisel Yapay Zeka Asistani"
$shortcut.Save()

Write-Output "SHORTCUT_CREATED: $shortcutPath"
Write-Output "TARGET: $($shortcut.TargetPath)"
Write-Output "ICON: $($shortcut.IconLocation)"
Write-Output "WINDOW_STYLE: $($shortcut.WindowStyle)"
