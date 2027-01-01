#!/bin/sh
# Select and run an npm script from package.json through fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

List npm scripts from package.json with fzf and run the selected one.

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

SCRIPTS='.scripts // {} | to_entries[] | .key + "\t" + .value + "\u0000"'

PREVIEW="printf '%s\n' {2..} | bat --color=always --style=plain --language=sh --paging=never"

jq -j "$SCRIPTS" package.json |
    fzf --read0 \
        --delimiter '\t' \
        --with-nth 1 \
        --no-multi \
        --exit-0 \
        --with-shell 'sh -c' \
        --prompt 'npm run > ' \
        --header 'Enter: run | Esc: cancel' \
        --preview "$PREVIEW" \
        --preview-window wrap \
        --bind 'enter:become(npm run -- {1})'
