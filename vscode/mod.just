set default-list := true

generate-path-mappings:
    python '{{ source_directory() }}/automation/generate-path-mappings.py' '{{ source_directory() }}/profiles' '{{ source_directory() }}/mise.local.toml'

record profile="all":
    python '{{ source_directory() }}/automation/record.py' '{{ source_directory() }}/profiles' '{{ profile }}'

restore profile="all":
    python '{{ source_directory() }}/automation/restore.py' '{{ source_directory() }}/profiles' '{{ profile }}'
