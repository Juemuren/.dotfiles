#Requires -Version 7.0

<#
.SYNOPSIS
Lists configured Scoop bucket names.

.DESCRIPTION
Outputs the names of all buckets known to Scoop.

.EXAMPLE
scoop-get-buckets.ps1
#>
scoop bucket list
| Select-Object -ExpandProperty Name
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
