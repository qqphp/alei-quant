$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'ops\restart-api.ps1') @args
