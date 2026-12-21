# Retry a delivery without repeating the effect

A redelivery may describe an operation the application has already committed. The example uses a SQLite file so the second attempt must recover from stored state. It connects the Event Hubs batch callback to the same local transaction used in the Service Bus exercise. This is a test arrangement. The two services do not share a delivery protocol.

## What failed

The previous Service Bus example accepted a binary ID after processing the equivalent text ID. SQLite stored two keys and counted the operation twice. A binary item also produced a separate total. The updated sink requires text before opening the database. A decoder error propagates without settling the message. Existing mixed records still need reconciliation.

The previous Event Hubs helper handed numeric and binary routing values to the producer. The example now rejects them before reading the first input. The negative control uses a test double. It does not show how a live service would route those values.

The old examples failed six assertions across these two input contracts. Three were route subtests. The other three checked the two binary inputs and the resulting totals. The separate replay and settlement tests passed on both versions.

## Recovery checks

- Fail before or after the second write, cancel after that write, or lose the checkpoint response. Restart from the beginning of the batch and require one effect per operation. The callback must stop before processing the third event when the second fails.
- Lose a completion response and retry with a conflicting item. Require no second settlement until a matching replay confirms the original effect.
- Check stored quantities and broker method calls separately. The [Event Hubs checkpoint guide](https://learn.microsoft.com/en-us/azure/event-hubs/event-processor-balance-partition-load) explains partition progress. The [Service Bus settlement guide](https://learn.microsoft.com/en-us/azure/service-bus-messaging/message-transfers-locks-settlement) explains completion failures and duplicate handling.

## Reproduce

From the checkout root run the following command on Python 3.11 through 3.14. For an extracted package set `MESSAGING_SKILLS` to its `included/improved/skills` directory.

```sh
python -I -B artifacts/research/2026-12-17/messaging-replay/check_delivery.py
```

[Results by interpreter](matrix.json) show four test methods per configuration. Only the Python 3.14.10 runs also use installed Azure SDKs. To repeat those checks, follow each guide's environment instructions and run `python -B examples/check_offline.py` from its skill directory. The Event Hubs suite has six methods and the Service Bus suite has four. The local verification denied external network calls. Windows event loops used a local socket pair.

These checks use real local transactions, SDK objects and simulated service responses. They do not measure broker behavior, partition reassignment, lock expiry, throughput or model performance.
