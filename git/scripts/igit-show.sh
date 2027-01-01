#!/bin/sh
# Browse commits with fzf and open the selected commit in difftool.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

List commits with fzf; Enter opens difftool, Ctrl-P prints the hash.

Options:
    -h, --help    Show this help

Examples:
    $program
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h | --help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

COMMITS="git show --color=always {1}"
DIFFTOOL='git difftool "{r1}^!"'

git log --oneline --decorate --color=always |
    fzf --ansi \
        --preview "$COMMITS" \
        --header 'Enter: diff tool | Ctrl-P: print hash' \
        --bind "enter:become:$DIFFTOOL" \
        --bind "ctrl-p:become:echo {r1}"
