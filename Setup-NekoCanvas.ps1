# NekoCanvas 2.8.1 · Windows PowerShell 5.1 / Windows x64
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
            return @{label=('{0}   /  {1} MiB   /  {2}' -f $values[0],$values[1],$values[2]); allowed=([int]($values[2].Trim().Split('.')[0]) -ge 580 -and [double]$values[3] -ge 7.5); vendor='nvidia'}
        }
    }
    try {
        $adapters = Get-CimInstance -ClassName Win32_VideoController -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -and $_.Name -notmatch 'Microsoft Basic Display|Remote Display' }
        $amd = $adapters | Where-Object { $_.Name -match 'AMD|Radeon' } | Select-Object -First 1
        if ($amd) {
            return @{label=('{0}  (AMD)' -f $amd.Name.Trim()); allowed=$false; vendor='amd'}
        }
        $other = $adapters | Select-Object -First 1
        if ($other) {
            return @{label=$other.Name.Trim(); allowed=$false; vendor='other'}
        }
    } catch { }
    return @{label=(Get-NekoText '未找到 NVIDIA 驱动' 'NVIDIA driver not found');allowed=$false;vendor='none'}
}
function Initialize-NekoPython([string]$Root) {
    $python = Join-Path $Root 'python\python.exe'
    $archive = Join-Path $Root 'python.tar.gz'
    $sha = '7369f7a35f261222a6ac8b3a87c1c88eeebee8af945d85346202591a64038dd3'
    $url = 'https://releases.astral.sh/github/python-build-standalone/releases/download/20261026/cpython-3.13.18%2B20261026-x86_64-pc-windows-msvc-install_only_stripped.tar.gz'
    if (!(Test-Path -LiteralPath $archive)) {
        $partial = "$archive.part"
        $curl = Join-Path ([Environment]::SystemDirectory) 'curl.exe'
        $size = 22023022
        $sources = @($url, $url.Replace('releases.astral.sh/github/', 'github.com/astral-sh/'))
        for ($attempt = 0; $attempt -lt 4; $attempt++) {
            $offset = 0
            if (Test-Path -LiteralPath $partial) {
                $part = Get-Item -LiteralPath $partial
                if ($part.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected Python partial link.' }
                $offset = $part.Length
                if ($offset -eq $size -and (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -eq $sha) { break }
                if ($offset -ge $size) {
                    Move-Item -LiteralPath $partial -Destination "$partial.bad-$([guid]::NewGuid())"
                    $offset = 0
                }
            }
            Write-Host "Python 3.13  ($offset / $size bytes)"
            $source = $sources[$attempt % 2]
            & $curl --show-error --progress-bar --proto '=https' --proto-redir '=https' --fail --location --continue-at $offset --connect-timeout 20 --speed-limit 1024 --speed-time 60 --max-time 1800 --output $partial $source
            if ($LASTEXITCODE -eq 0) { break }
            if ($LASTEXITCODE -eq 33 -and $offset -gt 0) {
                Move-Item -LiteralPath $partial -Destination "$partial.no-range-$([guid]::NewGuid())"
            }
        }
        if (!(Test-Path -LiteralPath $partial) -or (Get-Item -LiteralPath $partial).Length -lt $size) { throw 'Python download incomplete. Reopen the same folder to resume.' }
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
    $form.Text = 'NekoCanvas   /   v2.8.1'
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
    $fine=New-NekoControl CheckBox (Get-NekoText '精细插画   ·   Aesthetic + Pose  +4.23 GB' 'Fine illustrations   ·   Aesthetic + Pose  +4.23 GB') 30 215 565 30
    $summary=New-NekoControl Label '' 28 257 580 55
    $bar=New-NekoControl ProgressBar '' 30 317 568 9
    $info=New-NekoControl Label '' 28 338 574 54
    $reuse=New-NekoControl Button (Get-NekoText '接入已有 ComfyUI' 'Use existing ComfyUI') 30 402 184 46
    $external=New-NekoControl Button (Get-NekoText '连接外部端口 (A卡)' 'External URL (AMD)') 224 402 184 46
    $begin=New-NekoControl Button (Get-NekoText '安装并启动' 'Install and launch') 418 402 180 46
    $notes=New-NekoControl Label (Get-NekoText '将联网下载 Python、PyTorch、ComfyUI 和 Anima。安装前请查阅 README 中的模型条款。' 'Downloads Python, PyTorch, ComfyUI and Anima. See README for model terms.') 29 463 574 56
    $notes.ForeColor=[Drawing.Color]::FromArgb(121,104,135)
    foreach ($button in @($begin,$browse,$reuse,$external)) {
        $button.FlatStyle='Flat'
        $button.FlatAppearance.BorderSize=0
        $button.BackColor=[Drawing.Color]::FromArgb(241,232,248)
        $button.Cursor=[Windows.Forms.Cursors]::Hand
    }
    $begin.BackColor=$title.ForeColor
    $begin.ForeColor=[Drawing.Color]::White
    $begin.Enabled=($gpu.allowed -and [Environment]::Is64BitOperatingSystem)
    $estimate={
        $gb=5.628 + [int]$fine.Checked*4.233 + [int]$chinese.Checked*0.316
        $need=27 + 6*[int]$fine.Checked
        $summary.Text=(Get-NekoText '模型约 {0:N2} GB，另需数 GB 运行环境。建议预留 {1} GiB。' 'Models: {0:N2} GB plus several GB of dependencies. Reserve {1} GiB.') -f $gb,$need
        try {
            $drive=New-Object IO.DriveInfo([IO.Path]::GetPathRoot($dir.Text))
            $info.Text=(Get-NekoText '当前磁盘可用 {0:N1} GiB' 'Free space: {0:N1} GiB') -f ($drive.AvailableFreeSpace/1GB)
        } catch { $info.Text=Get-NekoText '请选择本地磁盘。' 'Choose a local drive.' }
        if (!$begin.Enabled) {
            if ($gpu.vendor -eq 'amd') {
                $info.Text=Get-NekoText '检测到 AMD 显卡。自动安装目前仅支持 NVIDIA（算力 7.5+、驱动 580+）。请先跑通 ROCm / ZLUDA / DirectML / 便携版 ComfyUI，再点「接入已有 ComfyUI」或「连接外部端口」。' 'AMD GPU detected. Automatic setup currently targets NVIDIA (compute 7.5+, driver 580+). Run ComfyUI via ROCm, ZLUDA, DirectML or Portable first, then choose Use existing ComfyUI or External URL.'
            } else {
                $info.Text=Get-NekoText '自动安装需 Windows x64、NVIDIA 算力 7.5 以上和 580 系列或更新驱动。可接入已有环境或连接外部端口。' 'Automatic setup needs Windows x64, NVIDIA compute 7.5+ and driver 580+. Existing or external ComfyUI instances are supported.'
            }
        }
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
    $external.Add_Click({$form.Tag='external';$form.Close()})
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
function Test-NekoServer([string]$Address) {
    $uri = $null
    if (![Uri]::TryCreate($Address,[UriKind]::Absolute,[ref]$uri) -or
        $uri.Scheme -notin @('http','https') -or $uri.UserInfo -or $uri.Query -or $uri.Fragment) {
        throw (Get-NekoText '请输入 ComfyUI 根地址，不含密码、参数或页面片段。' 'Enter the ComfyUI base URL without credentials, query or fragment.')
    }
    try {
        $stats = Invoke-RestMethod -Uri ($Address.TrimEnd('/')+'/system_stats') -TimeoutSec 5 -MaximumRedirection 0 -ErrorAction Stop
        if (!$stats.system -or $null -eq $stats.devices) { throw 'Unexpected response' }
    } catch {
        throw (Get-NekoText '未连接到 ComfyUI。请先启动能正常出图的 ComfyUI，核对地址和端口后重试。' 'Cannot reach ComfyUI. Start it and check its address and port.')
    }
}
function Show-ExternalComfyDialog([string]$defaultUrl = 'http://127.0.0.1:8188') {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $dlg = New-Object Windows.Forms.Form
    $dlg.Text = Get-NekoText '连接外部 ComfyUI' 'Connect External ComfyUI'
    $dlg.StartPosition = 'CenterScreen'
    $dlg.ClientSize = New-Object Drawing.Size(520,230)
    $dlg.FormBorderStyle = 'FixedDialog'
    $dlg.MaximizeBox = $false
    $dlg.Font = New-Object Drawing.Font('Microsoft YaHei UI',9.5)
    $lbl1 = New-Object Windows.Forms.Label
    $lbl1.Text = Get-NekoText 'ComfyUI 服务地址（如 http://127.0.0.1:8188）：' 'ComfyUI Server URL (e.g. http://127.0.0.1:8188):'
    $lbl1.SetBounds(20,18,480,22)
    $urlBox = New-Object Windows.Forms.TextBox
    $urlBox.Text = $defaultUrl
    $urlBox.SetBounds(20,44,480,28)
    $lbl2 = New-Object Windows.Forms.Label
    $lbl2.Text = Get-NekoText '轻量前端运行目录（将自动创建 NekoCanvasRuntime，仅装界面依赖）：' 'UI runtime parent folder (creates NekoCanvasRuntime for UI deps only):'
    $lbl2.SetBounds(20,86,480,22)
    $dirBox = New-Object Windows.Forms.TextBox
    $dirBox.Text = $env:LOCALAPPDATA
    $dirBox.SetBounds(20,112,386,28)
    $brw = New-Object Windows.Forms.Button
    $brw.Text = Get-NekoText '更改…' 'Browse'
    $brw.SetBounds(414,111,86,30)
    $brw.Add_Click({
        $fb = New-Object Windows.Forms.FolderBrowserDialog
        if ($fb.ShowDialog($dlg) -eq 'OK') { $dirBox.Text = $fb.SelectedPath }
    })
    $ok = New-Object Windows.Forms.Button
    $ok.Text = Get-NekoText '检测并连接' 'Test and connect'
    $ok.SetBounds(268,166,112,36)
    $cancel = New-Object Windows.Forms.Button
    $cancel.Text = Get-NekoText '取消' 'Cancel'
    $cancel.SetBounds(388,166,112,36)
    $ok.Add_Click({
        $u = $urlBox.Text.Trim().TrimEnd('/')
        if ($u -notmatch '^https?://') {
            [void][Windows.Forms.MessageBox]::Show((Get-NekoText '请输入以 http:// 或 https:// 开头的地址。' 'Enter a URL starting with http:// or https://.'), 'NekoCanvas')
            return
        }
        if (![IO.Path]::IsPathRooted($dirBox.Text.Trim())) {
            [void][Windows.Forms.MessageBox]::Show((Get-NekoText '请选择有效的绝对路径。' 'Choose a valid absolute path.'), 'NekoCanvas')
            return
        }
        $dlg.UseWaitCursor = $true
        try {
            Test-NekoServer $u
            $dlg.Tag = @{ url = $u; runtimeRoot = [IO.Path]::GetFullPath($dirBox.Text.Trim()) }
        } catch {
            [void][Windows.Forms.MessageBox]::Show($_.Exception.Message,'NekoCanvas')
            return
        } finally { $dlg.UseWaitCursor = $false }
        $dlg.Close()
    })
    $cancel.Add_Click({ $dlg.Close() })
    $dlg.Controls.AddRange(@($lbl1,$urlBox,$lbl2,$dirBox,$brw,$ok,$cancel))
    [void]$dlg.ShowDialog()
    $res = $dlg.Tag
    $dlg.Dispose()
    return $res
}
