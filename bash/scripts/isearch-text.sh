#!/bin/sh
# Search interactively with ripgrep through fzf and preview with bat.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Search the working directory interactively with ripgrep via fzf.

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

SEARCH="rg --column --color=always --smart-case {q} || true"
PREVIEW="bat --style=numbers --color=always --highlight-line {2} {1}"

fzf --disabled --ansi \
    --delimiter : \
    --with-nth 4 \
    --bind "start:reload:$SEARCH" \
    --bind "change:reload:$SEARCH" \
    --bind "enter:become:$SEARCH" \
    --bind "focus:transform-preview-label:echo {r1}" \
    --preview "$PREVIEW" \
    --preview-window '+{2}/2'
