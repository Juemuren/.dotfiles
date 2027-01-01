#Requires -Version 7.0

<#
.SYNOPSIS
Splits the current Windows Terminal pane in the current directory.

.DESCRIPTION
Splits the active pane of the current Windows Terminal window using the
current working directory.

.EXAMPLE
wt-split-pane.ps1
#>
wt -w 0 split-pane -d .
exit $LASTEXITCODE
