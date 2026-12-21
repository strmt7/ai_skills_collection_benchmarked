#!/usr/bin/env bash
# Count text lines containing one literal string. Input may lack its final newline.
if (( $# != 2 )) || [[ -z $1 || $1 == *$'\n'* ]]; then
    printf '%s\n' 'Usage: count-lines.sh NONEMPTY_LITERAL TEXT_FILE' >&2
    exit 2
fi

# A shell redirection failure can also return 1. Keep it outside the grep test.
if [[ ! -f $2 ]] || ! exec 3< "$2"; then
    printf '%s\n' 'Cannot open a regular input file' >&2
    exit 2
fi

if count=$(grep -F -c -e "$1" <&3); then
    :
else
    status=$?
    if (( status != 1 )); then
        printf 'Line search failed (%d)\n' "$status" >&2
        exit "$status"
    fi
    count=0
fi
printf '%s\n' "$count"
