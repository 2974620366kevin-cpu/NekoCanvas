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
if (!(Test-NekoInstall $settings.comfy) -or $args -contains '--setup') {
    . (Join-Path $PSScriptRoot 'Setup-NekoCanvas.ps1')
    $choice = Show-NekoWizard
    if (!$choice) { exit }
    if ($choice -eq 'existing') {
    $picker = New-Object System.Windows.Forms.FolderBrowserDialog
    $picker.Description = '请选择 ComfyUI 根目录（包含 main.py 和 .venv）'
    do {
        if ($picker.ShowDialog() -ne 'OK') { exit }
        $install = $picker.SelectedPath
        if (Test-NekoInstall $install) { break }
        [void][System.Windows.Forms.MessageBox]::Show('未找到 main.py 或 .venv/Scripts/pythonw.exe，请重新选择。', 'NekoCanvas')
    } while ($true)
    } else {
        $root = $choice.folder
        $install = Join-Path $root 'ComfyUI'
        $log = Join-Path $root 'installation.log'
        Write-Host "NekoCanvas 1.5 Preview | $root"
        Write-Host (Get-NekoText '正在准备独立环境，请保持窗口打开。中断后可选择原目录重试。' 'Preparing the runtime. Keep this window open. Retry using the same destination if interrupted.')
        $runtime = Initialize-NekoPython $root
        $options = @()
        if ($choice.fine) { $options += '--fine' }
        if ($choice.chinese) { $options += '--chinese' }
        $env:PYTHONUTF8='1'
        [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
        & $runtime -I -X utf8 -u (Join-Path $PSScriptRoot 'installer.py') $root @options |
            ForEach-Object {
                Add-Content -LiteralPath $log -Value $_ -Encoding UTF8
                if ($_ -match '^@(\d+)\|(.+)$') {
                    Write-Progress -Activity 'NekoCanvas' -Status $Matches[2] -PercentComplete ([int]$Matches[1])
                    Write-Host ("[{0}%] {1}" -f $Matches[1],$Matches[2])
                } else { Write-Host $_ }
            }
        if ($LASTEXITCODE -ne 0 -or !(Test-NekoInstall $install)) { throw "Setup failed. See $log" }
        Write-Progress -Activity 'NekoCanvas' -Completed
    }
    if (!$settings) { $settings = [pscustomobject]@{} }
    $settings | Add-Member -NotePropertyName comfy -NotePropertyValue $install -Force
    $stagedConfig = "$config.$PID.tmp"
    $settings | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $stagedConfig -Encoding UTF8
    Move-Item -LiteralPath $stagedConfig -Destination $config -Force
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
