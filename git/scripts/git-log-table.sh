#!/bin/sh
# Show one-line commit history truncated to the terminal width.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Print recent commits with subject and date fitted to the terminal width.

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

cols=$(tput cols)
width=$((cols - 12))

git log --format="%<($width,trunc)%s %cd" --date=short
