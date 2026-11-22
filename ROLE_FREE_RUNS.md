# Role-free ensemble rebuttal control

Use the same backbone/provider/endpoint and existing generation configuration as
the corresponding clinical-role run. Do not change decoding settings mid-comparison.
This control retains the dataset domain and literacy labels, domain-specific worker
count (3 infant care, 3 physical recovery, 4 mental health), proposal instructions,
output schema and topology. All workers receive the same generic question-editor
description and neutral names. It removes specialized worker personas; the shared
healthcare task context and synthesis/coordination instructions remain unchanged.

## Fast first comparison: Independent ensemble

Use all 30 very-low questions for each of the four backbones: 120 new revisions.
Compare with the **same-backbone clinical Independent** results. This holds the
candidate count and nominal n+1 call procedure fixed, testing the supplied clinical
role prompts. It is not a control for communication in Hybrid or Decentralized.
Both clinical and generic Independent runs use 4 calls for infant/physical questions
and 5 for mental-health questions, totaling 130 logical calls per 30-question run.
Prompts differ in length, so token use and cost are not equal by construction.
SDK retries are not counted in the workbook's logical-call field.

Windows PowerShell, from your repository root:

```powershell
git switch rebuttal-handoff
git pull --ff-only
.\.venv\Scripts\python.exe test_role_free.py

# Configure .env with the first backbone's existing provider/model/credentials.
# Check one question before running the full set.
.\.venv\Scripts\python.exe run_all_questions.py --level very_low --topology independent --role-free --limit 1
if ($LASTEXITCODE -ne 0) { throw "Pilot failed; inspect the error" }

.\.venv\Scripts\python.exe run_all_questions.py --level very_low --topology independent --role-free
if ($LASTEXITCODE -ne 0) { throw "Run incomplete; preserve partial output and inspect the error" }
```

Repeat the full-set command for each of the other three backbones after updating
and saving `.env`. Previously exported PowerShell environment variables override
`.env`; confirm the printed provider/model matches the intended backbone. Do not
put keys into shared logs, scripts, or Git. The current cloud machine has no
configured backend credentials; live runs require the team's configured machine.

Each successful full run must show `Successfully processed: 30 questions`. Outputs
are under `results/`, with `independent_role_free` in filenames and experiment IDs.
The original first 19 columns of `Final Results` are retained. Role-free workbooks
append `Agent Mode` and `Agent Count` in columns T and U. `Topology` stays
`independent`, so downstream evaluation must identify the condition from the mode
column or experiment ID instead of merging it with clinical Independent results.
The one-question pilot is a separate workbook; exclude it from the final 120 inputs.

If interrupted, preserve the partial workbook and use `--ids` for missing question
IDs. There is no automatic resume. Do not blindly rerun or overwrite successful
outputs. Frozen revisions should be passed to Amal without choosing by quality.

## Expand only if the team agrees to evaluate all topologies

`--role-free` also works with `centralized`, `decentralized`, `hybrid` and
`fully_connected`; it is rejected with `single_agent`. To cover all four factorial
topologies for the currently configured backbone:

```powershell
foreach ($topology in @("independent", "centralized", "decentralized", "hybrid")) {
    .\.venv\Scripts\python.exe run_all_questions.py --level very_low --topology $topology --role-free
    if ($LASTEXITCODE -ne 0) { throw "Incomplete run: $topology" }
}
```

Across four backbones this creates 480 revisions; it includes the 120 Independent
revisions, not an additional 480. Avoid duplicating completed Independent runs.
Consensus/voting/tie-breaking can lead to different actual call counts for adaptive
protocols. The primary fully-connected condition has a separate OpenAI fidelity
selector on unresolved ties; the factorial Decentralized condition does not.

## Handoff to evaluation

Send Amal the four complete Independent role-free workbooks (or the agreed expanded
set), this condition definition, exact recorded model/provider/run dates, and any
failures. Use the same downstream answering/judging protocol and original-question
reference as the clinical comparator. Report scenario-paired differences and
uncertainty, and assess fidelity under the same protocol for both conditions.
Do not claim performance, equal token cost, or clinical safety from implementation
tests. Historical-vs-new run dates and hosted model aliases remain limitations.
