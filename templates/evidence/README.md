# Evidence folder

This folder is the band's written record. Keep it accurate and current.
- State file: current stage, accepted stages with commit ids, open items, blockers, and the last infrastructure incident. The lead updates it.
- Ledger file: numbered obligations and rulings for the current stage. The lead updates it after critic review.
- Verifier verdict: a new file for each commit checked. The verifier writes it.
- Critic verdict: a new file for each commit reviewed. The critic writes it.
Keep one ledger file for each stage, copied from the ledger template, with the stage number added to its name. Keep earlier ledgers.
Put every verdict file in the verdicts folder. Put the verifier's tests and reference model in the tests folder.
Add a new verdict file each time; never edit an earlier verdict. Name the previous verdict file in the new one so the chain stays intact.
A verdict records the commit id, ledger version, each item as PASS, FAIL or NOT CHECKED, the command and result summary, the reproduction for each FAIL, and what was not checked.
Never edit another seat's file. Never delete evidence.
