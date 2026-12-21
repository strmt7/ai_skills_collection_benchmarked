#!/usr/bin/env bash
# Search every line of a gzip file. Return 0 for present, 1 for absent, 2 for error.
set -uo pipefail

if (( $# != 2 )) || [[ -z $1 || $1 == *$'\n'* || ! -f $2 ]]; then
    printf 'Usage: %s NONEMPTY_LINE FILE.gz\n' "$0" >&2
    exit 2
fi

# Drain the producer even after a match so that gzip can verify the trailer.
if LC_ALL=C gzip -cd < "$2" | LC_ALL=C grep -aFx -- "$1" > /dev/null; then
    exit 0
else
    statuses=("${PIPESTATUS[@]}")
fi
if (( statuses[0] == 0 && statuses[1] == 1 )); then
    exit 1
fi
printf 'Search failed (gzip=%d, grep=%d)\n' "${statuses[@]}" >&2
exit 2
