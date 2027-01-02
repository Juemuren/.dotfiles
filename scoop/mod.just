set default-list := true
set shell := ["pwsh", "-NoProfile", "-Command"]

[script("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File")]
install:
    & '{{ source_directory() }}/automation/install.ps1'

configure-machine-env:
    & '{{ source_directory() }}/automation/configure-machine-env.ps1'

record:
    & '{{ source_directory() }}/automation/record/index.ps1' -Destination '{{ source_directory() }}'

restore: configure-machine-env
    & '{{ source_directory() }}/automation/restore/index.ps1' -Source '{{ source_directory() }}'

# 输出本地自维护 bucket 的路径
bucket-dir:
    Join-Path (scoop config root_path) 'buckets/local'

# 列出本地自维护 bucket 的所有 manifest
bucket-manifests:
    Get-ChildItem -LiteralPath (Join-Path (scoop config root_path) 'buckets/local/bucket') -Filter *.json -File | Sort-Object BaseName | ForEach-Object BaseName

# 在本地自维护 bucket 中执行 git 命令
bucket *args:
    git -C (Join-Path (scoop config root_path) 'buckets/local') {{args}}
