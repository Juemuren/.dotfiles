set default-list := true

prune *args:
    python '{{ source_directory() }}/prune.py' '{{ justfile_directory() }}' {{ args }}

preview viewer="delta":
    python '{{ source_directory() }}/preview.py' '{{ justfile_directory() }}' --viewer '{{ viewer }}'
