# Recording the run

The video has to show the real run: Band Desktop (the room) and a WSL terminal, on one Windows laptop. This page is
the setup, a checklist for the minutes before pressing record, and how to line the timestamps from
`ops/tools/mark.sh` up with the video.

Everything about OBS below is from its standard menus; menu names move a little between versions, so if one is not
where this page says, use OBS's search or help, and write the right place here afterwards.

## Quick start (10 lines)

1. Install OBS Studio on **Windows** (not inside WSL). Plug the laptop in. Free about 20 GB on the drive you record to.
2. Settings, Audio: Desktop Audio **Disabled**, Mic/Aux **Disabled**. Settings, Video: 1920x1080 base and output, 30 FPS.
3. Settings, Output, Recording: format **mkv**, encoder x264 (or the GPU encoder if the list has one), CRF 23, and turn on automatic file splitting by time (30 minutes).
4. Scene `Full screen`: add a **Display Capture** of the screen where Band and the terminal will be. Do a 10-second test recording and play it.
5. Windows: sleep, screen off and screen lock set to **never** while plugged in (see "Keeping the recording alive").
6. Put a one-line clock in a corner terminal: `while true; do date '+%F %T %Z'; sleep 1; done`.
7. Close everything that is not needed. No key, token or `~/kota-secrets` file may be on screen. Turn on Do Not Disturb so no popup shows.
8. Press **Start Recording**, then at once in a terminal: `bash ops/tools/mark.sh <label> "REC START part1"`.
9. During the run mark what happens: `bash ops/tools/mark.sh <label> "lead sent task to builder"`.
10. At the end: `bash ops/tools/mark.sh <label> "REC STOP"`, then Stop Recording. `bash ops/tools/mark.sh <label> --video` gives the mark times inside the video.

## Setup in detail

### OBS output

| Setting | Value | Why |
|---|---|---|
| Output mode | Advanced (Simple also works) | Advanced has the file splitting option |
| Recording format | mkv | A crash or a power cut leaves a usable file. mp4 can be left unreadable. Remux afterwards: File, Remux Recordings |
| Encoder | x264, rate control CRF 23, preset veryfast; or NVENC / AMD / QuickSync if listed | Screen text compresses very well; the CPU is also running Docker and the proxy, so the hardware encoder is kinder when it exists |
| Automatic file splitting | by time, 30 minutes | Smaller files, and a bad file costs at most 30 minutes |
| Resolution / FPS | 1920x1080 / 30 | Readable terminal text, small files. 60 FPS adds nothing here |
| Audio | all sources disabled | No microphone, no desktop sound: nothing to leak, nothing to edit out |
| Hotkeys | Start and Stop Recording on keys you will not hit by accident | The OBS window need not be visible |

### Scenes

Two scenes are enough. Switch between them from the OBS window or with a hotkey; every switch is not worth a mark, but a
switch to the backup scene is.

