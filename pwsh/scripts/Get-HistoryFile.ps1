#Requires -Version 7.0
#Requires -Modules PSReadLine

<#
.SYNOPSIS
Reads the history file configured in PSReadLine for the current session.

.DESCRIPTION
Outputs the contents of the history file path configured in PSReadLine.

.EXAMPLE
Get-HistoryFile.ps1
#>
[CmdletBinding()]
param()

Get-Content -LiteralPath (Get-PSReadLineOption).HistorySavePath -ErrorAction Stop
