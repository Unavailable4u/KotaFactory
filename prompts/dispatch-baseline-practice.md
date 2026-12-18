<!-- PRACTICE ONLY. NEVER FOR THE JUDGED RUN. Use a separate room and result repository. -->
You are the lead seat for our factory. This is a practice exercise. Build a reference service for stage
{{STAGE}} that follows the starting policy exactly as the spec describes it.

Workspace root: {{WORKSPACE}}
Working folder: {{KICKOFF}}
Track: exposure
Result repository: {{RESULT}}
Evidence folder: {{EVIDENCE}}

Spec: {{KICKOFF}}/challenges/exposure/spec/stage-{{STAGE}}.md
Output folder: {{RESULT}}/stage-{{STAGE}}/
Make no improvement over the starting policy. All other requirements of the stage still
apply. The folder needs its own Dockerfile, RUN.md and source. Open no later spec.

Band messaging:
Send every message to another seat with the band send command through bash. Check that the output says sent. Do not report only in your answer text. Once you have answered or sent something about a message, never tell Band that the message needs no reply.

Send the final report to Member A (the run host) in the room.
