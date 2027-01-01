set default-list := true

[windows]
set shell := ["pwsh", "-NoProfile", "-Command"]

record os=os():
    python '{{ source_directory() }}/automation/record.py' '{{ source_directory() }}/{{ os }}/packages.txt'

restore os=os():
    python '{{ source_directory() }}/automation/restore.py' '{{ source_directory() }}/{{ os }}/packages.txt'
