$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'ops\stop.ps1') @args
