#!/bin/sh
# Bootstrap a Linux machine with Homebrew, Git, and mise.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Download and run the Homebrew installer, then install mise with Homebrew.
Requires curl, bash, and git.

Environment:
    BREW_ROOT    Homebrew installation directory (default: /home/linuxbrew/.linuxbrew)

Options:
    -h, --help    Show this help

Examples:
    curl -fsSL https://raw.githubusercontent.com/Juemuren/.dotfiles/master/seed.sh | bash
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

installer=$(curl -fsSL https://raw.githubusercontent.com/Juemuren/.dotfiles/master/brew/automation/install.sh)
bash -c "$installer"
"${BREW_ROOT:-/home/linuxbrew/.linuxbrew}/bin/brew" install mise
