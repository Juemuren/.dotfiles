#Requires -Version 7.0

<#
.SYNOPSIS
Persists the Scoop paths as user environment variables.

.DESCRIPTION
Writes SCOOP_HOME and SCOOP_ROOT derived from the installed Scoop location to
user-level environment variables.

.EXAMPLE
configure-machine-env.ps1
#>
$ErrorActionPreference = 'Stop'

$SCOOP_HOME = Resolve-Path $(scoop prefix scoop)
[System.Environment]::SetEnvironmentVariable(
    'SCOOP_HOME',
    "$SCOOP_HOME",
    [System.EnvironmentVariableTarget]::User
)

$SCOOP_ROOT = Resolve-Path "$(scoop prefix scoop)\..\..\.."
[System.Environment]::SetEnvironmentVariable(
    'SCOOP_ROOT',
    "$SCOOP_ROOT",
    [System.EnvironmentVariableTarget]::User
)
