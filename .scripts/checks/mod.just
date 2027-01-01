set default-list := true

mod docs 'docs'
mod configs 'configs'
mod md 'md'
mod pwsh 'pwsh'
mod sh 'sh'
mod py 'py'

fmt: sh::fmt pwsh::fmt py::fmt md::fmt
    cd "{{ justfile_directory() }}" && dprint fmt

lint: sh::lint pwsh::lint py::lint md::lint
