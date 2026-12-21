# Inspect one existing queue request

This example uses the JavaScript client from `@fal-ai/client` 1.11.0.
Pass an already configured client, the original endpoint and the request
ID from the submission receipt. Check the installed client's declarations
before adapting it to another version. The code only inspects an existing
job. It contains no submission or upload operation.

```js
async function inspectJob(client, endpoint, requestId) {
  const options = { requestId };
  const state = await client.queue.status(endpoint, options);
  if (state.request_id !== requestId) throw new Error("Status ID mismatch");
  switch (state.status) {
    case "IN_QUEUE":
    case "IN_PROGRESS":
      return { pending: true, status: state.status };
    case "COMPLETED": {
      const result = await client.queue.result(endpoint, options);
      if (result.requestId !== requestId) throw new Error("Result ID mismatch");
      if (result.data == null) throw new Error("Missing output");
      return { pending: false, data: result.data };
    }
    default:
      throw new Error("Unknown queue state");
  }
}
```

A pending result means the caller may check again within the agreed time
budget. If the function throws, preserve the original job information for
diagnosis. Do not automatically submit a replacement. A returned data
object still needs validation against the selected model's response schema.

For a local test, supply a client with a simulated fetch implementation.
Record the method and path in memory. An in-progress job should produce
only a status read. A completed job should also fetch its result. An
unexpected state or status ID mismatch must stop before fetching a result.
Test a failed result response, a missing payload and a mismatched result ID.
Use an artificial job ID and no credentials.
