#Requires -Version 7.0

<#
.SYNOPSIS
Persists HOME and ~/.local/bin on the user PATH for Windows sessions.

.DESCRIPTION
Writes the current HOME value and appends ~/.local/bin to the user-level PATH
when it is not already present.

.EXAMPLE
set-env.ps1
#>
[System.Environment]::SetEnvironmentVariable(
    'HOME',
    "$HOME",
    [System.EnvironmentVariableTarget]::User
)

$dir = Join-Path $HOME '.local/bin'
$entries = @(
    [System.Environment]::GetEnvironmentVariable(
        'PATH',
        [System.EnvironmentVariableTarget]::User
    ) -split [IO.Path]::PathSeparator
) | Where-Object { $_ }
if ($dir -notin $entries) {
    $PATH = (@($entries) + $dir) -join [IO.Path]::PathSeparator
    [System.Environment]::SetEnvironmentVariable(
        'PATH',
        $PATH,
        [System.EnvironmentVariableTarget]::User
    )
}
