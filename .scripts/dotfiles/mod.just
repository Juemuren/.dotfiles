set default-list := true

prune *args:
    python '{{ source_directory() }}/prune.py' '{{ justfile_directory() }}' {{ args }}

filter:
    python '{{ source_directory() }}/filter.py'
