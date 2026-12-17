# Dispatch renderer

    bash ops/prompts/render-dispatch.sh <template> <label> [stage]

Needs `$KOTA_RUNS/<label>/run.json` (created by P-A06). Paths come from `KOTA_HOME` and
`KOTA_RUNS`; the venv is expected at `$KOTA_HOME/.venv`. Stage is required for
`dispatch-exposure-per-stage.md` and `dispatch-baseline-practice.md`.
The baseline template is for practice only, never the judged run.
