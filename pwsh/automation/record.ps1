#Requires -Version 7.0

<#
.SYNOPSIS
Records installed PowerShell modules into a list file.

.DESCRIPTION
Writes one installed PowerShellGet module name per line to Destination.

.PARAMETER Destination
File to write the installed module names to.

.EXAMPLE
record.ps1 -Destination modules.txt
#>
param(
    [Parameter(Mandatory)]
    [string]$Destination
)

Get-InstalledModule | Select-Object -ExpandProperty Name > $Destination
