"""Exercise file generation separately from actual C++ compiler contracts."""

from __future__ import annotations

import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parent
MAKE = os.environ.get("TASK_MAKE_BIN") or shutil.which("make")
CXX = os.environ.get("TASK_CXX_BIN") or shutil.which("g++")
BUILD_AVAILABLE = bool(MAKE and CXX and sys.platform.startswith("linux"))


def setUpModule() -> None:
    if os.environ.get("TASK_REQUIRE_CPP") == "1" and not BUILD_AVAILABLE:
        raise RuntimeError("Qualification requires GNU Make and GCC-compatible C++ with OpenMP on Linux")


class GeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="cpp make controls ")
        self.root = Path(self.temporary.name).resolve()
        if self.root.parent != Path(tempfile.gettempdir()).resolve():
            raise RuntimeError("Fixture directory differs from its explicit temporary parent")
        self.addCleanup(self.temporary.cleanup)
        self.environment = os.environ.copy()
        for name in (
            "CXX",
            "CXXFLAGS",
            "CPPFLAGS",
            "LDFLAGS",
            "LDLIBS",
            "MAKEFLAGS",
            "MFLAGS",
            "GNUMAKEFLAGS",
            "MAKEFILES",
        ):
            self.environment.pop(name, None)
        self.environment.update(OMP_NUM_THREADS="2", PYTHONDONTWRITEBYTECODE="1")
        (self.root / "src").mkdir()

    def run_command(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(args, cwd=self.root, env=self.environment, capture_output=True, text=True, timeout=30)

    def generate(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return self.run_command([sys.executable, "-B", str(PACKAGE / "generate.py"), "--name", "demo", *arguments])

    def make(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        if not MAKE or not CXX:
            self.fail("Compiler qualification prerequisites are missing")
        return self.run_command([str(MAKE), "-j2", "CXX=" + str(CXX), *arguments])

    def executable(self) -> subprocess.CompletedProcess[str]:
        return self.run_command([str(self.root / "build/demo")])

    def test_no_overwrite_invalid_name_and_freshness_check(self) -> None:
        first = self.generate()
        self.assertEqual(first.returncode, 0, first.stderr)
        original = (self.root / "Makefile").read_bytes()
        self.assertNotEqual(self.generate().returncode, 0)
        self.assertEqual((self.root / "Makefile").read_bytes(), original)
        self.assertEqual(self.generate("--check").returncode, 0)
        changed = original + b"\n# Project-specific edit\n"
        (self.root / "Makefile").write_bytes(changed)
        self.assertNotEqual(self.generate("--check").returncode, 0)
        self.assertEqual((self.root / "Makefile").read_bytes(), changed)
        invalid = self.generate("--name", "not a name", "--output", "invalid.mk")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertFalse((self.root / "invalid.mk").exists())

    def test_missing_template_never_creates_output(self) -> None:
        directory = self.root / "isolated"
        directory.mkdir()
        shutil.copyfile(PACKAGE / "generate.py", directory / "generate.py")
        result = self.run_command([sys.executable, "-B", str(directory / "generate.py"), "--name", "demo"])
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)["ok"])
        self.assertFalse((self.root / "Makefile").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux file-size limit control")
    def test_write_failure_leaves_the_destination_available_for_retry(self) -> None:
        limited = (
            "import resource,runpy,signal,sys;"
            "signal.signal(signal.SIGXFSZ,signal.SIG_IGN);"
            "resource.setrlimit(resource.RLIMIT_FSIZE,(16,16));"
            "sys.argv=sys.argv[1:];"
            "runpy.run_path(sys.argv[0],run_name='__main__')"
        )
        failed = self.run_command(
            [
                sys.executable,
                "-B",
                "-c",
                limited,
                str(PACKAGE / "generate.py"),
                "--name",
                "demo",
            ]
        )
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertFalse(json.loads(failed.stdout)["ok"])
        self.assertFalse((self.root / "Makefile").exists())
        self.assertEqual(list(self.root.glob(".makefile-*")), [])
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.generate("--check").returncode, 0)

    @unittest.skipIf(os.name == "nt", "POSIX publication with unavailable hard links")
    def test_scaffold_can_use_an_exclusive_copy_when_links_are_unavailable(self) -> None:
        from generate import write_scaffold

        destination = self.root / "Makefile"
        with patch("generate.os.link", side_effect=OSError(errno.EOPNOTSUPP, "Hard links unavailable")):
            write_scaffold(destination, "all:\n")
            with self.assertRaises(FileExistsError):
                write_scaffold(destination, "clean:\n")
        self.assertEqual(destination.read_bytes(), b"all:\n")
        self.assertEqual(list(self.root.glob(".makefile-*")), [])

    @unittest.skipIf(os.name == "nt", "POSIX publication with unavailable hard links")
    def test_failed_exclusive_copy_removes_its_incomplete_destination(self) -> None:
        from generate import write_scaffold

        def partial_write(original, target):
            target.write(original.read(1))
            raise OSError(errno.ENOSPC, "Fixture disk is full")

        destination = self.root / "Makefile"
        with (
            patch("generate.os.link", side_effect=OSError(errno.EOPNOTSUPP, "Hard links unavailable")),
            patch("generate.shutil.copyfileobj", side_effect=partial_write),
            self.assertRaises(OSError),
        ):
            write_scaffold(destination, "all:\n")
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob(".makefile-*")), [])

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_failed_configuration_cannot_replace_the_last_dependency_graph(self) -> None:
        src = self.root / "src"
        header = src / "price.h"
        header.write_text("#define PRICE 7\n", encoding="utf-8")
        (src / "main.cpp").write_text(
            '#ifdef BROKEN\n#error failed variant\n#else\n#include "price.h"\n#endif\nint main(){return PRICE;}\n',
            encoding="utf-8",
        )
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 7)
        dependencies = self.root / "build/.obj/src/main.cpp.d"
        before = dependencies.read_bytes()
        self.assertIn(b"price.h", before)
        failed = self.make("CPPFLAGS=-DBROKEN")
        self.assertFalse(dependencies.with_suffix(".d.tmp").exists())
        self.assertEqual(dependencies.read_bytes(), before)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("failed variant", failed.stderr)
        header.write_text("#define PRICE 19\n", encoding="utf-8")
        self.assertEqual(self.make("-q").returncode, 1)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 19)
        self.assertEqual(self.make("-q").returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_executable_name_cannot_collide_with_object_directory(self) -> None:
        (self.root / "src/main.cpp").write_text("int main(){return 11;}\n", encoding="utf-8")
        self.assertEqual(self.generate("--name", "obj").returncode, 0)
        build = self.make()
        self.assertEqual(build.returncode, 0, build.stderr)
        self.assertEqual(self.run_command([str(self.root / "build/obj")]).returncode, 11)
        self.assertEqual(self.make("-q").returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_runtime_flags_reach_compilation_and_linking(self) -> None:
        source = (
            "#include <iostream>\n#include <omp.h>\nint main(){long long sum=0;\n"
            "#pragma omp parallel for reduction(+:sum)\n"
            'for(int i=1;i<=10000;++i)sum+=i;std::cout<<sum<<"\\n";return sum==50005000?0:1;}\n'
        )
        (self.root / "src/main.cpp").write_text(source, encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        built = self.make("CXXFLAGS=-O0 -fopenmp")
        self.assertEqual(built.returncode, 0, built.stderr)
        result = self.executable()
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "50005000"))

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_distinct_extensions_keep_same_stem_objects_separate(self) -> None:
        files = {
            "unit.cpp": "int alpha(){return 4;}\n",
            "unit.cc": "int beta(){return 5;}\n",
            "main.cxx": '#include <iostream>\nint alpha();int beta();int main(){std::cout<<alpha()+beta()<<"\\n";}\n',
        }
        for name, text in files.items():
            (self.root / "src" / name).write_text(text, encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        result = self.make()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.executable().stdout.strip(), "9")

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_transitive_header_change_rebuilds_and_unchanged_graph_does_not(self) -> None:
        files = {
            "inner.hpp": "#define VALUE 7\n",
            "outer.hpp": '#include "inner.hpp"\n',
            "main.cpp": '#include "outer.hpp"\n#include <iostream>\nint main(){std::cout<<VALUE<<"\\n";}\n',
        }
        for name, text in files.items():
            (self.root / "src" / name).write_text(text, encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        built = self.make()
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual(self.executable().stdout.strip(), "7")
        objects = list((self.root / "build").rglob("*.o"))
        before = {path: path.stat().st_mtime_ns for path in objects}
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(before, {path: path.stat().st_mtime_ns for path in objects})
        # Controlled past timestamps isolate header dependency behavior from
        # source edits, filesystem clock resolution and wall-clock sleeps.
        base = 1_000_000_000_000_000_000
        for name in files:
            os.utime(self.root / "src" / name, ns=(base, base))
        for path in [*objects, self.root / "build/demo"]:
            os.utime(path, ns=(base + 1_000_000_000, base + 1_000_000_000))
        header = self.root / "src/inner.hpp"
        header.write_text("#define VALUE 11\n", encoding="utf-8")
        os.utime(header, ns=(base + 2_000_000_000, base + 2_000_000_000))
        changed = self.make()
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertEqual(self.executable().stdout.strip(), "11")

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_linker_failure_is_preserved_and_no_test_target_is_invented(self) -> None:
        (self.root / "src/main.cpp").write_text("int main(){return 0;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        invalid = self.make("LDFLAGS=-Wl,--cpp-control-invalid")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("cpp-control-invalid", invalid.stderr)
        self.assertNotEqual(self.make("test").returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_removed_source_and_backdated_replacement_change_the_program(self) -> None:
        main = self.root / "src/main.cpp"
        main.write_text("int value; int main() { return value; }\n", encoding="utf-8")
        extra = self.root / "src/set.cc"
        extra.write_text("extern int value; int x = (value = 7);\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 7)
        unchanged = self.root / "build/.obj/src/main.cpp.o"
        before = unchanged.stat().st_mtime_ns

        extra.unlink()
        self.assertEqual(self.make("-q").returncode, 1)
        failed = self.make("LDFLAGS=-Wl,--cpp-control-invalid")
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(self.make("-q").returncode, 1)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 0)

        extra.write_text("extern int value; int x = (value = 11);\n", encoding="utf-8")
        os.utime(extra, (100, 100))
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 11)
        self.assertEqual(unchanged.stat().st_mtime_ns, before)
        self.assertEqual(self.make("-q").returncode, 0)

        main.unlink()
        extra.unlink()
        self.assertNotEqual(self.make().returncode, 0)
        self.assertEqual(self.make("clean").returncode, 0)
        self.assertFalse((self.root / "build").exists())

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_partial_flag_change_does_not_mark_other_objects_current(self) -> None:
        src = self.root / "src"
        (src / "main.cpp").write_text("int other(); int main(){return other()+VALUE;}\n", encoding="utf-8")
        (src / "other.cc").write_text("int other(){return VALUE;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        first = "CPPFLAGS=-DVALUE=2"
        second = """CPPFLAGS=-DVALUE=6 -DTEXT='"a b"'"""
        self.assertEqual(self.make(first).returncode, 0)
        self.assertEqual(self.executable().returncode, 4)
        self.assertEqual(self.make("-q", second).returncode, 1)
        self.assertEqual(self.make("-n", second).returncode, 0)
        self.assertEqual(self.make("-q", first).returncode, 0)

        partial = self.make(second, "build/.obj/src/main.cpp.o")
        self.assertEqual(partial.returncode, 0, partial.stderr)
        self.assertEqual(self.make("-q", second).returncode, 1)
        completed = self.make(second)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(self.executable().returncode, 12)
        self.assertEqual(self.make("-q", second).returncode, 0)
        self.assertEqual(self.make(first).returncode, 0)
        self.assertEqual(self.executable().returncode, 4)

    def assert_current_configuration(self, obj: Path, *args: str) -> None:
        # Isolate command reuse from clock skew after verifying the actual executable.
        # Order source, optional header, object and binary even if the VM clock steps back.
        os.utime(self.root / "src/main.cpp", (915148800, 915148800))
        os.utime(obj, (1009843200, 1009843200))
        self.assertEqual(self.make("-q", *args).returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_syntax_check_cannot_reuse_an_old_object(self) -> None:
        main = self.root / "src/main.cpp"
        main.write_text("int main(){return VALUE;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make("CPPFLAGS=-DVALUE=7").returncode, 0)
        self.assertEqual(self.executable().returncode, 7)
        obj = self.root / "build/.obj/src/main.cpp.o"
        deps = obj.with_suffix(".d")
        binary = self.root / "build/demo"
        before = {path: path.read_bytes() for path in (obj, deps, binary)}
        # Even a previously interrupted attempt cannot supply the missing output.
        stage = obj.with_suffix(".o.tmp")
        stage.write_bytes(obj.read_bytes())
        flags = "CPPFLAGS=-DVALUE=19 -fsyntax-only"
        rejected = self.make(flags)
        self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
        self.assertFalse(stage.exists())
        self.assertFalse(deps.with_suffix(".d.tmp").exists())
        self.assertFalse(obj.with_suffix(".o.cmd").exists())
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        self.assertEqual(self.make("-q", flags).returncode, 1)
        self.assertEqual(self.make("CPPFLAGS=-DVALUE=19").returncode, 0)
        self.assertEqual(self.executable().returncode, 19)
        self.assert_current_configuration(obj, "CPPFLAGS=-DVALUE=19")

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_incomplete_compiler_outputs_do_not_replace_the_last_build(self) -> None:
        (self.root / "src/main.cpp").write_text("int main(){return VALUE;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        # Interpose after a real compilation. Leave the linker unchanged.
        (self.root / "driver.sh").write_text(
            "compiler=$1\nshift\nprevious=\ndep=\n"
            "for arg do\n"
            '    case "$previous" in -MF) dep=$arg ;; -o) output=$arg ;; esac\n'
            "    previous=$arg\n"
            "done\n"
            '"$compiler" "$@" || exit $?\n'
            '[ -n "$dep" ] || exit 0\n'
            'case "$MODE" in\n'
            '    partial) printf incomplete > "$output"; exit 42 ;;\n'
            '    empty) : > "$output" ;;\n'
            '    missing) rm -f "$dep" ;;\n'
            '    wrong) printf "other.o: src/main.cpp\\n" > "$dep" ;;\n'
            "esac\n",
            encoding="utf-8",
        )
        driver = f'CXX=sh driver.sh "{CXX}"'
        self.environment["MODE"] = "normal"
        self.assertEqual(self.make(driver, "CPPFLAGS=-DVALUE=7").returncode, 0)
        obj = self.root / "build/.obj/src/main.cpp.o"
        before = {p: p.read_bytes() for p in (obj, obj.with_suffix(".d"), self.root / "build/demo")}
        for mode in ("partial", "empty", "missing", "wrong"):
            with self.subTest(mode=mode):
                self.environment["MODE"] = mode
                self.assertEqual(self.make(driver, "CPPFLAGS=-DVALUE=19").returncode, 2)
                self.assertEqual({p: p.read_bytes() for p in before}, before)
                self.assertEqual(list(obj.parent.glob("*.tmp")), [])
                self.assertEqual(self.make("-q", driver, "CPPFLAGS=-DVALUE=7").returncode, 1)
        self.environment["MODE"] = "normal"
        self.assertEqual(self.make(driver, "CPPFLAGS=-DVALUE=19").returncode, 0)
        self.assertEqual(self.executable().returncode, 19)
        self.assert_current_configuration(obj, driver, "CPPFLAGS=-DVALUE=19")

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_empty_dependency_file_cannot_hide_a_header_edit(self) -> None:
        main = self.root / "src/main.cpp"
        header = main.with_name("value.hpp")
        main.write_text('#include "value.hpp"\nint main(){return VALUE;}\n', encoding="utf-8")
        header.write_text("#define VALUE 7\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 7)
        obj = self.root / "build/.obj/src/main.cpp.o"
        deps = obj.with_suffix(".d")
        for value, damaged in [(19, b""), (23, b"wrong.o: src/main.cpp\n")]:
            with self.subTest(value=value):
                deps.write_bytes(damaged)
                os.utime(main, (915148800, 915148800))
                os.utime(obj, (946684800, 946684800))
                header.write_text(f"#define VALUE {value}\n", encoding="utf-8")
                os.utime(header, (978307200, 978307200))
                self.assertEqual(self.make("-q").returncode, 1)
                self.assertEqual(self.make().returncode, 0)
                self.assertEqual(self.executable().returncode, value)
                self.assertTrue(deps.read_bytes().startswith(b"build/.obj/src/main.cpp.o:"))
                self.assertIn(b"value.hpp", deps.read_bytes())
                self.assert_current_configuration(obj)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_output_directories_cannot_pass_a_freshness_query(self) -> None:
        (self.root / "src/main.cpp").write_text("int main(){}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        for name in ("build/demo", "build/.obj/src/main.cpp.o"):
            with self.subTest(target=name):
                output = self.root / name
                output.unlink()
                output.mkdir()
                marker = output / "keep"
                marker.write_bytes(b"untouched")
                for args in (["-q", name], [name]):
                    self.assertEqual(self.make(*args).returncode, 2)
                    self.assertEqual(list(output.iterdir()), [marker])
                    self.assertEqual(marker.read_bytes(), b"untouched")
                marker.unlink()
                output.rmdir()
                self.assertEqual(self.make().returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_failed_link_never_publishes_partial_or_stale_output(self) -> None:
        main = self.root / "src/main.cpp"
        main.write_text("int main(){return 7;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        # A compiler driver that can fail after opening its output or return
        # success without producing anything. Compilation always uses real GCC.
        (self.root / "driver.sh").write_text(
            "compiler=$1\nshift\n"
            "for arg do\n"
            '    if [ "$arg" = "-c" ]; then exec "$compiler" "$@"; fi\n'
            "    output=$arg\n"
            "done\n"
            'case "$LINK_MODE" in\n'
            '    partial) printf incomplete > "$output"; exit 42 ;;\n'
            "    empty) exit 0 ;;\n"
            '    invalid) printf incomplete > "$output" ;;\n'
            '    *) exec "$compiler" "$@" ;;\n'
            "esac\n",
            encoding="utf-8",
        )
        driver = f'CXX=sh driver.sh "{CXX}"'
        self.environment["LINK_MODE"] = "normal"
        built = self.make(driver)
        self.assertEqual(built.returncode, 0, built.stderr)
        binary = self.root / "build/demo"
        original = binary.read_bytes()
        self.assertEqual(self.executable().returncode, 7)
        main.write_text("int main(){return 11;}\n", encoding="utf-8")
        self.environment["LINK_MODE"] = "partial"
        failed = self.make(driver)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("42", failed.stderr)
        self.assertTrue(binary.is_file())
        self.assertEqual(binary.read_bytes(), original)
        self.assertEqual(self.make("-q", driver).returncode, 1)
        self.assertFalse((self.root / "build/demo.cmd").exists())
        staged = self.root / "build/.obj/.link-demo"
        self.assertFalse(staged.exists())

        # Simulate debris left by a hard interruption before the next link.
        for mode in ("empty", "invalid"):
            staged.write_bytes(b"unfinished")
            staged.chmod(0o755)
            self.environment["LINK_MODE"] = mode
            result = self.make(driver)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Linker did not produce an executable", result.stderr)
            self.assertEqual(binary.read_bytes(), original)
            self.assertFalse(staged.exists())
        self.environment["LINK_MODE"] = "normal"
        self.assertEqual(self.make(driver).returncode, 0)
        self.assertEqual(self.executable().returncode, 11)
        self.assertEqual(self.make("-q", driver).returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_local_link_inputs_relink_without_recompilation(self) -> None:
        (self.root / "src/main.cpp").write_text("int value(); int main(){return value();}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        archiver = self.run_command([str(CXX), "-print-prog-name=ar"])
        self.assertEqual(archiver.returncode, 0, archiver.stderr)
        main_object = self.root / "build/.obj/src/main.cpp.o"
        for library in ("value.a", "value.o"):
            with self.subTest(library=library):
                args = [f"LDLIBS={library} -lm"]
                before = None
                for code in (7, 11):
                    (self.root / "value.cpp").write_text(f"int value(){{return {code};}}\n", encoding="utf-8")
                    compiled = self.run_command([str(CXX), "-c", "value.cpp", "-o", "value.o"])
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    if library.endswith(".a"):
                        archived = self.run_command([archiver.stdout.strip(), "rcs", library, "value.o"])
                        self.assertEqual(archived.returncode, 0, archived.stderr)
                    self.assertEqual(self.make("-q", *args).returncode, 1)
                    linked = self.make(*args)
                    self.assertEqual(linked.returncode, 0, linked.stderr)
                    self.assertEqual(self.executable().returncode, code)
                    self.assertEqual(self.make("-q", *args).returncode, 0)
                    if before is None:
                        before = main_object.stat().st_mtime_ns
                    else:
                        self.assertEqual(main_object.stat().st_mtime_ns, before)
                (self.root / library).unlink()
                self.assertNotEqual(self.make(*args).returncode, 0)

    @unittest.skipUnless(BUILD_AVAILABLE, "GNU Make and GCC C++ on Linux are required")
    def test_link_only_flags_and_failed_rebuilds(self) -> None:
        (self.root / "src/main.cpp").write_text("int main(){return 0;}\n", encoding="utf-8")
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        obj = self.root / "build/.obj/src/main.cpp.o"
        before = obj.stat().st_mtime_ns
        invalid = "LDFLAGS=-Wl,--cpp-control-invalid"
        self.assertNotEqual(self.make(invalid).returncode, 0)
        self.assertEqual(self.make("-q", invalid).returncode, 1)
        for args in (["LDFLAGS=-s"], ["LDFLAGS=-s", "LDLIBS=-lm"], []):
            self.assertEqual(self.make("-q", *args).returncode, 1)
            linked = self.make(*args)
            self.assertEqual(linked.returncode, 0, linked.stderr)
            self.assertEqual(self.make("-q", *args).returncode, 0)
            self.assertEqual(obj.stat().st_mtime_ns, before)
        obj.with_suffix(".d").unlink()
        self.assertEqual(self.make("-q").returncode, 1)
        self.assertEqual(self.make().returncode, 0)
        self.assertTrue(obj.with_suffix(".d").is_file())
        self.assertNotEqual(self.make("CXXFLAGS=-fflag-that-does-not-exist").returncode, 0)
        self.assertEqual(self.make().returncode, 0)
        self.assertEqual(self.executable().returncode, 0)


if __name__ == "__main__":
    unittest.main()
