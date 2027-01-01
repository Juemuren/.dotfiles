#Requires -Version 7.0

<#
.SYNOPSIS
Records registered WSL distribution names into a text file.

.DESCRIPTION
Writes each registered distribution on its own line to Destination.

.PARAMETER Destination
File to write the distribution list to.

.EXAMPLE
record.ps1 -Destination distributions.txt
#>
param(
    [Parameter(Mandatory)]
    [string]$Destination
)

$ErrorActionPreference = 'Stop'

. "$PSScriptRoot/helper/registered-distributions.ps1"
$distributions = @(Get-RegisteredDistribution)

$content = if ($distributions.Count) { ($distributions -join "`n") + "`n" } else { '' }

[IO.File]::WriteAllText($Destination, $content, [Text.UTF8Encoding]::new($false))
