# Generic rewrite guide — internal retro reference only

**This file is NOT read by seats and may contain track words.** It is a human-only aid for converting observed faults into reusable mandate language. Do not copy its track-specific examples into seat-facing mandates.

| Fault / wrong (track-specific) rewrite | Right (generic) rewrite |
|---|---|
| “Use SQLite with WAL for the plans table.” | “State acknowledged to a caller must survive a hard kill and restart.” |
| “Run stage 2 in isolated mode.” | “Use the required isolated environment for the final verification of each unit.” |
| “Do not both touch the plan module.” | “Every handoff names the files the receiver owns; never edit a file another seat owns.” |
| “Return `WorldError` for a late reservation.” | “For every rejected operation, report the requirement that failed and preserve the exact reproduction.” |
| “Use the simulator's priority field.” | “Derive behavior from the written requirements; never copy constants or behavior from hidden implementation details.” |
| “Retry the `/orders` call three times.” | “Retry only transient failures, use a bounded policy, and never convert an exhausted retry into success.” |
| “Sort the shipment rows by `created_at`.” | “Define ordering and tie-breaking explicitly, then test equal and boundary values.” |
| “Lock the inventory row before writing.” | “Protect shared state from concurrent updates and test simultaneous conflicting operations.” |
| “Reject more than 500 records.” | “Test the documented limit at the boundary, one below it and one above it; reject excess input clearly.” |
| “Show the dashboard's empty-orders panel.” | “Provide explicit loading, empty, success and error states for every user-visible data view.” |
| “Make the `/metrics` endpoint return in 100 ms.” | “Measure performance at the largest permitted workload, report the slowest result and retain margin under the limit.” |
| “Attach the stage 3 screenshot.” | “Attach reproducible evidence for each material claim, including the environment and the observed result.” |
| “Send the payment module's result to the ledger owner.” | “A handoff includes the complete requirements, changed files, evidence, open risks and a clear request for acceptance.” |
| “Restart Docker when the test runner exits 137.” | “Classify infrastructure failures separately, preserve logs, and retry only when the failure is plausibly transient.” |
| “Keep the booking record after the worker restarts.” | “Persist committed state across process restarts and verify recovery from a clean restart.” |
| “Do not call the simulator from the builder.” | “Keep implementation and independent verification separate; the builder must not control its own acceptance evidence.” |
| “Use the organizer's sample payload for the edge case.” | “Construct boundary and malformed-input cases from the requirements, not from examples or implementation artifacts.” |
| “Make the next-stage check pass too.” | “Verify each unit against its own requirements and confirm that later capabilities are not claimed prematurely.” |
| “Put the retry result in `evidence/state.md`.” | “Record decisions and recovery state in the designated durable evidence location so work can resume after interruption.” |
| “Ask the lead before changing the simulator adapter.” | “Escalate ownership conflicts before editing shared files; do not silently cross another seat's boundary.” |
| “Keep five builders from calling Groq together.” | “Bound concurrency to the capacity of shared dependencies and reduce parallel work when contention appears.” |
| “Return the same response for a duplicate `request_id`.” | “Define idempotency for repeated operations and verify behavior before and after a restart.” |
| “Check the dashboard in Chrome at 1280 pixels.” | “Verify user-facing behavior in a real supported environment and at representative narrow and wide viewport sizes.” |
| “Do not accept the proxy's 429 as a pass.” | “An errored or incomplete check is a failure or not checked; never report success without completed evidence.” |
| “Use the fallback key when Gemini times out.” | “Make dependency fallback explicit, bounded and observable; preserve the original failure and identify the path used.” |

## Review before adding a line

1. Does the sentence describe a repeatable behavior rather than a specific product or implementation?
2. Is it assigned to the seat that can actually perform or prevent that behavior?
3. Does it preserve a testable obligation without prescribing an unjustified technology?
4. Is it free of track identifiers, paths, field names, error codes and test ids?
5. Is it supported by a recorded fault, or clearly marked as an existing rule rather than a new lesson?
