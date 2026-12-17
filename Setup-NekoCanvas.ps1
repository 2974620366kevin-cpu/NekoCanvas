# NekoCanvas 1.5 Preview · Windows PowerShell 5.1 / Windows x64
$script:cn = [Globalization.CultureInfo]::CurrentUICulture.Name -like 'zh*'
function Get-NekoText($Chinese,$English) {
    if ($script:cn) { return $Chinese }
    return $English
}
function Get-NekoGPU {
    $tool = Join-Path ([Environment]::SystemDirectory) 'nvidia-smi.exe'
    if (!(Test-Path -LiteralPath $tool)) {
        $tool = Join-Path $env:ProgramFiles 'NVIDIA Corporation\NVSMI\nvidia-smi.exe'
    }
    if (Test-Path -LiteralPath $tool) {
        $raw = & $tool --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader,nounits 2>$null | Select-Object -First 1
        if ($raw) {
            $values = $raw.Split(',')
            return @{label=('{0}   /  {1} MiB   /  {2}' -f $values[0],$values[1],$values[2]); allowed=([int]($values[2].Trim().Split('.')[0]) -ge 580 -and [double]$values[3] -ge 7.5)}
        }
    }
    return @{label=(Get-NekoText '未找到 NVIDIA 驱动' 'NVIDIA driver not found');allowed=$false}
}
function Initialize-NekoPython([string]$Root) {
    $python = Join-Path $Root 'python\python.exe'
    $archive = Join-Path $Root 'python.tar.gz'
    $sha = '7369f7a35f261222a6ac8b3a87c1c88eeebee8af945d85346202591a64038dd3'
    $url = 'https://releases.astral.sh/github/python-build-standalone/releases/download/20261026/cpython-3.13.18%2B20261026-x86_64-pc-windows-msvc-install_only_stripped.tar.gz'
    if (!(Test-Path -LiteralPath $archive)) {
        $partial = "$archive.part"
        $curl = Join-Path ([Environment]::SystemDirectory) 'curl.exe'
        & $curl --silent --show-error --proto '=https' --proto-redir '=https' --fail --location --retry 4 --connect-timeout 20 --max-time 300 --output $partial $url
        if ($LASTEXITCODE -ne 0) { throw 'Python download failed. Retry after checking your network.' }
        if ((Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $sha) { throw 'Python SHA-256 mismatch.' }
        Move-Item -LiteralPath $partial -Destination $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha) { throw 'Unexpected Python archive. Choose a clean installation folder.' }
    if (!(Test-Path -LiteralPath $python)) {
        $stage = Join-Path $Root ('extract-' + [guid]::NewGuid().ToString('N'))
        [void][IO.Directory]::CreateDirectory($stage)
        $tar = Join-Path ([Environment]::SystemDirectory) 'tar.exe'
        & $tar -xzf $archive -C $stage
        if ($LASTEXITCODE -ne 0) { throw 'Could not extract Python.' }
        if (Test-Path -LiteralPath (Join-Path $Root 'python')) { throw 'Existing python directory is incomplete. Choose a new folder.' }
        Move-Item -LiteralPath (Join-Path $stage 'python') -Destination $Root
        [IO.Directory]::Delete($stage,$false)
    }
    return $python
}
function New-NekoControl($Kind,$Text,$X,$Y,$W,$H) {
    $item = New-Object ("System.Windows.Forms." + $Kind)
    $item.Text=$Text
    $item.SetBounds($X,$Y,$W,$H)
    $form.Controls.Add($item)
    return $item
}
function Show-NekoWizard {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $form = New-Object Windows.Forms.Form
    $form.Text = 'NekoCanvas   /   v1.5 Preview'
    $form.StartPosition = 'CenterScreen'
    $form.ClientSize = New-Object Drawing.Size(630,526)
    $form.FormBorderStyle='FixedDialog'
    $form.MaximizeBox=$false
    $form.Font=New-Object Drawing.Font('Microsoft YaHei UI',10)
    $form.BackColor=[Drawing.Color]::FromArgb(255,252,251)
    $form.ForeColor=[Drawing.Color]::FromArgb(56,43,65)
    $title=New-NekoControl Label 'NekoCanvas' 26 16 285 43
    $title.Font=New-Object Drawing.Font('Georgia',22,[Drawing.FontStyle]::Bold)
    $title.ForeColor=[Drawing.Color]::FromArgb(203,65,91)
    $subtitle=New-NekoControl Label (Get-NekoText '首次安装    /    本地 AI 绘画' 'SETUP   /   LOCAL STUDIO') 328 28 269 26
    $subtitle.TextAlign='MiddleRight'
    $gpu=Get-NekoGPU
    $gpuLine=New-NekoControl Label $gpu.label 29 70 570 25
    $gpuLine.ForeColor=[Drawing.Color]::FromArgb(93,73,117)
    $location=New-NekoControl Label (Get-NekoText '安装位置  ·  自动创建 NekoCanvasRuntime 子目录' 'Destination   /   creates a NekoCanvasRuntime subfolder') 29 113 577 24
    $dir=New-NekoControl TextBox $env:LOCALAPPDATA 30 143 467 30
    $browse=New-NekoControl Button (Get-NekoText '更改…' 'Browse') 506 141 92 32
    $chinese=New-NekoControl CheckBox (Get-NekoText '中文自由描述   ·   本地翻译  +0.32 GB' 'Chinese prompt translation   +0.32 GB') 30 183 565 30
    $chinese.Checked=$script:cn
    $fine=New-NekoControl CheckBox (Get-NekoText '精细插画   ·   Aesthetic  +4.18 GB' 'Fine illustrations   ·   Aesthetic  +4.18 GB') 30 215 565 30
    $summary=New-NekoControl Label '' 28 257 580 55
    $bar=New-NekoControl ProgressBar '' 30 317 568 9
    $info=New-NekoControl Label '' 28 338 574 54
    $reuse=New-NekoControl Button (Get-NekoText '接入已有 ComfyUI' 'Use existing ComfyUI') 30 402 256 46
    $begin=New-NekoControl Button (Get-NekoText '安装并启动' 'Install and launch') 298 402 300 46
    $notes=New-NekoControl Label (Get-NekoText '将联网下载 Python、PyTorch、ComfyUI 和 Anima。安装前请查阅 README 中的模型条款。' 'Downloads Python, PyTorch, ComfyUI and Anima. See README for model terms.') 29 463 574 56
    $notes.ForeColor=[Drawing.Color]::FromArgb(121,104,135)
    foreach ($button in @($begin,$browse,$reuse)) {
        $button.FlatStyle='Flat'
        $button.FlatAppearance.BorderSize=0
        $button.BackColor=[Drawing.Color]::FromArgb(241,232,248)
        $button.Cursor=[Windows.Forms.Cursors]::Hand
    }
    $begin.BackColor=$title.ForeColor
    $begin.ForeColor=[Drawing.Color]::White
    $begin.Enabled=($gpu.allowed -and [Environment]::Is64BitOperatingSystem)
    $estimate={
        $gb=5.628 + [int]$fine.Checked*4.182 + [int]$chinese.Checked*0.316
        $need=27 + 6*[int]$fine.Checked
        $summary.Text=(Get-NekoText '模型约 {0:N2} GB，另需数 GB 运行环境。建议预留 {1} GiB。' 'Models: {0:N2} GB plus several GB of dependencies. Reserve {1} GiB.') -f $gb,$need
        try {
            $drive=New-Object IO.DriveInfo([IO.Path]::GetPathRoot($dir.Text))
            $info.Text=(Get-NekoText '当前磁盘可用 {0:N1} GiB' 'Free space: {0:N1} GiB') -f ($drive.AvailableFreeSpace/1GB)
        } catch { $info.Text=Get-NekoText '请选择本地磁盘。' 'Choose a local drive.' }
        if (!$begin.Enabled) { $info.Text=Get-NekoText '自动安装需 Windows x64、NVIDIA 算力 7.5 以上和 580 系列或更新驱动。可接入已有环境。' 'Automatic setup needs Windows x64, NVIDIA compute 7.5+ and driver 580+. Existing setups are supported.' }
    }
    $browse.Add_Click({
        $dialog=New-Object Windows.Forms.FolderBrowserDialog
        if ($dialog.ShowDialog($form) -eq 'OK') { $dir.Text=$dialog.SelectedPath }
    })
    $dir.Add_TextChanged($estimate)
    $fine.Add_CheckedChanged($estimate)
    $chinese.Add_CheckedChanged($estimate)
    & $estimate
    $reuse.Add_Click({$form.Tag='existing';$form.Close()})
    $begin.Add_Click({
        try {
            if (![IO.Path]::IsPathRooted($dir.Text)) { throw 'Choose an absolute path.' }
            $folder=Join-Path ([IO.Path]::GetFullPath($dir.Text)) 'NekoCanvasRuntime'
            $marker=Join-Path $folder '.nekocanvas-runtime'
            if (!(Test-Path -LiteralPath $marker)) {
                if ((Test-Path -LiteralPath $folder) -and (Get-ChildItem -LiteralPath $folder -Force | Select-Object -First 1)) { throw 'This destination is not empty. Choose another folder.' }
                $drive=New-Object IO.DriveInfo([IO.Path]::GetPathRoot($folder))
                if ($drive.AvailableFreeSpace -lt (27+6*[int]$fine.Checked)*1GB) {throw 'Insufficient disk space. Choose another drive.'}
                [void][IO.Directory]::CreateDirectory($folder)
                [IO.File]::WriteAllText($marker,'1')
            } elseif ([IO.File]::ReadAllText($marker).Trim() -ne '1') {throw 'Unknown installation folder.'}
            $form.Tag=@{folder=$folder;fine=$fine.Checked;chinese=$chinese.Checked}
            $form.Close()
        } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message,'NekoCanvas') }
    })
    [void]$form.ShowDialog()
    $result=$form.Tag
    $form.Dispose()
    return $result
}
