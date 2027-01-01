set default-list := true
set shell := ["pwsh", "-NoProfile", "-Command"]

bootstrap: set-env restore-bootstrap

set-env:
    & '{{ source_directory() }}/env.ps1'

restore-bootstrap:
    & python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        restore \
        --selected ([string]$env:RESTORE_MODULES) \
        --modules-file '{{ source_directory() }}/modules.json' \
        --bootstrap

restore-selected $MODULES="":
    & python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        restore \
        --selected ([string]$env:MODULES) \
        --modules-file '{{ source_directory() }}/modules.json'

record-selected $MODULES="":
    & python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        record \
        --selected ([string]$env:MODULES) \
        --modules-file '{{ source_directory() }}/modules.json'

undeploy:
    & '{{ source_directory() }}/undeploy.ps1' '{{ justfile_directory() }}'
