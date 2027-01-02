#Requires -Version 7.0

<#
.SYNOPSIS
Makes the portable Idris 2 toolchain relocatable after mise extracts it.

.DESCRIPTION
The portable-idris2 Windows archive bakes the build machine's Chez Scheme path
into idris2/bin/idris2 and idris2/bin/idris2.cmd, so the extracted toolchain
fails with a missing path error. This hook rewrites both launchers to use the
Chez Scheme bundled under chez/bin/ta6nt, exports IDRIS2_PREFIX so the compiler
finds the bundled libraries, and adds a scheme wrapper next to idris2 so a
single bin_path exposes both executables.

.EXAMPLE
idris2.ps1
#>
$ErrorActionPreference = 'Stop'

$installPath = $env:MISE_TOOL_INSTALL_PATH
if (-not $installPath) {
    throw 'MISE_TOOL_INSTALL_PATH is not set.'
}

$idrisBin = Join-Path $installPath 'idris2/bin'
$chezBin = Join-Path $installPath 'chez/bin/ta6nt'
$scheme = Join-Path $chezBin 'scheme.exe'
if (-not (Test-Path -LiteralPath $scheme)) {
    throw "Bundled Chez Scheme not found at '$scheme'."
}
if (-not (Test-Path -LiteralPath (Join-Path $idrisBin 'idris2_app/idris2.so'))) {
    throw "Idris 2 compiler artifacts not found in '$idrisBin'."
}

$utf8 = [Text.UTF8Encoding]::new($false)

# Launcher for cmd.exe and PowerShell (CRLF).
$cmdLauncher = @(
    '@echo off'
    'set "APPDIR=%~dp0"'
    'set "PATH=%APPDIR%idris2_app;%APPDIR%..\..\chez\bin\ta6nt;%PATH%"'
    'set "IDRIS2_INC_SRC=%APPDIR%idris2_app"'
    'set "IDRIS2_PREFIX=%APPDIR%.."'
    'set "CHEZ=scheme"'
    'set "SCHEME=scheme"'
    'scheme.exe --program "%APPDIR%idris2_app\idris2.so" %*'
    ''
) -join "`r`n"
[IO.File]::WriteAllText((Join-Path $idrisBin 'idris2.cmd'), $cmdLauncher, $utf8)

# Launcher for MSYS2 and Git Bash (LF).
$shLauncher = @'
#!/bin/sh
set -e

DIR=$(dirname "$(readlink -f -- "$0" || cygpath -a -- "$0")")

PATH="$DIR/../../chez/bin/ta6nt:$DIR/idris2_app:$PATH"
export IDRIS2_INC_SRC="$(cygpath -m "$DIR/idris2_app")"
export IDRIS2_PREFIX="$(cygpath -m "$DIR/..")"
export CHEZ=scheme
export SCHEME=scheme

exec scheme.exe --program "$(cygpath -m "$DIR/idris2_app/idris2.so")" "$@"
'@
[IO.File]::WriteAllText((Join-Path $idrisBin 'idris2'), "$($shLauncher -replace "`r`n", "`n")`n", $utf8)

# Expose the bundled Chez Scheme as `scheme` on the same PATH entry as idris2.
$schemeCmd = @(
    '@echo off'
    '"%~dp0..\..\chez\bin\ta6nt\scheme.exe" %*'
    ''
) -join "`r`n"
[IO.File]::WriteAllText((Join-Path $idrisBin 'scheme.cmd'), $schemeCmd, $utf8)

$schemeSh = @'
#!/bin/sh
DIR=$(dirname "$(readlink -f -- "$0" || cygpath -a -- "$0")")
exec "$DIR/../../chez/bin/ta6nt/scheme.exe" "$@"
'@
[IO.File]::WriteAllText((Join-Path $idrisBin 'scheme'), "$($schemeSh -replace "`r`n", "`n")`n", $utf8)
