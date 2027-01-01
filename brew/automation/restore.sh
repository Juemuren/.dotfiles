#!/bin/sh
# Restore Homebrew formulas and casks listed in a package directory.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] PACKAGES_DIR

Install formulas from formulas.txt and casks from casks.txt in PACKAGES_DIR.

Arguments:
    PACKAGES_DIR    Directory containing the package lists

Options:
    -h, --help      Show this help

Examples:
    $program "$(dirname "$0")/../linux"
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h | --help)
            usage
            exit 0
            ;;
        -*)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
        *)
            break
            ;;
    esac
done

if [ "$#" -ne 1 ]; then
    echo "Expected exactly one package directory." >&2
    usage >&2
    exit 1
fi

PACKAGES_DIR=$1

xargs brew install --formula < "$PACKAGES_DIR/formulas.txt"
xargs brew install --cask < "$PACKAGES_DIR/casks.txt"
