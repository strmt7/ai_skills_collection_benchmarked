# GNU Make C++ executable scaffold; review against the actual project before use.
.DEFAULT_GOAL := all
.DELETE_ON_ERROR:
.SUFFIXES:

PROJECT := @PROJECT@
CXX ?= c++
CPPFLAGS ?=
CXXFLAGS ?= -std=c++20 -O2 -Wall -Wextra
LDFLAGS ?=
LDLIBS ?=

SOURCES := $(sort $(wildcard src/*.cpp src/*.cc src/*.cxx))
OBJECTS := $(addprefix build/.obj/,$(addsuffix .o,$(SOURCES)))
DEPENDS := $(OBJECTS:.o=.d)
TARGET := build/$(PROJECT)

.PHONY: all clean help

all: $(TARGET)

# A removed prerequisite cannot make a target out of date by its timestamp.
# Recompile reintroduced sources even if a stale object is newer.
INVENTORY := build/.obj/.linked-objects
PREVIOUS := $(file <$(INVENTORY))
ADDED := $(filter-out $(PREVIOUS),$(OBJECTS))

# Compare the expanded commands, not the timestamps of settings files.
# Save each object's command separately so partial builds cannot mark siblings current.
COMPILE_COMMAND := $(CXX) $(CPPFLAGS) $(CXXFLAGS) -MMD -MP -c
LINK_TMP := build/.obj/.link-$(PROJECT)
LINK_COMMAND := $(CXX) $(CXXFLAGS) $(LDFLAGS) $(OBJECTS) $(LDLIBS) -o "$(LINK_TMP)"
# Local archives and objects can change without changing the command text.
# Keep the original argument order and repetitions in LINK_COMMAND.
LINK_FILES := $(filter %.a %.o,$(filter-out -%,$(LDLIBS)))
quote = '$(subst ','"'"',$(1))'
same = $(and $(findstring $(1),$(2)),$(findstring $(2),$(1)))
# Only reuse a dependency rule that names this final object.
current = $(and $(filter $(1):,$(firstword $(file <$(1:.o=.d)))),$(call same,$(COMPILE_COMMAND),$(file <$(1).cmd)))
changed = $(if $(call current,$(1)),,$(1))
RECOMPILE := $(sort $(ADDED) $(foreach obj,$(OBJECTS),$(call changed,$(obj))))

ifeq ($(OBJECTS),)
.PHONY: no-sources
$(TARGET): no-sources
no-sources:
	$(error No C++ sources found in src)
else
# Catch a directory before timestamp comparison, including in query mode.
check_output = $(if $(wildcard $@/.),$(error Expected a file at $@))
.SECONDEXPANSION:
$(TARGET) $(OBJECTS): | $$(check_output)

.PHONY: command-changed
ifneq ($(RECOMPILE),)
$(RECOMPILE) $(TARGET): command-changed
endif
ifneq ($(LINK_COMMAND),$(file <$(TARGET).cmd))
$(TARGET): command-changed
endif

$(TARGET): $(OBJECTS) $(LINK_FILES)
	@test ! -d "$@"
	@rm -f "$@.cmd" "$(LINK_TMP)"
	$(LINK_COMMAND) || \
	    { status=$$?; rm -f "$(LINK_TMP)"; exit $$status; }
	@test -f "$(LINK_TMP)" && test -s "$(LINK_TMP)" && test -x "$(LINK_TMP)" || \
	    { echo "Linker did not produce an executable for $@" >&2; rm -f "$(LINK_TMP)"; exit 1; }
	@printf '%s\n' '$(OBJECTS)' > "$(INVENTORY)"
	@mv -fT "$(LINK_TMP)" "$@" || \
	    { status=$$?; rm -f "$(LINK_TMP)"; exit $$status; }
	@printf '%s\n' $(call quote,$(LINK_COMMAND)) > "$@.cmd"
endif

build/.obj/%.o: %
	@mkdir -p "$(@D)"
	@rm -f "$@.cmd" "$@.tmp" "$(@:.o=.d).tmp"
	set -e; trap 'rm -f "$@.tmp" "$(@:.o=.d).tmp"' EXIT; \
	    $(COMPILE_COMMAND) -MF "$(@:.o=.d).tmp" -MQ "$@" "$<" -o "$@.tmp"; \
	    test -f "$@.tmp" && test -s "$@.tmp" && \
	        read -r target rest < "$(@:.o=.d).tmp" && test "$$target" = "$@:" || \
	        { echo "Compiler did not produce the object and dependencies for $@" >&2; exit 1; }; \
	    mv -fT "$(@:.o=.d).tmp" "$(@:.o=.d)"; \
	    mv -fT "$@.tmp" "$@"
	@printf '%s\n' $(call quote,$(COMPILE_COMMAND)) > "$@.cmd"

-include $(DEPENDS)

clean:
	$(RM) -r -- "build"

help:
	@printf '%s\n' 'all: Build the executable' 'clean: Remove build outputs' 'help: Show these targets'
