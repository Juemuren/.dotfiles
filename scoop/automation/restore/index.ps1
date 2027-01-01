#Requires -Version 7.0

<#
.SYNOPSIS
Restores Scoop buckets and apps from the module directory.

.DESCRIPTION
Adds buckets and installs apps recorded under Source.

.PARAMETER Source
Module directory containing the recorded Scoop state.

.EXAMPLE
restore/index.ps1 -Source .
#>
param(
    [Parameter(Mandatory)]
    [string]$Source
)

$ErrorActionPreference = 'Stop'

& "$PSScriptRoot/buckets.ps1" -Source (Join-Path $Source 'buckets.json')
& "$PSScriptRoot/apps.ps1" -Source (Join-Path $Source 'apps')
