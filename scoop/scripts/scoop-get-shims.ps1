#Requires -Version 7.0

<#
.SYNOPSIS
Lists Scoop shim names declared by an app.

.DESCRIPTION
Outputs the sorted shim names declared in the Scoop manifest of AppName.

.PARAMETER AppName
Name of the Scoop app to inspect.

.EXAMPLE
scoop-get-shims.ps1 git
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$AppName
)

scoop info $AppName
| Select-Object -ExpandProperty Binaries
| ForEach-Object {
    $_ -split ' \| ' -replace '\.exe' -replace '.*\\'
} | Sort-Object
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
