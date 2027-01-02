#!/bin/sh
# Pick a JSON entry with fzf, indexed by value or by path.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program MODE [OPTIONS] FILE

Browse a JSON file with fzf and print the part the mode is looking for.

Modes:
    value         Index by value: list scalar values
    path          Index by path: list all paths

Arguments:
    FILE          JSON file to inspect

Options:
    -h, --help    Show this help

Output:
    value         The dot notation path of the selected entry
    path          The value at the selected entry

Examples:
    $program value data.json
    $program path data.json
EOF
}

case "${1:-}" in
    '' | -h | --help)
        usage
        exit 0
        ;;
esac

mode=$1
shift

scalars=false
column=1
# The fzf placeholders are substituted as is, so use the shell-quoted columns.
show="printf '%s' {r4} | jq ."
case "$mode" in
    value)
        scalars=true
        column=2
        show="printf '%s\n' {r3}"
        ;;
    path) ;;
    *)
        echo "Unknown mode: $mode" >&2
        usage >&2
        exit 1
        ;;
esac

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

# Each line is the dot notation path of an entry, the JSON value at that path,
# and the shell-quoted forms of both, tab-separated.
# shellcheck disable=SC2016
JQ_GET_ENTRIES='
    def segment:
        if type == "number" then "[\(.)]"
        elif test("^[A-Za-z_][A-Za-z0-9_]*$") then ".\(.)"
        else "[\(tojson)]"
        end;
    def dotpath:
        map(segment) | join("") | ltrimstr(".")
        | if . == "" then "." else . end;

    (if $scalars then paths(scalars) else paths end) as $p
        | (getpath($p) | tojson) as $value
        | ($p | dotpath) as $path
        | [$path, $value, ($path | @sh), ($value | @sh)]
        | join("\t")
'

# jq on Windows writes CRLF line endings, which would end up in the last field.
jq -r --argjson scalars "$scalars" "$JQ_GET_ENTRIES" "$file" |
    tr -d '\r' |
    fzf --with-shell 'sh -c' \
        --delimiter '\t' \
        --with-nth "$column" \
        --bind "enter:become:$show" \
        --preview "$show" \
        --preview-window wrap
