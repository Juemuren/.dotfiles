#Requires -Version 7.0

<#
.SYNOPSIS
Records Scoop buckets and apps into the module directory.

.DESCRIPTION
Runs the bucket and app recorders and writes buckets.json and apps/ under
Destination.

.PARAMETER Destination
Module directory to write the Scoop state to.

.EXAMPLE
record/index.ps1 -Destination .
#>
param(
    [Parameter(Mandatory)]
    [string]$Destination
)

& "$PSScriptRoot/buckets.ps1" -Destination (Join-Path $Destination 'buckets.json')
& "$PSScriptRoot/apps.ps1" -Destination (Join-Path $Destination 'apps')
