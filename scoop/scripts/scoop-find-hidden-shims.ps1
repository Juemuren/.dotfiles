#Requires -Version 7.0

<#
.SYNOPSIS
Lists hidden Scoop shims.

.DESCRIPTION
Filters `scoop shim list` to shims marked as hidden.

.EXAMPLE
scoop-find-hidden-shims.ps1
#>
scoop shim list
| Where-Object isHidden -EQ $true
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
