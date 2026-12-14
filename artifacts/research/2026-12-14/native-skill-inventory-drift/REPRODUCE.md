# Check for changes in native skill discovery

A disabled list covers the paths known when it was built. A new skill can
enter a request while the original list is still in effect. Use this check
to reproduce that behavior without a model, API key or sign-in. It leaves
the user's configuration and skill files unchanged.

On Windows x64, follow the [native context setup](../native-user-skill-scope/REPRODUCE.md#replay-the-request-qualification)
to create a fresh, trusted qualification at `$output`. From the same checkout
root, run the following command using the same interpreter.

```powershell
& $python -B artifacts/research/2026-12-14/native-skill-inventory-drift/replay.py --qualification $output
```

The check uses a private profile, a temporary Git workspace, the qualified
CLI and a scripted peer on loopback. It queries `skills/list` and sends the
same explicit request for three synthetic skills in every phase. The project
skill must remain enabled and appear in every request.

| Phase | Expected user skills in the request |
| --- | --- |
| Initial | The original synthetic skill |
| Frozen and replay | Neither synthetic skill after disabling every discovered user path |
| Drift | Only the new synthetic skill installed after discovery |
| Restored | Neither synthetic skill after rebuilding the list |

The replay verifies the listed scopes, exact path set, activation markers and
process cleanup. It retains counts and digests. Raw paths, requests and
inventories stay in temporary storage. User skill counts depend on the host.

A successful replay demonstrates the failure mode. It gives no authorization
to start a model comparison. Require a stable profile for the entire trial,
check for unexpected discovery changes and invalidate affected attempts.
A clean inventory alone cannot prove that two actual requests were equivalent.

