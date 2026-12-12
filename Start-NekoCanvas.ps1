$ErrorActionPreference = 'Stop'
$config = Join-Path $PSScriptRoot 'local.json'
if (!(Test-Path -LiteralPath $config)) {
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.FolderBrowserDialog
    $picker.Description = 'Select your ComfyUI folder (main.py and .venv)'
    if ($picker.ShowDialog() -ne 'OK') { exit }
    $install = $picker.SelectedPath
    if (!(Test-Path -LiteralPath (Join-Path $install '.venv/Scripts/pythonw.exe')) -or
        !(Test-Path -LiteralPath (Join-Path $install 'main.py'))) {
        throw 'Choose a ComfyUI installation with a Windows .venv.'
    }
    @{comfy=$install} | ConvertTo-Json | Set-Content -LiteralPath $config -Encoding UTF8
}
$settings = Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
$python = Join-Path $settings.comfy '.venv/Scripts/pythonw.exe'
Start-Process -FilePath $python -WorkingDirectory $PSScriptRoot -ArgumentList 'anima_prompt.py'
