all: out/east.txt out/west.txt
.PHONY: all

out:
	mkdir -p "$@"

# Check the requested path before Make compares timestamps.
check_report = $(if $(wildcard $@/.),$(error Expected a file at $@))
.SECONDEXPANSION:
out/%.txt: %.data heading | out $$(check_report)
	@set -eu; tmp=$$(mktemp "$@.XXXXXX"); \
	trap 'rm -f "$$tmp"' EXIT; \
	cat heading > "$$tmp"; \
	LC_ALL=C awk '!/^[0-9]+$$/ { exit 1 } { print }' "$<" >> "$$tmp"; \
	mv -fT -- "$$tmp" "$@"
