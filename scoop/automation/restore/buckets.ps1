#Requires -Version 7.0

<#
.SYNOPSIS
Adds Scoop buckets recorded in a JSON file.

.DESCRIPTION
Reads bucket names and sources from Source and adds any that are not already
configured.

.PARAMETER Source
JSON file listing the buckets to add.

.EXAMPLE
restore/buckets.ps1 -Source ../buckets.json
#>
[Diagnostics.CodeAnalysis.SuppressMessageAttribute(
    'PSAvoidUsingPositionalParameters',
    '',
    Justification = 'scoop uses positional CLI subcommands and arguments.'
)]
param(
    [Parameter(Mandatory)]
    [string]$Source
)

$ErrorActionPreference = 'Stop'
$bucketAlreadyExistsExitCode = 2

Get-Content -LiteralPath $Source -Raw
| ConvertFrom-Json
| ForEach-Object {
    scoop bucket add $_.name $_.source
    if ($LASTEXITCODE -notin 0, $bucketAlreadyExistsExitCode) {
        throw "Failed to add Scoop bucket '$($_.name)' (exit code $LASTEXITCODE)."
    }
}
