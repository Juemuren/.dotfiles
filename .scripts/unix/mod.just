set default-list := true

bootstrap: restore-bootstrap

restore-bootstrap:
    python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        restore \
        --selected "${RESTORE_MODULES-}" \
        --modules-file '{{ source_directory() }}/modules.json' \
        --bootstrap

restore-selected $MODULES="":
    python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        restore \
        --selected "$MODULES" \
        --modules-file '{{ source_directory() }}/modules.json'

record-selected $MODULES="":
    python '{{ justfile_directory() }}/.scripts/helper/run-selected.py' \
        record \
        --selected "$MODULES" \
        --modules-file '{{ source_directory() }}/modules.json'
