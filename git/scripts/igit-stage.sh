#!/bin/sh
# Stage modified files interactively with fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

List unstaged files with fzf and stage the selected file on Enter.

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

FILES="git diff --name-only"
DIFF="git diff --color=always -- {}"
STAGE="git add -- {}"

fzf \
    --preview "$DIFF" \
    --header 'Enter: stage' \
    --bind "start:reload:$FILES" \
    --bind "enter:execute($STAGE)+reload($FILES)"
