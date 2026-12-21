# Two reports, one shared heading

Use GNU Make on Linux with sh, awk, cat, mkdir, mktemp, GNU mv, rm, touch and cmp.
Run this from the skill directory. The subshell uses a fresh directory
and clears inherited Make options. Expect two reports, each starting
with `count`, followed by `12` and `34` respectively. The recovery step
deliberately produces a Make error. The final comparison should pass.

```sh
(
set -eu
file="$PWD/examples/Makefile"
work=$(mktemp -d)
work=$(cd "$work" && pwd)
trap 'rm -rf "$work"' EXIT
cd "$work"
unset MAKEFLAGS GNUMAKEFLAGS MAKEFILES MFLAGS
printf 'count\n' > heading
printf '12\n' > east.data
printf '34\n' > west.data
make -rR -j2 -f "$file"
cat out/east.txt out/west.txt
make -rR -q -f "$file" out/east.txt out/west.txt

# Force a rebuild even on filesystems with coarse timestamps.
touch -t 200001010000 out/east.txt
printf '56\nbad\n' > east.data
if make -rR -f "$file" out/east.txt; then exit 1; else test "$?" -eq 2; fi
printf 'count\n12\n' | cmp - out/east.txt
printf '56\n' > east.data
make -rR -f "$file" out/east.txt
printf 'count\n56\n' | cmp - out/east.txt
)
```

The rules use the first prerequisite for the region's data and name
the shared heading separately. The output directory is order-only
because adding one report changes the directory timestamp without
affecting the other.

A directory in place of a report can look current before any recipe
runs. The rule uses secondary expansion so `$@` names the requested
report when Make checks for `$@/.`. Only a directory can contain that
entry. The check fails for that goal even in query mode. It leaves other
regions buildable. At publication, GNU `mv -T` also rejects a directory that
appeared after the check.

The example accepts one or more digits per record. An invalid record
fails after earlier records may already have been written. Each recipe
uses a unique temporary file in the destination directory and replaces
the result only after validation. This preserves the previous result on
an ordinary recipe failure. It does not coordinate concurrent independent
builds or guarantee cleanup after a forced process termination.
