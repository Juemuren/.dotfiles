#Requires -Version 7.0
<#
.SYNOPSIS
Provides the Get-RegisteredDistribution function for WSL automation scripts.

.DESCRIPTION
Reads the WSL registry entries and returns registered distribution names
sorted and deduplicated. Dot-source this file before calling the function.

.EXAMPLE
. ./helper/registered-distributions.ps1
Get-RegisteredDistribution
#>

function Get-RegisteredDistribution {
    $ErrorActionPreference = 'Stop'

    # wsl --list output is unreliable when redirected.
    $registryPath = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
    if (Test-Path -LiteralPath $registryPath) {
        Get-ChildItem -LiteralPath $registryPath |
            ForEach-Object { (Get-ItemProperty -LiteralPath $_.PSPath).DistributionName } |
            Where-Object { $_ } |
            Sort-Object -Unique
    }
}
