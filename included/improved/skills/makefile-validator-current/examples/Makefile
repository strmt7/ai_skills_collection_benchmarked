all: out/east.txt out/west.txt
.PHONY: all

out:
	mkdir -p "$@"

out/%.txt: %.data heading | out
	@set -eu; tmp=$$(mktemp "$@.XXXXXX"); \
	trap 'rm -f "$$tmp"' EXIT; \
	cat heading > "$$tmp"; \
	LC_ALL=C awk '!/^[0-9]+$$/ { exit 1 } { print }' "$<" >> "$$tmp"; \
	mv -f "$$tmp" "$@"
