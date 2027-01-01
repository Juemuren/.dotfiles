#!/bin/sh
# Browse JSON values with fzf and preview the selected value as Markdown.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] FILE

Browse the paths and values of a JSON file with fzf and bat.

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

# shellcheck disable=SC2016
JQ_GET_CONTENTS='
    paths(scalars) as $p
        | ($p | join("/") | tojson)
        + "\t"
        + (getpath($p) | tojson)
'

FORMAT="printf '%s\n\n' '# Path' {r1} '# Content' {r2}"
RENDER='bat --color=always --style=plain --language=markdown'

jq -r "$JQ_GET_CONTENTS" "$file" |
    fzf --with-shell 'sh -c' \
        --delimiter '\t' \
        --with-nth 2 \
        --bind "enter:become:$FORMAT | $RENDER --paging=never" \
        --preview "$FORMAT | $RENDER" \
        --preview-window wrap
