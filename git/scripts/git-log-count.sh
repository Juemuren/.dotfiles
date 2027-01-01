#!/bin/sh
# Count commits reachable from HEAD.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Print the number of commits in the current branch history.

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

git log --oneline | wc -l
