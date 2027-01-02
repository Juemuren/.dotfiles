#!/bin/sh
# Replace text in selected files interactively with sd through fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Search with ripgrep and replace matches in selected files with sd via fzf.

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

SEARCH="[ -n {q:1} ] && rg --files-with-matches {q:1} || true"
REPLACE="[ -n {+} ] && sd {q:1} {q:2} {+}"
PREVIEW="[ -n {+} ] && sd --preview {q:1} {q:2} {+}"

fzf --disabled --ansi --multi \
    --bind "start:reload:$SEARCH" \
    --bind "change:reload:$SEARCH" \
    --bind "enter:execute:$REPLACE" \
    --bind "enter:+reload:$SEARCH" \
    --preview "$PREVIEW"
