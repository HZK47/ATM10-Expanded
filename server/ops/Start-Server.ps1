$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $root 'runtime'
$hostScript = Join-Path $PSScriptRoot 'server_host.py'
$python = (Get-Command python.exe -ErrorAction Stop).Source
$java = (Get-Command java.exe -ErrorAction Stop).Source
$hostArgs = @('-B', ('"{0}"' -f $hostScript), 'start',
    '--runtime', ('"{0}"' -f $runtime), '--java', ('"{0}"' -f $java))
Start-Process -FilePath $python -ArgumentList $hostArgs -WorkingDirectory $root -WindowStyle Hidden -PassThru |
    Select-Object Id
