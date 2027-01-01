#!/bin/sh
# Record installed Homebrew formulas and casks into a package directory.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] PACKAGES_DIR

Write formulas.txt and casks.txt into PACKAGES_DIR.

Arguments:
    PACKAGES_DIR    Directory to write the package lists to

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

brew list --formula --installed-on-request > "$PACKAGES_DIR/formulas.txt"
# brew 暂时不支持 --cask --installed-on-request
brew list --cask > "$PACKAGES_DIR/casks.txt"
