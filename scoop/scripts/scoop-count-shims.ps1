#Requires -Version 7.0

<#
.SYNOPSIS
Counts Scoop shims grouped by source.

.DESCRIPTION
Groups `scoop shim list` entries by Source and prints each source with its
shim count, sorted by count.

.EXAMPLE
scoop-count-shims.ps1
#>
scoop shim list
| Group-Object Source
| Select-Object Name, Count
| Sort-Object Count
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
