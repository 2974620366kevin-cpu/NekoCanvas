$ErrorActionPreference = 'Stop'
$config = Join-Path $PSScriptRoot 'local.json'
$settings = $null
if (Test-Path -LiteralPath $config) {
    $settings = Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
}
function Resolve-ComfyPython([string]$folder, $cfg) {
    $candidates = @()
    if ($cfg -and $cfg.comfy_python) { $candidates += [string]$cfg.comfy_python }
    if ($folder) {
        $candidates += (Join-Path $folder '.venv\Scripts\python.exe')
        $parent = Split-Path -Path $folder -Parent
        if ($parent) { $candidates += (Join-Path $parent 'python_embeded\python.exe') }
        $candidates += (Join-Path $folder 'python_embeded\python.exe')
    }
    foreach ($py in $candidates) {
        if ($py -and (Test-Path -LiteralPath $py -PathType Leaf)) {
            $pyw = Join-Path (Split-Path -Path $py -Parent) 'pythonw.exe'
            if (!(Test-Path -LiteralPath $pyw -PathType Leaf)) { $pyw = $py }
            return @{ python = $py; pythonw = $pyw }
        }
    }
    return $null
}
function Test-NekoInstall([string]$folder, $cfg) {
    if ($cfg -and $cfg.external_comfy -eq $true) {
        return ([bool]$cfg.ui_python -and (Test-Path -LiteralPath ([string]$cfg.ui_python) -PathType Leaf))
    }
    if (!$folder) { return $false }
    return ((Test-Path -LiteralPath (Join-Path $folder 'main.py') -PathType Leaf) -and
            ($null -ne (Resolve-ComfyPython $folder $cfg)))
}
Add-Type -AssemblyName System.Windows.Forms
if (!(Test-NekoInstall $settings.comfy $settings) -or $args -contains '--setup') {
    . (Join-Path $PSScriptRoot 'Setup-NekoCanvas.ps1')
    $choice = Show-NekoWizard
    if (!$choice) { exit }
    if (!$settings) { $settings = [pscustomobject]@{} }
    if ($choice -eq 'existing') {
        $settings.PSObject.Properties.Remove('comfy_python')
        $picker = New-Object System.Windows.Forms.FolderBrowserDialog
        $picker.Description = '请选择 ComfyUI 根目录（包含 main.py，支持 .venv 或便携版 python_embeded）'
        $resolved = $null
        do {
            if ($picker.ShowDialog() -ne 'OK') { exit }
            $install = $picker.SelectedPath
            if (!(Test-Path -LiteralPath (Join-Path $install 'main.py') -PathType Leaf)) {
                [void][System.Windows.Forms.MessageBox]::Show('未找到 main.py，请重新选择 ComfyUI 根目录。', 'NekoCanvas')
                continue
            }
            $resolved = Resolve-ComfyPython $install $null
            if ($null -eq $resolved) {
                $ask = [System.Windows.Forms.MessageBox]::Show('未自动检测到 .venv 或 python_embeded。要手动选择该 ComfyUI 使用的 python.exe 吗？', 'NekoCanvas', 'YesNo')
                if ($ask -ne 'Yes') { continue }
                $fp = New-Object System.Windows.Forms.OpenFileDialog
                $fp.Filter = 'Python executable (python.exe)|python.exe|Executable (*.exe)|*.exe'
                $fp.Title = '请选择 ComfyUI 使用的 python.exe'
                if ($fp.ShowDialog() -ne 'OK') { continue }
                $settings | Add-Member -NotePropertyName comfy_python -NotePropertyValue $fp.FileName -Force
                $resolved = Resolve-ComfyPython $install $settings
            }
            if ($null -ne $resolved) { break }
        } while ($true)
        $settings | Add-Member -NotePropertyName comfy -NotePropertyValue $install -Force
        $settings | Add-Member -NotePropertyName external_comfy -NotePropertyValue $false -Force
    } elseif ($choice -eq 'external') {
        $ext = Show-ExternalComfyDialog ($(if ($settings.comfy_url) { [string]$settings.comfy_url } else { 'http://127.0.0.1:8188' }))
        if (!$ext) { exit }
        $runtimeDir = Join-Path $ext.runtimeRoot 'NekoCanvasRuntime'
        [void][IO.Directory]::CreateDirectory($runtimeDir)
        $uiPy = Initialize-NekoPython $runtimeDir
        & $uiPy -m pip install --disable-pip-version-check pywebview==6.2.1 Pillow Send2Trash requests safetensors numpy scipy aiohttp
        if ($LASTEXITCODE -ne 0) { throw 'Could not install lightweight UI dependencies.' }
        $settings | Add-Member -NotePropertyName external_comfy -NotePropertyValue $true -Force
        $settings | Add-Member -NotePropertyName comfy_url -NotePropertyValue $ext.url -Force
        $settings | Add-Member -NotePropertyName ui_python -NotePropertyValue $uiPy -Force
    } else {
        $root = $choice.folder
        $settings.PSObject.Properties.Remove('comfy_python')
        $install = Join-Path $root 'ComfyUI'
        $log = Join-Path $root 'installation.log'
        Write-Host "NekoCanvas 2.8.1 | $root"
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
        if ($LASTEXITCODE -ne 0 -or !(Test-NekoInstall $install $null)) { throw "Setup failed. See $log" }
        Write-Progress -Activity 'NekoCanvas' -Completed
        $settings | Add-Member -NotePropertyName comfy -NotePropertyValue $install -Force
        $settings | Add-Member -NotePropertyName external_comfy -NotePropertyValue $false -Force
    }
    $stagedConfig = "$config.$PID.tmp"
    $settings | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $stagedConfig -Encoding UTF8
    Move-Item -LiteralPath $stagedConfig -Destination $config -Force
}
if ($settings -and $settings.external_comfy -eq $true) {
    $consolePython = [string]$settings.ui_python
    $pyw = Join-Path (Split-Path -Path $consolePython -Parent) 'pythonw.exe'
    $python = if (Test-Path -LiteralPath $pyw -PathType Leaf) { $pyw } else { $consolePython }
} else {
    $resolvedLaunch = Resolve-ComfyPython $settings.comfy $settings
    if ($null -eq $resolvedLaunch) { throw 'ComfyUI Python not found. Run Setup-NekoCanvas.bat to reconfigure.' }
    $consolePython = $resolvedLaunch.python
    $python = $resolvedLaunch.pythonw
    # Embedded Python often omits Tk and isolates sys.path. Keep it for the
    # ComfyUI server only, without installing GUI libraries into its environment.
    if ($consolePython -match '[\\/]python_embed(?:d)?ed[\\/]' -or
        (& $consolePython -c "import importlib.util; print(int(importlib.util.find_spec('tkinter') is None))") -eq '1') {
        . (Join-Path $PSScriptRoot 'Setup-NekoCanvas.ps1')
        $runtimeDir = Join-Path $env:LOCALAPPDATA 'NekoCanvasRuntime'
        [void][IO.Directory]::CreateDirectory($runtimeDir)
        $consolePython = Initialize-NekoPython $runtimeDir
        $python = Join-Path $runtimeDir 'python\pythonw.exe'
        if (!(Test-Path -LiteralPath $python)) { $python = $consolePython }
    }
}
$missing = & $consolePython -c "import importlib.util as u; print(' '.join(n for m,n in [('webview','pywebview'),('PIL','Pillow'),('send2trash','Send2Trash'),('requests','requests'),('safetensors','safetensors'),('numpy','numpy'),('scipy','scipy'),('aiohttp','aiohttp')] if not u.find_spec(m)))"
if ($LASTEXITCODE -ne 0) { throw 'Python environment check failed.' }
if ($missing) {
    $answer = [System.Windows.Forms.MessageBox]::Show("缺少组件 $missing 。要在此环境中安装吗？", 'NekoCanvas', 'YesNo')
    if ($answer -eq 'Yes') {
        $packages = $missing.Split(' ')
        & $consolePython -m pip install @packages
        if ($LASTEXITCODE -ne 0) { throw 'Could not install the missing components.' }
    } elseif ($missing -match 'Pillow|pywebview|requests|numpy|Send2Trash') { exit }
}
Start-Process -FilePath $python -WorkingDirectory $PSScriptRoot -ArgumentList 'anima_prompt.py'
