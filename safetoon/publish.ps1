# Run by Windows Task Scheduler (task "SafeToon publish"): uploads the next episode from channel.yaml.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$py = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
$log = Join-Path $root 'out\publish.log'
New-Item -ItemType Directory -Force (Join-Path $root 'out') | Out-Null
"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm') ====" | Out-File $log -Append -Encoding utf8
$env:PYTHONIOENCODING = 'utf-8'
& $py safetoon\youtube.py publish-next *>&1 | Out-File $log -Append -Encoding utf8
& $py safetoon\site.py missing *>&1 | Out-File $log -Append -Encoding utf8
