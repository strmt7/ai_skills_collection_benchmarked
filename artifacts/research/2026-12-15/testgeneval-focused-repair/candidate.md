# Repair a failing test

Use this procedure when a draft fails to collect or a test reports a failure.

1. Locate the first failure in the draft. Trace only the code on the path from
   its inputs to that failure. For incomplete syntax, finish the smallest
   incomplete expression or block while preserving its intended check.
2. For a runnable test, work out one concrete input and expected result before
   editing. Read the actual call signature, default values and units. Follow
   the branch taken for this input. Compare the result with the documented
   contract. Identify which assumption in the test breaks first.
3. Correct that assumption where it enters the test. Prefer a simple input
   with a known answer. Keep an independent expected value. Never derive it
   from the function under test. If the implementation violates its contract,
   preserve the failing regression and explain the conflict when allowed.
4. Check the corrected case and a nearby case that should behave differently.
   Keep the same test identities and unrelated checks. If execution is
   available, rerun the failing case and then the whole file.
