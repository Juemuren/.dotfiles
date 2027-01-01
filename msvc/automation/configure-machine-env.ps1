#Requires -Version 7.0

<#
.SYNOPSIS
Persists the Visual Studio installation root as the user VS_ROOT variable.

.DESCRIPTION
Locates the latest Visual Studio installation with vswhere and writes its
installation path to the user-level VS_ROOT environment variable.

.EXAMPLE
configure-machine-env.ps1
#>
$ErrorActionPreference = 'Stop'

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$VS_ROOT = & $vswhere -latest -products '*' -property installationPath
if (-not $VS_ROOT) {
    throw 'No Visual Studio installation found.'
}
[System.Environment]::SetEnvironmentVariable(
    'VS_ROOT',
    "$VS_ROOT",
    [System.EnvironmentVariableTarget]::User
)
