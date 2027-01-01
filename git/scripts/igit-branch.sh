#!/bin/sh
# Switch or delete local branches interactively with fzf.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

List local branches with fzf; Enter switches, Ctrl-D deletes.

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

BRANCHES='git branch --format="%(refname:short)"'
LOG="git log --oneline --decorate --color=always -20 {}"

fzf \
    --preview "$LOG" \
    --header 'Enter: switch | Ctrl-D: delete' \
    --bind "start:reload($BRANCHES)" \
    --bind 'enter:become(git switch {})' \
    --bind "ctrl-d:execute(git branch -d {})+reload($BRANCHES)"
