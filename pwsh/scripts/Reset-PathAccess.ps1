#Requires -Version 7.0

<#
.SYNOPSIS
Takes ownership and optionally preserves existing permissions.

.DESCRIPTION
Run in an elevated PowerShell 7 session on Windows for inaccessible paths.
Use only where the parent's permissions are appropriate. Skips reparse points.
No files are deleted.

.PARAMETER Path
Literal path to the file or directory to repair.

.PARAMETER Recurse
Apply the same operation to all files and subdirectories under the target.
Reparse points are skipped. Without this switch, only the target is processed.

.PARAMETER OwnerOnly
Change only the owner. By default, explicit permissions are replaced with
inherited permissions. Recursion still requires directory listing access.

.EXAMPLE
Reset-PathAccess.ps1 . -OwnerOnly

.EXAMPLE
Reset-PathAccess.ps1 .\.tmp\mise-merge-state\history -Recurse -WhatIf

.EXAMPLE
Reset-PathAccess.ps1 .\.tmp\mise-merge-state\history -Recurse
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory, Position = 0)]
    [Alias('LiteralPath')]
    [string]$Path,

    [switch]$Recurse,

    [switch]$OwnerOnly
)

$ErrorActionPreference = 'Stop'
$target = Get-Item -LiteralPath $Path -Force
if ($target.PSProvider.Name -ne 'FileSystem' -or ($target.PSIsContainer -and !$target.Parent)) {
    throw 'Specify a file or directory below a filesystem root.'
}

$action = 'Take ownership'
if (!$OwnerOnly) {
    $action += ' and replace explicit permissions with inherited permissions'
}
if ($Recurse) {
    $action += ' recursively'
}
if (!$PSCmdlet.ShouldProcess($target.FullName, $action)) {
    return
}

# Repair each directory before listing its potentially inaccessible children.
$owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$pending = [System.Collections.Generic.Stack[System.IO.FileSystemInfo]]::new()
$pending.Push($target)
while ($pending.Count) {
    $item = $pending.Pop()
    $name = $item.FullName
    if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
        Write-Warning "Skipping reparse point: $name"
        continue
    }

    try {
        $currentOwner = (Get-Acl -LiteralPath $name).GetOwner([System.Security.Principal.SecurityIdentifier])
    }
    catch [System.UnauthorizedAccessException] {
        $currentOwner = $null
    }
    if ($owner -ne $currentOwner) {
        # Take ownership before asking icacls to read or reset a protected DACL.
        & "$env:SystemRoot\System32\takeown.exe" /F $name
        if ($LASTEXITCODE -ne 0) {
            throw "takeown.exe failed for '$name' (exit code $LASTEXITCODE). Check elevation and SeTakeOwnershipPrivilege."
        }
    }
    if (!$OwnerOnly) {
        & "$env:SystemRoot\System32\icacls.exe" $name /reset /L /Q
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to reset permissions on '$name'."
        }
    }

    if ($Recurse -and $item -is [System.IO.DirectoryInfo]) {
        foreach ($child in $item.EnumerateFileSystemInfos()) {
            $pending.Push($child)
        }
    }
}
