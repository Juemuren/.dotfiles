#!/bin/sh
# Preview and open files with bat through fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Select a file with fzf, preview it with bat, and open it on Enter.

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

PREVIEW="bat --color=always --style=full {}"

fzf \
    --bind "enter:become:$PREVIEW" \
    --preview "$PREVIEW" \
    --preview-window 'wrap,up,80%'
