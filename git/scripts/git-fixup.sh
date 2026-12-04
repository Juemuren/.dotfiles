#!/usr/bin/env sh

set -euo pipefail

if git diff --cached --quiet; then
    echo "No staged changes."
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
