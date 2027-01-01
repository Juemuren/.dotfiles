#Requires -Version 7.0

<#
.SYNOPSIS
Lists Scoop shims whose source is External.

.DESCRIPTION
Filters `scoop shim list` to shims coming from external sources.

.EXAMPLE
scoop-find-external-shims.ps1
#>
scoop shim list
| Where-Object Source -EQ External
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
