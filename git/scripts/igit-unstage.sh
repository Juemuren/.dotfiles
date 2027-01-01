#!/bin/sh
# Unstage staged files interactively with fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

List staged files with fzf and unstage the selected file on Enter.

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

FILES="git diff --cached --name-only"
DIFF="git diff --cached --color=always -- {}"
UNSTAGE="git restore --staged -- {}"

fzf \
    --preview "$DIFF" \
    --header 'Enter: unstage' \
    --bind "start:reload:$FILES" \
    --bind "enter:execute($UNSTAGE)+reload($FILES)"
