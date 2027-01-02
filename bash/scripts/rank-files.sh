#!/bin/sh
# Rank the largest files by line count or byte size in a directory.

set -eu

number=${RANK_FILES_NUMBER:-10}
directory=.
extensions=
metric=lines

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] [DIRECTORY]

Rank the largest files by line count or byte size.

Arguments:
    DIRECTORY             Directory to search (default: $directory)

Options:
    -e, --ext EXT         File extension, comma-separated
    -m, --metric METRIC   Sort metric: lines or bytes (default: $metric)
    -n, --number N        Number of results (default: $number)
    -h, --help            Show this help

Examples:
    $program
    $program src
    $program -e ts,tsx src
    $program -m bytes -n 20 .
    $program --metric lines --ext md --number 5 docs
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        -e | --ext)
            [ "$#" -ge 2 ] || {
                echo "Missing extension" >&2; exit 1
            }
            extensions=$2
            shift 2
            ;;
        -n | --number)
            [ "$#" -ge 2 ] || {
                echo "Missing number" >&2; exit 1
            }
            number=$2
            shift 2
            ;;
        -m | --metric)
            [ "$#" -ge 2 ] || {
                echo "Missing metric" >&2; exit 1
            }
            metric=$2
            shift 2
            ;;
        -h | --help)
            usage
            exit 0
            ;;
        -*)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
        *)
            directory=$1
            shift
            ;;
    esac
done

case "$number" in
    '' | *[!0-9]* | 0)
        echo "Invalid number: $number" >&2
        exit 1
        ;;
esac

case "$metric" in
    lines) wc_option=-l ;;
    bytes) wc_option=-c ;;
    *)
        echo "Invalid metric: $metric" >&2
        exit 1
        ;;
esac

set -- . "$directory" --type f

old_ifs=$IFS
IFS=,
for ext in $extensions; do
    [ -n "$ext" ] && set -- "$@" -e "$ext"
done
IFS=$old_ifs

# `wc --total=never` is a GNU extension; drop every total line that
# portable wc prints for each batch of multiple files.
fd "$@" -X wc "$wc_option" |
    sed '/^ *[0-9][0-9]*[[:space:]][[:space:]]*total$/d' |
    sort -nr |
    head -n "$number"
