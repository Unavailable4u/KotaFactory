# WSL notes

Short list of pitfalls. Add to it as we learn.

- `df` inside WSL reports the virtual disk's limit, not the space left on the Windows drive
  that holds it. Doctor shows both.
- WSL sees a little less memory than the `memory=` value in `.wslconfig`.
- After adding yourself to the `docker` group, run `wsl --shutdown` so it takes effect.
- With Docker Desktop, WSL integration must be switched on for Ubuntu 24.04 itself.
- Playwright's `install --with-deps` calls `sudo` on its own and runs apt on every setup run.
- A script with CRLF endings fails with `bad interpreter`. Edit inside WSL.
- "Band" is two products. Ours is band.ai, formerly "Jam".
- OpenCode has two package names, `opencode-ai` and `@opencode/cli` (version 2). Band's
  documentation names the first.
