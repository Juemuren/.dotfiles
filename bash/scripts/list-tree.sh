#!/bin/sh
# List a directory tree with eza, respecting git-ignore rules.

set -eu

program=$(basename "$0")

usage() {
    cat << EOF
Usage: $program [OPTIONS] [DIRECTORY...]

List a directory tree with eza, respecting git-ignore rules.

Arguments:
    DIRECTORY...        Directories to display (default: .)

Options:
    -L, --level N       Limit the depth of recursion
    -a, --all           Show hidden files
    -I, --ignore GLOB   Ignore files matching GLOB (repeatable)
    -h, --help          Show this help

Examples:
    $program
    $program src
    $program -L 2 src
    $program -a
    $program -I '*.log' -I node_modules .
    $program src tests -L 1
EOF
}

ignore=

# Keep translated options and directories in the positional parameters while
# consuming the original arguments; `remaining` counts the unconsumed ones.
remaining=$#
while [ "$remaining" -gt 0 ]; do
    arg=$1
    shift
    remaining=$((remaining - 1))
    case "$arg" in
        -h | --help)
            usage
            exit 0
            ;;
        -L | --level)
            if [ "$remaining" -eq 0 ]; then
                echo "Missing level: $arg" >&2
                exit 1
            fi
            level=$1
            shift
            remaining=$((remaining - 1))
            case "$level" in
                '' | *[!0-9]*)
                    echo "Invalid level: $level" >&2
                    exit 1
                    ;;
            esac
            set -- "$@" -L "$level"
            ;;
        -a | --all)
            set -- "$@" -a
            ;;
        -I | --ignore)
            if [ "$remaining" -eq 0 ]; then
                echo "Missing ignore pattern: $arg" >&2
                exit 1
            fi
            pattern=$1
            shift
            remaining=$((remaining - 1))
            if [ -z "$pattern" ]; then
                echo "Empty ignore pattern" >&2
                exit 1
            fi
            if [ -n "$ignore" ]; then
                ignore="$ignore|$pattern"
            else
                ignore=$pattern
            fi
            ;;
        -*)
            echo "Unknown option: $arg" >&2
            usage >&2
            exit 1
            ;;
        *)
            set -- "$@" "$arg"
            ;;
    esac
done

if [ -n "$ignore" ]; then
    set -- "$@" -I "$ignore"
fi

if [ "$#" -eq 0 ]; then
    set -- .
fi

exec eza -T --git-ignore "$@"
