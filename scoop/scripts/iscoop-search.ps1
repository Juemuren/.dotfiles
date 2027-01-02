#Requires -Version 7.0

<#
.SYNOPSIS
交互式搜索指定 Scoop bucket 的 manifest 并输出所选 manifest 的 JSON。

.DESCRIPTION
需要该 bucket 已经添加到本地，并且需要 fzf。
在 fzf 中按名称搜索 manifest，预览窗格显示 scoop info 的结果，回车输出所选 manifest 的 JSON，Esc 取消。

.PARAMETER BucketName
要搜索的已添加的 Scoop bucket 名称。

.EXAMPLE
iscoop-search.ps1 local
搜索 local bucket 的 manifest，回车输出所选 manifest 的 JSON。
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$BucketName
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$manifestDirectory = Join-Path (scoop config root_path) "buckets/$BucketName/bucket"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
if (-not (Test-Path -LiteralPath $manifestDirectory -PathType Container)) {
    throw "Scoop bucket '$BucketName' is not added."
}

$manifests = @(
    Get-ChildItem -LiteralPath $manifestDirectory -Filter *.json -File
    | Sort-Object BaseName
    | Select-Object -ExpandProperty BaseName
)
if ($manifests.Count -eq 0) {
    throw "Scoop bucket '$BucketName' has no manifests."
}

$selection = @(
    $manifests | fzf `
        --ansi `
        --height=60% `
        --layout=reverse `
        --prompt='manifest> ' `
        --header='Enter: output JSON | Esc: cancel' `
        --with-shell='pwsh -NoLogo -NoProfile -Command' `
        --preview="scoop info $BucketName/{}" `
        --preview-window='right,50%,wrap'
)
$fzfNoMatchExitCode = 1
$fzfCancelledExitCode = 130
if ($LASTEXITCODE -in $fzfNoMatchExitCode, $fzfCancelledExitCode) {
    exit 0
}
if ($LASTEXITCODE -ne 0) {
    throw "fzf failed with exit code $LASTEXITCODE."
}

foreach ($manifest in $selection) {
    scoop cat "$BucketName/$manifest"
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
