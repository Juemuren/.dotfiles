#Requires -Version 5.1

<#
.SYNOPSIS
Install Scoop for the current user; leave an existing installation in place.

.DESCRIPTION
Runs the Scoop installer when Scoop is not already available, installing to
ScoopDir. Defaults to SCOOP_ROOT when set, otherwise ~/scoop.

.PARAMETER ScoopDir
Installation directory.
Defaults to ~/scoop.
if set SCOOP_ROOT, defaults to SCOOP_ROOT.

.EXAMPLE
install.ps1 -ScoopDir D:\Scoop
#>
param(
    [string]$ScoopDir = $(
        if ($env:SCOOP_ROOT) {
            $env:SCOOP_ROOT
        }
        else {
            Join-Path $env:USERPROFILE 'scoop'
        }
    )
)

$ErrorActionPreference = 'Stop'

if (Get-Command scoop -ErrorAction SilentlyContinue) {
    Write-Output 'Scoop is already installed.'
    return
}

$installer = Invoke-RestMethod https://get.scoop.sh
& ([scriptblock]::Create($installer)) -ScoopDir $ScoopDir
