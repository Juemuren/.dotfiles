#!/bin/sh
# Browse JSON paths with fzf and preview the selected value.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] FILE

Browse the paths of a JSON file with fzf and preview the selected value.

Arguments:
    FILE          JSON file to inspect

Options:
    -h, --help    Show this help

Examples:
    $program data.json
EOF
}

case "${1:-}" in
    -h | --help)
        usage
        exit 0
        ;;
esac

if [ "$#" -ne 1 ]; then
    echo "Expected exactly one JSON file." >&2
    usage >&2
    exit 1
fi

file=$1

JQ_GET_PATHS='paths | tojson'

PREVIEW="echo {r} && jq -C getpath({}) $file"

jq -r "$JQ_GET_PATHS" "$file" |
    fzf \
        --bind "enter:become:$PREVIEW" \
        --preview "$PREVIEW" \
        --preview-window wrap
