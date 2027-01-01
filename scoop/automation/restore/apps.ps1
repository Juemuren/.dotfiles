#Requires -Version 7.0

<#
.SYNOPSIS
Installs Scoop apps recorded in a source directory.

.DESCRIPTION
Reads each bucket text file under Source and installs the listed apps for
that bucket.

.PARAMETER Source
Directory containing the recorded per-bucket app lists.

.EXAMPLE
restore/apps.ps1 -Source ../apps
#>
param(
    [Parameter(Mandatory)]
    [string]$Source
)

$ErrorActionPreference = 'Stop'

Get-ChildItem -LiteralPath $Source -Filter '*.txt' -File
| ForEach-Object {
    $bucket = $_.BaseName
    $apps = @(
        Get-Content -LiteralPath $_.FullName
        | ForEach-Object { "$bucket/$_" }
    )
    scoop install @apps
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install Scoop apps from '$($_.Name)' (exit code $LASTEXITCODE)."
    }
}
