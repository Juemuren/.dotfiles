#Requires -Version 7.0

<#
.SYNOPSIS
Records configured Scoop buckets into a JSON file.

.DESCRIPTION
Writes the bucket name and source list to the given Destination file.

.PARAMETER Destination
JSON file to write the bucket list to.

.EXAMPLE
record/buckets.ps1 -Destination ../buckets.json
#>
param(
    [Parameter(Mandatory)]
    [string]$Destination
)

sfsu bucket list --json
| jq '[.[] | {name, source}]' > $Destination
