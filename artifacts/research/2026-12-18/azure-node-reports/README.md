# Node.js pipeline reports

A clean Jest project exposed a mismatch in three Azure examples. All three
[original commands](prior-results.json) exited successfully with Clover XML.
None created the JUnit or Cobertura files requested by the publishers.

The basic and multi-stage examples now include the same
[report steps](../../../../included/improved/skills/azure-pipelines-generator/examples/templates/node-tests.yml).
The reusable build includes them relative to its own directory and forwards
the package directory. Preserve that file layout when copying the examples.

## Linux checks

Use a package in a path containing spaces. Its npm test script runs Jest
serially with jest-junit installed. Test a function in sum.js that adds two
numbers. Keep a stale junit.xml in the checkout. Run the exact Bash step,
read the new report directory from its logging command and resolve both
publisher paths. Inspect the XML rather than checking filenames alone.

The [live run](results.json) covered a passing assertion, a failing assertion
and a passing retry. Each got a distinct directory with one JUnit test case
and coverage for sum.js. Replacing the test script with a successful command
that wrote nothing failed the step. A separate Bash control preserved a
nonstandard failing exit code of 37 and checked incomplete reports.

These tests cover local commands and template wiring. Azure has not expanded
the templates or published these reports in a hosted run. No model was scored.
