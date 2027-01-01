#Requires -Version 7.0

<#
.SYNOPSIS
Records installed Scoop apps per bucket into a destination directory.

.DESCRIPTION
Writes one text file per bucket under Destination containing the installed
app names in that bucket.

.PARAMETER Destination
Directory to write the per-bucket app lists to.

.EXAMPLE
record/apps.ps1 -Destination ../apps
#>
param(
    [Parameter(Mandatory)]
    [string]$Destination
)

sfsu bucket list --json
| jq -r '.[].name'
| ForEach-Object {
    sfsu list --json --descending --bucket $_
    | jq -r '.[].name' > (Join-Path $Destination "$_.txt")
}
