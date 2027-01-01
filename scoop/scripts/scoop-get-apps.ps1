#Requires -Version 7.0

<#
.SYNOPSIS
Lists installed Scoop apps from a bucket.

.DESCRIPTION
Outputs the names of apps installed from the given Scoop bucket.

.PARAMETER BucketName
Name of the bucket to filter installed apps by.

.EXAMPLE
scoop-get-apps.ps1 main
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$BucketName
)

scoop list 6>$null
| Where-Object Source -EQ $BucketName
| Select-Object -ExpandProperty Name
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
