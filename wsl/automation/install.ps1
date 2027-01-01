#Requires -Version 5.1

<#
.SYNOPSIS
Install WSL itself; choose and initialize a distribution separately.

.DESCRIPTION
Checks whether WSL is already available and installs it without a Linux
distribution when missing.

.EXAMPLE
install.ps1 -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param()

wsl.exe --status *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Output 'WSL is already installed.'
    return
}

$ErrorActionPreference = 'Stop'

if (-not $PSCmdlet.ShouldProcess('WSL', 'Install without a Linux distribution')) {
    return
}

$process = Start-Process -FilePath 'wsl.exe' -ArgumentList '--install', '--no-distribution' `
    -Verb RunAs -WindowStyle Hidden -Wait -PassThru
$exitCode = $process.ExitCode

if ($exitCode -eq 3010) {
    # Installation succeeded; restart required.
    Write-Warning 'Restart Windows before using WSL.'
}
elseif ($exitCode -ne 0) {
    throw "WSL installation failed with exit code $exitCode."
}
