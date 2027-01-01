#!/bin/sh
# Remove empty directories under the current directory after confirmation.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Find empty directories under the current directory, confirm, and delete them.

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

echo "The following empty directories will be deleted:"
echo

find . -depth -type d -empty -print

echo
printf "Are you sure you want to delete these directories? [y/N] "
IFS= read -r answer

case "$answer" in
    y | Y | yes | YES | Yes)
        find . -depth -type d -empty -delete
        echo "Done. Empty directories have been deleted."
        ;;
    *)
        echo "Cancelled. No directories were deleted."
        exit 0
        ;;
esac
