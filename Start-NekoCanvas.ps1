$ErrorActionPreference = 'Stop'
$config = Join-Path $PSScriptRoot 'local.json'
$settings = $null
if (Test-Path -LiteralPath $config) {
    $settings = Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
}
function Test-NekoInstall([string]$folder) {
    if (!$folder) { return $false }
    return ((Test-Path -LiteralPath (Join-Path $folder '.venv/Scripts/pythonw.exe')) -and
            (Test-Path -LiteralPath (Join-Path $folder 'main.py')))
}
Add-Type -AssemblyName System.Windows.Forms
if (!(Test-NekoInstall $settings.comfy)) {
    $picker = New-Object System.Windows.Forms.FolderBrowserDialog
    $picker.Description = '请选择 ComfyUI 根目录（包含 main.py 和 .venv）'
    do {
        if ($picker.ShowDialog() -ne 'OK') { exit }
        $install = $picker.SelectedPath
        if (Test-NekoInstall $install) { break }
        [void][System.Windows.Forms.MessageBox]::Show('未找到 main.py 或 .venv/Scripts/pythonw.exe，请重新选择。', 'NekoCanvas')
    } while ($true)
    if (!$settings) { $settings = [pscustomobject]@{} }
    $settings | Add-Member -NotePropertyName comfy -NotePropertyValue $install -Force
    $settings | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $config -Encoding UTF8
}
$python = Join-Path $settings.comfy '.venv/Scripts/pythonw.exe'
$consolePython = Join-Path $settings.comfy '.venv/Scripts/python.exe'
$missing = & $consolePython -c "import importlib.util as u; print(' '.join(n for m,n in [('webview','pywebview'),('PIL','Pillow'),('send2trash','Send2Trash'),('requests','requests'),('safetensors','safetensors')] if not u.find_spec(m)))"
if ($LASTEXITCODE -ne 0) { throw 'Python environment check failed.' }
if ($missing) {
    $answer = [System.Windows.Forms.MessageBox]::Show("缺少组件 $missing 。要在此 ComfyUI 环境中安装吗？", 'NekoCanvas', 'YesNo')
    if ($answer -eq 'Yes') {
        $packages = $missing.Split(' ')
        & $consolePython -m pip install @packages
        if ($LASTEXITCODE -ne 0) { throw 'Could not install the missing components.' }
    } elseif ($missing -match 'Pillow') { exit }
}
Start-Process -FilePath $python -WorkingDirectory $PSScriptRoot -ArgumentList 'anima_prompt.py'
