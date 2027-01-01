#!/bin/sh
# Create a fixup commit for a selected commit and autosquash it interactively.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS]

Select a commit with fzf, create a fixup commit for staged changes, and autosquash it with an interactive rebase.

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

if git diff --cached --quiet; then
    echo "No staged changes." >&2
    exit 1
fi

commit=$(
    git log --no-merges --format='%h %s' |
        fzf --no-multi --accept-nth=1 \
            --prompt='Fixup> ' \
            --preview='git show --color=always {1}' \
            --preview-window='right:60%'
) || exit 0

[ -n "$commit" ] || exit 0

if ! git cat-file -p "$commit" | sed '/^$/,$d' | grep '^parent '; then
    set -- --root
elif git rev-parse --verify "${commit}^" > /dev/null 2>&1; then
    set -- "${commit}^"
else
    echo "Cannot access parent commit. Repository may be shallow." >&2
    exit 1
fi

git commit --fixup="$commit"
GIT_SEQUENCE_EDITOR=true \
    git rebase -i --autosquash "$@"
