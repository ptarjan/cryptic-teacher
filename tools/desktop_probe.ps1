# What tools/desktop_busy.py decides on, as one JSON line: the game processes
# running ($Names, and anything run from $GameDirs but not $NotGameDirs, set by the caller), the 3D engines' utilisation summed over
# every process but the VLM's ($Vlm, set by the caller: llama-server's
# CUDA work shows on the 3D engines, 50-1700% summed), our OCR's and any program's or Python script's in $NotGameDirs, averaged
# over three one-second samples, the pids of the OCR sessions
# (tools/ocr_remote.py serve) and the GPU OCR server (tools/ocr_gpu.py serve)
# running here, the free physical memory in MB, and the VLC windows playing a
# video ($video: VLC titles its window "<file> - VLC media player" while a file
# is open, plain "VLC media player" when idle), plus every program the GPU's video
# decoder is working for (a video playing in Chrome, or any player; it stops once
# the video is paused), named by process.
$ProgressPreference = 'SilentlyContinue'
$games = @(Get-Process -Name $Names -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
# Any program run from a game folder ($GameDirs, less $NotGameDirs) is a game too.
$games += @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
    $p = $_.Path; $p -and ($GameDirs | Where-Object { $p.StartsWith($_, 'OrdinalIgnoreCase') }) -and
    -not ($NotGameDirs | Where-Object { $p.StartsWith($_, 'OrdinalIgnoreCase') }) } | ForEach-Object { $_.Name })
$video = @(Get-Process -Name vlc -ErrorAction SilentlyContinue | Where-Object { $t = $_.MainWindowTitle; $t -and $t -ne 'VLC media player' } | ForEach-Object { $_.MainWindowTitle -replace ' - VLC media player$', '' })
$py = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
$serving = @($py | Where-Object { $_.CommandLine -match 'ocr_(remote|gpu)\.py serve' } | ForEach-Object { $_.ProcessId })
$sets = @(Get-Counter '\GPU Engine(*engtype_3D)\Utilization Percentage', '\GPU Engine(*engtype_VideoDecode)\Utilization Percentage' -SampleInterval 1 -MaxSamples 3 -ErrorAction SilentlyContinue)
# Listed after sampling: a llama-server llama-swap starts mid-sample (a model swap) is ours too.
$ours = @(Get-Process -Name $Vlm -ErrorAction SilentlyContinue | ForEach-Object { "pid_$($_.Id)_" }) + @($serving | ForEach-Object { "pid_$($_)_" })
# So is any program run from a $NotGameDirs folder (12-23: the voice service's whisper-server read as a game).
$ours += @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $p = $_.Path; $p -and ($NotGameDirs | Where-Object { $p.StartsWith($_, 'OrdinalIgnoreCase') }) } | ForEach-Object { "pid_$($_.Id)_" })
# A Python script in a $NotGameDirs folder (an image render) is another job of ours, whatever folder its python.exe is in.
$ours += @($py | Where-Object { $c = "$($_.CommandLine)"; $NotGameDirs | Where-Object { $c.IndexOf($_, [StringComparison]::OrdinalIgnoreCase) -ge 0 } } | ForEach-Object { "pid_$($_.ProcessId)_" })
# And WSL's own machine: its CUDA work (tools/ocr_gpu.py's card server) is not a game.
$ours += @(Get-Process -Name vmmem*, vmwp -ErrorAction SilentlyContinue | ForEach-Object { "pid_$($_.Id)_" })
$others = $sets.CounterSamples | Where-Object { $i = $_.InstanceName; $i -like '*engtype_3D' -and -not ($ours | Where-Object { $i.StartsWith($_) }) }
# A program the video decoder worked for in any sample is playing video.
$decPids = @($sets.CounterSamples | Where-Object { $_.InstanceName -like '*engtype_VideoDecode' -and $_.CookedValue -gt 0 } | ForEach-Object { if ($_.InstanceName -match '^pid_(\d+)_') { [int]$Matches[1] } } | Sort-Object -Unique)
if ($decPids) { $video += @(Get-Process -Id $decPids -ErrorAction SilentlyContinue | ForEach-Object { $_.Name } | Sort-Object -Unique) }
$gpu = ($others | Measure-Object -Property CookedValue -Sum).Sum / [math]::Max(1, $sets.Count)
$freeMB = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
# The game-guard's flag: written when a game starts, before it drains and stops llama-server (up to 60s),
# removed once the game has ended and llama-swap is back.
$pending = [bool](Test-Path 'D:\llm\game-pending')
@{pending = $pending; games = $games; gpu3d = [math]::Round($gpu, 1); serving = $serving; freeMB = $freeMB; video = $video} | ConvertTo-Json -Compress