- **`Full screen`** (main): one Display Capture of the monitor that holds Band Desktop and the WSL terminal. Simplest, shows everything, survives windows being moved.
- **`Window pair`** (backup): a Window Capture of Band Desktop and a Window Capture of the terminal, side by side. Use it if Display Capture shows a black picture (this happens on some laptops with two graphics chips: in the source's properties try another capture method, or run OBS on the other GPU in Windows graphics settings). Band Desktop runs inside WSL2 and appears as a WSLg window; if Window Capture cannot see it, use `Full screen`.

No text overlay is needed: the clock terminal in the corner shows the time and is also proof of wall time.

### Disk space for 6 hours

This is an estimate; the real rate depends on how much of the screen changes. Check after the 10-second test:
file size divided by 10 s times 21,600 s.

| Bitrate (screen with mostly text) | 6 hours |
|---|---|
| 2 Mbps (typical for terminals and a chat room) | about 5.4 GB |
| 6 Mbps (busy: scrolling logs, video playing) | about 16 GB |

Keep **20 GB free** on the Windows drive OBS writes to (Settings, Output, Recording Path; look at This PC in Windows
Explorer). The WSL disk is a different thing: Docker image builds and the proxy log write there while you record, so
check its free space too (`df -h ~`).

### Splitting and joining

- Automatic splitting (above) gives `part` files named by start time, for example `2026-12-19 06-10-00.mkv`, `2026-12-19 06-40-00.mkv`. Keep them all in one folder, outside the repository.
- Split by hand: Settings, Output, Recording, "Split recording file" hotkey, or Stop and Start. After a manual or automatic split the marks need a new `REC START partN` (see below), so the video time stays right.
- Cut a clip without re-encoding: `ffmpeg -ss 00:12:30 -i part1.mkv -t 90 -c copy clip.mkv` (ffmpeg inside WSL or on Windows).
- Join parts in order: write the file names into `list.txt` as `file 'part1.mkv'` lines, then `ffmpeg -f concat -safe 0 -i list.txt -c copy all.mkv`.

## Keeping the recording alive (sleep, lock, lid)

A laptop that goes to sleep stops everything: OBS stops writing, the WSL2 machine is paused, and the proxy, Docker and
Band's runtime lose their connections. **There is no way to record through a real sleep, and the run itself would be
damaged too.** So the job is to stop the sleep from happening.

Before pressing record (Windows 11 menus; Windows 10 is close):

1. Settings, System, Power: Screen and sleep: "When plugged in, turn off my screen after" **Never**; "put my device to sleep after" **Never**.
2. Control Panel, Power Options, "Choose what closing the lid does": **Do nothing** when plugged in. Leave the lid open anyway if the screen is being recorded.
3. Settings, Accounts, Sign-in options: "If you've been away, when should Windows require you to sign in again" **Never**. A lock screen records as a black picture. Screen saver off.
4. Or from a terminal as administrator: `powercfg /change standby-timeout-ac 0`, `powercfg /change monitor-timeout-ac 0`, `powercfg /change hibernate-timeout-ac 0`. (Undo later with the numbers you had before; `powercfg /query` shows them.)
5. Charger plugged in, and the power mode on "Best performance" or "Balanced" (not a battery saver).
6. Windows Update: pause updates for a week, so no restart in the middle of the run.

If the machine sleeps or restarts anyway: wake it, look at the run (the proxy may need `bash ops/proxy/status.sh`), start a **new**
OBS recording, put `REC START part2 after sleep` as a mark, and write the gap in `FACTORY.md` and the video description
(the video must not pretend there was none). Whether the run counts as still valid is B's call from the rules; do not
repair anything by hand.

## Checklist before pressing record

- [ ] Laptop plugged in; sleep, screen-off, lock and lid settings checked as above; updates paused
- [ ] 20 GB or more free on the recording drive; recording path points there
- [ ] OBS: audio sources disabled, 1080p, 30 FPS, mkv, file splitting on; a 10-second test recorded and played back (picture is not black, terminal text is readable)
- [ ] Display Capture is on the right monitor; Band Desktop and the terminal are both visible on it
- [ ] Clock terminal in a corner: `while true; do date '+%F %T %Z'; sleep 1; done`
- [ ] No key, token, account id or secret on screen; no file from `~/kota-secrets` open; nothing typed into OpenCode's own key prompt while recording
- [ ] Notifications off (Do Not Disturb); email, chat and browser tabs closed except what is needed
- [ ] Windows time is right (`date` in WSL and the Windows clock agree), because marks use the WSL clock
- [ ] `bash ops/run/preflight.sh <label>` ended `GO` (it asks about stay-awake)
- [ ] Second person (B) ready with a terminal for `mark.sh`; one terminal only for marks, kept away from the run's terminals

## Lining marks up with video time

`mark.sh` stamps each line with the laptop's clock, including the zone: `2026-12-19T06:12:41+06:00 lead sent task`.
OBS file times are not needed: the marks carry the offsets.

1. Immediately after pressing Start Recording, run `bash ops/tools/mark.sh <label> "REC START part1"`. This line is video time 00:00:00 (give or take about two seconds, the time it takes to switch windows and type).
2. When a recording file starts after a split or restart, make another mark that begins with `REC START`: `"REC START part2"`.
3. Mark the moments: `"run started"`, `"stage 1 claimed"`, `"first 429 from the proxy"`, `"seat stopped"`, and so on. Plain text, no secrets.
4. At the end, `"REC STOP"` and then Stop Recording.
5. `bash ops/tools/mark.sh <label> --video` lists each mark with `HH:MM:SS` from the latest `REC START` (that is the position in **that** part file). Marks outside a recording show `-`.

```
-         2026-12-19T06:05:10+06:00 preflight GO
00:00:00  2026-12-19T06:10:02+06:00 REC START part1
00:03:41  2026-12-19T06:13:43+06:00 dispatch pasted into the room
00:40:00  2026-12-19T06:50:02+06:00 REC START part2
```

Cross-check with the corner clock: pause the video on a mark, and the clock on screen should show the mark's time within a few seconds. If not,
the Windows and WSL clocks differ; trust the clock in the picture and correct the offset by hand.

`marks.log` is in the run folder, outside the result repository, and is not part of what gets submitted unless you copy it.
