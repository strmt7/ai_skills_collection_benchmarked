# Python pipeline component review

The [revised example](../../../../included/improved/skills/azure-pipelines-generator/examples/python-cicd.yml)
targets a single Python wheel. Azure DevOps Services, environment configuration
and a real deployment adapter are project prerequisites. This local review
did not start a hosted pipeline or call an external deployment service.

The earlier example ignored lint failures and uploaded the working tree.
Its deployment steps printed a message after installing requirements. In a
temporary copy, the [regression suite](../../../../tests/test_azure_pipeline_examples.py)
reported three failures against the old pipeline and passed all 15 tests
against the revision on Linux.

## Reproduce the behavior

Use a disposable Linux workspace with spaces in the paths. Create a Python
3.12 virtual environment and a setuptools src-layout package with one
function returning 42. Install the [fixture dependencies](packages.json)
from their recorded wheels in a fresh environment. In the example, use the
same paths for the build and test environment variables as for their
downstream consumers. Run each Bash step as a separate process.

1. Add an unused import. Confirm lint fails. Remove it and check lint again.
2. Build and install the wheel. Change the source module to raise on import.
   Assert that the test imports from site-packages and observes 42.
3. Clear the reports, change the expected result to 43 and repeat the test.
   Check the exit status, JUnit failure count and covered lines on both runs.
4. For each deployment, use a recording script that reports the destination
   and wheel digest and exits 23. Verify the digest against the tested wheel.
   With zero or two wheels the job must stop before calling that script.

[Observed outcomes](results.json) cover these local commands. Azure task
execution, hosted report rendering, approvals and model effectiveness remain
unverified.
