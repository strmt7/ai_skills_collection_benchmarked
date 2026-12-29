#!/usr/bin/env bash
# Publish sorted, distinct lines from a gzip file in a trusted, single-writer directory.
set -uo pipefail

if (( $# != 2 )) || [[ ! -f $1 || -z $2 || $2 == */ || -L $2 ||
    ( -e $2 && ! -f $2 ) || $1 -ef $2 ]]; then
    printf '%s\n' 'Usage: publish-records.sh INPUT.gz OUTPUT (separate regular files)' >&2
    exit 2
fi

case $2 in
    */*) directory=${2%/*}/ ;;
    *) directory=./ ;;
esac
umask 077
stage=
cleanup() {
    if [[ -n $stage ]]; then
        rm -f -- "$stage"
    fi
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
stage=$(mktemp -- "$directory.records.XXXXXXXX") || exit 2

if gzip -cd < "$1" | LC_ALL=C sort -u > "$stage"; then
    # Require a rename to the exact path. Never fall back to a copy.
    mv --no-copy -fT -- "$stage" "$2" || exit 2
    stage=
else
    statuses=("${PIPESTATUS[@]}")
    printf 'Cannot publish (gzip=%d, sort=%d)\n' "${statuses[@]}" >&2
    exit 2
fi
