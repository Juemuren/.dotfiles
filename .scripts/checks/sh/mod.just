set script-interpreter := ["sh", "-eu"]
set default-list := true

lint:
    cd "{{ justfile_directory() }}" && \
    git ls-files -z --cached --others --exclude-standard -- '*.sh' '*.bash' '*.zsh' | xargs -0 -r shellcheck -x

fmt:
    cd "{{ justfile_directory() }}" && \
    shfmt --write .
