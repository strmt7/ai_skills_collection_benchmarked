import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import fc from "fast-check";

const contractBytes = readFileSync(new URL("./inventory-contract.json", import.meta.url));
const contract = JSON.parse(contractBytes);
const capacity = contract.initial_availability;
const products = contract.input_domain.products;
const { minimum, maximum } = contract.input_domain.requested_units;
const seed = 60319;
const budget = 120;
const defects = [
  "write-on-rejection",
  "accept-over-release",
  "reject-exact-fit",
  "accept-zero",
  "change-wrong-product",
  "expose-live-snapshot",
];

class Inventory {
  constructor(defect) {
    this.available = { ...capacity };
    this.defect = defect;
  }

  snapshot() {
    return this.defect === "expose-live-snapshot" ? this.available : { ...this.available };
  }

  apply({ operation, product, units }) {
    if (units <= 0) return this.defect === "accept-zero" && units === 0;
    const available = this.available[product];
    if (operation === "reserve") {
      if (units > available) {
        if (this.defect === "write-on-rejection") this.available[product] -= units;
        return false;
      }
      if (this.defect === "reject-exact-fit" && units === available) return false;
      const affected = this.defect === "change-wrong-product" ? products.find((key) => key !== product) : product;
      this.available[affected] -= units;
    } else {
      if (units > capacity[product] - available && this.defect !== "accept-over-release") return false;
      this.available[product] += units;
    }
    return true;
  }
}

function snapshotFromEvents(events) {
  return Object.fromEntries(products.map((product) => [
    product,
    capacity[product] + events.filter((event) => event.product === product).reduce((sum, event) => sum + event.delta, 0),
  ]));
}

function checkSequence(inventory, operations) {
  const history = [];
  assert.deepEqual(inventory.snapshot(), snapshotFromEvents(history), "initial availability");
  for (const action of operations) {
    const oldSnapshot = inventory.snapshot();
    const expectedBefore = snapshotFromEvents(history);
    const delta = action.operation === "reserve" ? -action.units : action.units;
    const proposed = expectedBefore[action.product] + delta;
    const accepted = action.units > 0 && proposed >= 0 && proposed <= capacity[action.product];
    if (accepted) history.push({ product: action.product, delta });
    assert.equal(inventory.apply(action), accepted, "operation outcome");
    assert.deepEqual(oldSnapshot, expectedBefore, "earlier snapshot");
    assert.deepEqual(inventory.snapshot(), snapshotFromEvents(history), "available stock");
  }
}

const operations = fc.array(fc.record({
  operation: fc.constantFrom("reserve", "release"),
  product: fc.constantFrom(...products),
  units: fc.integer({ min: minimum, max: maximum }),
}), { minLength: 1, maxLength: contract.input_domain.maximum_operations_per_case });
const property = (defect) => fc.property(operations, (sequence) => checkSequence(new Inventory(defect), sequence));

const correct = fc.check(property(), { seed, numRuns: budget });
assert(!correct.failed && !correct.interrupted && correct.numRuns === budget);
const qualifiedDefects = {};
for (const defect of defects) {
  const original = fc.check(property(defect), { seed, numRuns: budget });
  assert(original.failed && !original.interrupted && original.counterexamplePath !== null, defect);
  const replay = fc.check(property(defect), {
    seed: original.seed, path: original.counterexamplePath, endOnFailure: true, numRuns: budget,
  });
  assert(replay.failed && !replay.interrupted, defect);
  assert.deepEqual(replay.counterexample, original.counterexample, defect);
  assert.equal(replay.errorInstance.message, original.errorInstance.message, defect);
  qualifiedDefects[defect] = {
    seed: original.seed,
    counterexample_path: original.counterexamplePath,
    counterexample: original.counterexample[0],
    runs_before_failure: original.numRuns,
    accepted_shrinks: original.numShrinks,
    failed_check: original.errorInstance.message.split("\n")[0],
  };
}

const witness = [{ operation: "reserve", product: "red", units: 1 }];
checkSequence(new Inventory(), witness);
checkSequence(new Inventory(), witness);
const reused = new Inventory();
checkSequence(reused, witness);
assert.throws(() => checkSequence(reused, witness), { message: /initial availability/ });

console.log(JSON.stringify({
  schema_version: 1,
  contract_sha256: createHash("sha256").update(contractBytes).digest("hex"),
  node_version: process.versions.node,
  seed,
  correct_cases: correct.numRuns,
  defect_controls: qualifiedDefects,
  fresh_state_checks: 2,
  shared_state_rejected: true,
  counted_model_trials: 0,
}, null, 2));
