#Requires -Version 7.0

<#
.SYNOPSIS
Installs PowerShell modules listed in a file.

.DESCRIPTION
Reads module names from Source and installs each into the current user scope.

.PARAMETER Source
File listing module names, one per line.

.EXAMPLE
restore.ps1 -Source modules.txt
#>
param(
    [Parameter(Mandatory)]
    [string]$Source
)

$ErrorActionPreference = 'Stop'

Get-Content -LiteralPath $Source | ForEach-Object {
    Install-Module -Name $_ -Scope CurrentUser
}
