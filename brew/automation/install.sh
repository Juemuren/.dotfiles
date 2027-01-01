#!/bin/sh
# Install Homebrew for the current environment.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Install Homebrew, reusing an existing installation.

Environment:
    BREW_ROOT    Homebrew installation directory (default: /home/linuxbrew/.linuxbrew)

Options:
    -h, --help    Show this help

Examples:
    $program
    BREW_ROOT=/opt/brew $program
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

if [ -x "${BREW_ROOT:-/home/linuxbrew/.linuxbrew}/bin/brew" ]; then
    exit 0
fi

installer=$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)
if [ -n "${BREW_ROOT:-}" ]; then
    NONINTERACTIVE=1 bash -c "$installer" -- --path "$BREW_ROOT"
else
    NONINTERACTIVE=1 bash -c "$installer"
fi
