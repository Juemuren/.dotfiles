/^dotfile differs: / || /^  content differs: / { next }

/^--- "/ { in_hunk = 0; print; next }
/^@@ / { in_hunk = 1; print; next }

/^$/ && in_hunk { print " "; next }

{ print }
