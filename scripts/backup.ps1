$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'ops\backup.ps1') @args
