# WSL notes

Short list of pitfalls. Add to it as we learn.

- `df` inside WSL reports the virtual disk's limit, not the space left on the Windows drive
  that holds it. Doctor shows both.
- WSL sees a little less memory than the `memory=` value in `.wslconfig`.
- After adding yourself to the `docker` group, run `wsl --shutdown` so it takes effect.
- With Docker Desktop, WSL integration must be switched on for the Ubuntu distribution itself.
- We target Ubuntu 24.04. Our run host has 26.04 and everything works; `doctor.sh` shows WARN, not FAIL.
- Playwright's `install --with-deps` calls `sudo` on its own and runs apt on every setup run.
- A script with CRLF endings fails with `bad interpreter`. Edit inside WSL.
- "Band" is two products. Ours is band.ai, formerly "Jam".
- OpenCode has two package names, `opencode-ai` and `@opencode/cli` (version 2). Band's
  documentation names the first.
- **OpenCode install.** `npm install -g opencode-ai` failed here with EBADPLATFORM errors for
  musl packages. The machine uses glibc, so the cause was probably the install script's own
  200 MB binary download not finishing; this is not confirmed. What worked:
  `npm uninstall -g opencode-ai; npm install -g opencode-linux-x64`, then
  `ln -sf "$(npm root -g)/opencode-linux-x64/bin/opencode" ~/.local/bin/opencode`.
  Version printed: 1.19.6. Ubuntu suggests `sudo snap install opencode`; do not use it.
- **Blank Band window in WSL.** The window showed "[WARN:COPY MODE]" and stayed blank. Setting
  `WEBKIT_DISABLE_DMABUF_RENDERER`, `WEBKIT_DISABLE_COMPOSITING_MODE` and `LIBGL_ALWAYS_SOFTWARE`
  did not change it. `wsl --shutdown` from PowerShell followed by a fresh start fixed it. Start
  Band with `GDK_BACKEND=x11 band-desktop`.
- **OpenCode keeps its login in** `~/.local/share/opencode/auth.json`. Any seat can read it. Use
  `opencode auth logout <provider>` when a key is no longer needed there.
- **Band's agent form can fail to load the model list** ("Band could not complete that action")
  while the runtime check passes. Set the model in `~/.config/opencode/opencode.jsonc`
  (`"model": "<provider>/<model>"`) and leave Band on "Always follow OpenCode's default".
- **Seats get only `PATH`** from the host environment by default (Advanced, Environment
  allowlist). Keys in shell variables do not reach them.
- A key shown in a screenshot or left on the clipboard is exposed. Overwrite the clipboard after
  pasting a key, and take no screenshots while one is visible.
