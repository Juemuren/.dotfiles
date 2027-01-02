#!/bin/sh
# Browse subdirectories with fzf and preview their tree with eza.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] [DIRECTORY]

List subdirectories of DIRECTORY with fzf, preview their tree with eza, and
press Enter to print the selected tree or Ctrl-O to print the selected
directory path.

Arguments:
    DIRECTORY            Directory to browse (default: .)

Options:
    -L, --level N        Limit the depth of the directory list and tree
    -a, --all            Include hidden directories
    -h, --help           Show this help

Examples:
    $program
    $program src
    $program -L 2
    $program -a -L 3 .
    cd "\$($program src)"
EOF
}

directory=.
level=
show_all=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h | --help)
            usage
            exit 0
            ;;
        -L | --level)
            [ "$#" -ge 2 ] || {
                echo "Missing level: $1" >&2
                exit 1
            }
            level=$2
            shift 2
            ;;
        -a | --all)
            show_all=1
            shift
            ;;
        -*)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
        *)
            directory=$1
            shift
            ;;
    esac
done

if [ -n "$level" ]; then
    case "$level" in
        '' | *[!0-9]* | 0)
            echo "Invalid level: $level" >&2
            exit 1
            ;;
    esac
fi

[ -d "$directory" ] || {
    echo "Not a directory: $directory" >&2
    exit 1
}

root=$(CDPATH='' cd -- "$directory" && pwd)
CDPATH='' cd -- "$root"
IEZA_TREE_ROOT=$root
export IEZA_TREE_ROOT

set -- --type d --color=never --format '{}'
if [ "$show_all" -eq 1 ]; then
    set -- "$@" --hidden
fi
if [ -n "$level" ]; then
    set -- "$@" --max-depth "$level"
fi

all_arg=
if [ "$show_all" -eq 1 ]; then
    all_arg=' -a'
fi

# For a selected subdirectory, the remaining preview depth is the requested
# depth minus the subdirectory's depth (at least 1 so its children are shown).
if [ -n "$level" ]; then
    # shellcheck disable=SC2016
    depth_code='depth=$(printf "%s" "$entry" | tr -cd "/" | wc -c); remaining=$(('"$level"' - depth - 1)); [ "$remaining" -lt 1 ] && remaining=1; '
    # shellcheck disable=SC2016
    limit_arg=' -L "$remaining"'
else
    depth_code=
    limit_arg=
fi

# shellcheck disable=SC2016
PREVIEW="entry={}; ${depth_code}eza -T --git-ignore --color=always${all_arg}${limit_arg} -- \"\$entry\""
PRINT_TREE="entry={}; ${depth_code}eza -T --git-ignore${all_arg}${limit_arg} -- \"\$entry\""

fd "$@" |
    fzf --ansi \
        --with-shell 'sh -c' \
        --preview "$PREVIEW" \
        --preview-window 'right,60%,wrap' \
        --header 'Enter: print tree | Ctrl-O: print path' \
        --bind "enter:become:$PRINT_TREE" \
        --bind "ctrl-o:become:printf '%s\\n' \"\${IEZA_TREE_ROOT}/\"{}"
