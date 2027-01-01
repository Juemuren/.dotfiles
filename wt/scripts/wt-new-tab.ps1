#Requires -Version 7.0

<#
.SYNOPSIS
Opens a new Windows Terminal tab in the current directory.

.DESCRIPTION
Starts a new tab in the current Windows Terminal window using the current
working directory.

.EXAMPLE
wt-new-tab.ps1
#>
wt -w 0 new-tab -d .
exit $LASTEXITCODE
