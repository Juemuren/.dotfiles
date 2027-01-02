#!/bin/sh
# Create a fixup commit for a given or selected commit and autosquash it.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] [COMMIT]

Create a fixup commit for staged changes targeting COMMIT, then autosquash it with an interactive rebase. When COMMIT is omitted, select it with fzf.

Arguments:
    COMMIT    Target commit; selected with fzf when omitted

Options:
    -h, --help    Show this help

Examples:
    $program
    $program HEAD~2
EOF
}

commit=''

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h | --help)
            usage
            exit 0
            ;;
        -*)
            echo "Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
        *)
            if [ -n "$commit" ]; then
                echo "Unexpected argument: $1" >&2
                usage >&2
                exit 1
            fi
            commit=$1
            ;;
    esac
    shift
done

if git diff --cached --quiet; then
    echo "No staged changes." >&2
    exit 1
fi

if [ -z "$commit" ]; then
    commit=$(
        git log --no-merges --format='%h %s' |
            fzf --no-multi --accept-nth=1 \
                --prompt='Fixup> ' \
                --preview='git show --color=always {1}' \
                --preview-window='right:60%'
    ) || exit 0

    [ -n "$commit" ] || exit 0
fi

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
