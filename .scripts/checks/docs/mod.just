set default-list := true

update:
    python ./update.py "{{ justfile_directory() }}"
