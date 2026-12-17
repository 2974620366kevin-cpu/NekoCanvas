$ErrorActionPreference = 'Stop'
$file = Join-Path ([Environment]::GetFolderPath('Desktop')) 'NekoCanvas.lnk'
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($file)
if (Test-Path -LiteralPath $file) {
    $previous = Split-Path -Leaf $link.TargetPath
    if ($previous -notin @('NekoCanvas.exe','Start-NekoCanvas.bat') -and
        !($previous -eq 'pythonw.exe' -and $link.Arguments -eq 'anima_prompt.py')) { exit 2 }
}
$target = Join-Path $PSScriptRoot 'NekoCanvas.exe'
if (!(Test-Path -LiteralPath $target)) { $target = Join-Path $PSScriptRoot 'Start-NekoCanvas.bat' }
$link.TargetPath = $target
$link.Arguments = ''
$link.WorkingDirectory = $PSScriptRoot
$link.IconLocation = (Join-Path $PSScriptRoot 'docs\neko.ico') + ',0'
$link.Description = 'NekoCanvas - Your Anime Illustration Playground'
$link.Save()
