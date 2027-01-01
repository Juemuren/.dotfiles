set default-list := true
set shell := ["pwsh", "-NoProfile", "-Command"]

lint:
    Set-Location -LiteralPath '{{ justfile_directory() }}' && \
    git ls-files --cached --others --exclude-standard -- '*.ps1' '*.psm1' '*.psd1' | Run-Lint.ps1

fmt:
    Set-Location -LiteralPath '{{ justfile_directory() }}' && \
    git ls-files --cached --others --exclude-standard -- '*.ps1' '*.psm1' '*.psd1' | Run-Format.ps1
