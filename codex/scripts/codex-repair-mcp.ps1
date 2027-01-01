#Requires -Version 7.0

<#
.SYNOPSIS
Refresh Codex desktop paths for node_repl, cua_repl and notify after a Store update.

.DESCRIPTION
Updates outdated OpenAI.Codex package paths in the Codex config and plugin
files after a Store update, creating a timestamped backup before each change.

.EXAMPLE
.\codex-repair-mcp.ps1 -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param()

$ErrorActionPreference = 'Stop'
$package = Get-AppxPackage -Name OpenAI.Codex
if (!$package) { throw 'Codex desktop is not installed for this user.' }

$bin = Join-Path $package.InstallLocation 'app/resources/cua_node/bin'
foreach ($exe in 'node_repl.exe', 'node.exe') {
    Get-Item -LiteralPath (Join-Path $bin $exe) | Out-Null
}

$root = $env:CODEX_HOME ?? "$HOME/.codex"
$plugin = Join-Path $root 'plugins/cache/openai-bundled/unified-computer-use'
$files = @(
    Get-Item -LiteralPath (Join-Path $root 'config.toml')
    if (Test-Path -LiteralPath $plugin) {
        Get-ChildItem -Path "$plugin/*/.mcp.json" -File -Force
    }
)

# Match the package directory in both literal and escaped Windows paths.
$pattern = 'OpenAI\.Codex_\d+(?:\.\d+){3}_\w+?__2p2nqsd0c76g0(?=\\+app\\+resources\\+)'
$changes = 0
foreach ($file in $files) {
    $path = $file.FullName
    $original = [IO.File]::ReadAllText($path)
    $updated = $original -replace $pattern, $package.PackageFullName
    if ($updated -ceq $original) { continue }

    $changes++
    if ($PSCmdlet.ShouldProcess($path, "Update paths to $($package.PackageFullName)")) {
        $backup = "$path.$(Get-Date -Format yyyyMMdd-HHmmssfff).bak"
        [IO.File]::Copy($path, $backup)
        [IO.File]::WriteAllText($path, $updated)
        Write-Output "Updated $path (backup: $backup)"
    }
}
if (!$changes) { Write-Output 'No outdated Codex package paths found.' }
