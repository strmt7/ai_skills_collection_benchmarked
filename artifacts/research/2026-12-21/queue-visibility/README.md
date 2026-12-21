# Queue Storage consumer review

The maintained [Python consumer](../../../../included/improved/skills/azure-queue-processing/SKILL.md)
covers one renewal, a durable callback and acknowledgement. Use the async
client with an async callback. Keep the synchronous SQLite example off the
event loop. Service Bus settlement and Event Hubs checkpoints have different
contracts.

## Source findings

The [pinned Microsoft package](https://github.com/microsoft/skills/tree/a2c05249c4a20103dd954ca702467aa328aac031/.github/plugins/azure-sdk-python/skills/azure-storage-queue-py)
has a guide and acceptance criteria. The guide discards both update results,
then shows a delete example that suppresses exceptions. The criteria show
one update with the incoming receipt. That covers sending the next request
but leaves subsequent acknowledgement untested. Neither the print examples
nor a successful peek establish durable processing.

The [upstream revision inspected on 21 December 2026](https://github.com/microsoft/skills/tree/a50fc3f32c922763fef923d8ce4623fd5badbf73/.github/plugins/azure-sdk-python/skills/azure-storage-queue-py)
replaces the criteria with a capability list and additional scenarios.
It demonstrates closing the async credential and client. Both the main
guide and additional scenarios still reuse the first receipt and suppress
delete failures. Keep the maintained handling and the locked comparison.

All 33 Python blocks in the original two files and 17 across the three
newer files parsed. The Queue Storage method calls inspected bind to SDK
12.18.2 signatures. Signature binding alone cannot check argument units,
receipt lifetime or whether an async operation actually completed.
The capability list contains no Python blocks. Queue administration, sending,
binary encoding, paging and live Azure configuration remain outside the
maintained consumer's scope.

## Runtime findings

With the original synchronous handler, the SDK sent 0.5 seconds as 0,
1.7 as 1 and true as 1. Both handlers now reject non-integer and nonpositive
values before any transport call. The async checks inspect the renewed ID
and receipt after a callback mutates the message. Cancellation while the
callback is suspended must propagate without a delete.

The [async checks](../../../../tests/fixtures/check_async_queue.py) use
the real SDK pipeline and an offline transport. The
[synchronous checks](../../../../tests/fixtures/check_queue_publication.py)
also exercise redelivery and local persistence. Run the messaging and
storage regression cases in [the SDK replay](../../../../tests/skill_sdk_replay.py)
to check checkout and installed copies. The [receipt replay](observed.json)
preserves the prior callback and renewal controls with the new handler.
These are functional checks. No cloud account or model trial was used.
