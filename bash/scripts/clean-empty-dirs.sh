#!/bin/sh

set -eu

echo "The following empty directories will be deleted:"
echo

find . -depth -type d -empty -print

echo
printf "Are you sure you want to delete these directories? [y/N] "
IFS= read -r answer

case "$answer" in
    y|Y|yes|YES|Yes)
        find . -depth -type d -empty -delete
        echo "Done. Empty directories have been deleted."
        ;;
    *)
        echo "Cancelled. No directories were deleted."
        exit 0
        ;;
esac
