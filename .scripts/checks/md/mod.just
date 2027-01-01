set default-list := true

lint:
    cd "{{ justfile_directory() }}" && \
    rumdl check .

fmt:
    cd "{{ justfile_directory() }}" && \
    rumdl fmt .
