---
name: gpu-workload-evaluation
description: Decide whether a Python array, dataframe, graph or numerical workload benefits from GPU acceleration. Use when porting a hot path, diagnosing GPU slowdowns or checking a CPU/GPU result mismatch. Covers transfers, precision, memory limits and paired measurements. Excludes graphics rendering and model selection.
license: MIT
---

# Evaluate a GPU port

Start from the caller’s input and the result it actually consumes. Keep the CPU
path available until the target workload passes both correctness and cost checks.
Respect the project’s runtime, dependency and device constraints.

## Locate the bottleneck

- Capture a representative workload and one small or latency-sensitive case.
  Record shapes, dtypes, strides, data location, concurrency and the caller’s
  latency or throughput target. Profile the existing path before choosing a backend.
- Separate I/O, Python overhead, computation, allocation, transfers and waits.
  Compare against an efficient CPU implementation. If parsing or many tiny
  launches dominate, first try batching, vectorization or eliminating a round trip.
- Check the actual device, driver, runtime, precision support and available memory.
  A package import alone does not establish that the operation runs on the GPU.
  Prefer an existing supported backend. Never change host drivers as a side effect.

## Choose a boundary

| Workload | First experiment | Check before adopting |
| --- | --- | --- |
| Dense arrays or images | Keep a chain of array operations on one device | Layout conversions, intermediate allocations and final readback |
| Dataframes or tabular learning | Trace one representative group, join or fit through the accelerated library | CPU fallback, nulls, index order and categorical behavior |
| Graphs, spatial or similarity queries | Time construction and repeated queries separately | Vertex mapping, coordinate units, ties and recall against an exact sample |
| Custom elementwise work | Try a fused expression before writing a kernel | Output type, launch bounds, synchronization and reuse of device buffers |
| Streaming or simulation | Partition into bounded batches with explicit dependencies | Halo or state across batches, peak memory and the final partial batch |

Estimate peak live bytes from inputs, outputs, temporaries, library workspaces
and concurrent batches. Include both buffers when overlapping transfers.
Check the estimate under load. Preserve a clear fallback or actionable error
if the operation cannot fit or the runtime is unavailable.

## Prove the result

Choose tolerances from the application’s error budget before measuring. Compare
against an independent reference. Check shape, dtype, ordering, input mutation,
nonfinite values and the worst discrepancy. Include empty, strided and partial
blocks where supported. For reductions, test cancellation and repeated runs.

Choose the output dtype from the **operation**. Writing fractional values into
an integer buffer can silently produce zeros. Derive the launch extent from the
actual device input, guard excess threads and synchronize before consuming results.

## Measure the decision

1. Measure startup and first use separately. Warm both paths and alternate their
   order on identical inputs. Retain the paired samples including slow runs.
2. Time wall-clock completion across the caller’s boundary. Include transfers,
   conversions and waits it pays for. Use device events to explain kernel time.
   For a resident pipeline, time the full chain and account for its entry and exit.
3. Report the environment, sizes, correctness limits, absolute times, variability
   and peak memory. If results vary with input size, locate the crossover with
   additional cases. If noise changes the decision, report it as inconclusive.
4. Recommend the smallest change that meets the caller’s target. Keep the CPU
   path when the accelerator loses. State which cases still need device tests.

For runnable diagnostics see [the paired OpenCL probe and CUDA simulator](references/diagnostics.md).
The examples use a synthetic vector operation. Measure the actual application
before claiming an improvement.
