#!/usr/bin/env python3
"""Pick a start time for the final run so no model pool runs dry in the middle.

You give it what is left in each daily pool (from the last probe and the usage report) and what the whole run is
expected to need. It tries start times over the next two days, replays the run minute by minute against the daily
resets, and prints the best start in Dhaka time with the headroom left in each pool.

Pools (units in brackets) and their daily reset, verified in ops/keys/reset-times.md:
  gemini-3.1-flash-lite   [requests]  midnight Pacific time (Gemini), per Google project
  gemini-3.5-flash-lite   [requests]  midnight Pacific time (Gemini), per Google project
  gpt-oss-120b            [tokens]    00:00 UTC (Cloudflare Workers AI Neurons)

The run is assumed to use each pool evenly over --hours. Real runs are bursty, so keep the reserve. When a pool runs
dry the proxy falls back to another model, so "no" here means "the fallback will carry load", not "the run stops".
Unused capacity does not carry over a reset: the pool is refilled to its daily size, not topped up.

Example (what is left now, and what the run needs):
  python3 ops/keys/start-planner.py --now 2026-12-19T03:30 --hours 6 \\
      --gemini31-left 2500 --gemini31-need 1200 \\
      --gemini35-left 2800 --gemini35-need 800 \\
      --gptoss-left 2400000 --gptoss-need 3000000

Where the numbers come from: `python3 ops/proxy/usage_report.py` shows what the proxy has used; subtract it from the
daily size. Gemini and Cloudflare do not report what is left, so "left" is always an estimate. Names and counts only:
no keys in the arguments.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys

try:
    from zoneinfo import ZoneInfo
except ImportError:  # very old Python
    ZoneInfo = None  # type: ignore

UTC = dt.timezone.utc
WARNINGS: list[str] = []


def zone(name: str, fixed_hours: int) -> dt.tzinfo:
    """A time zone by name; a fixed offset (with a warning) if the zone database is missing."""
    if ZoneInfo is not None:
        try:
            return ZoneInfo(name)
        except Exception:  # no tzdata installed
            pass
    WARNINGS.append(
        f"time zone database not found: using a fixed UTC{fixed_hours:+d} for {name}"
        + (" (Pacific daylight time would be UTC-7: the Gemini reset is then one hour earlier in Dhaka)" if "Los_Angeles" in name else "")
    )
    return dt.timezone(dt.timedelta(hours=fixed_hours))


DHAKA = zone("Asia/Dhaka", 6)
PACIFIC = zone("America/Los_Angeles", -8)


def next_midnight_after(t: dt.datetime, tz: dt.tzinfo) -> dt.datetime:
    """The first local midnight in tz strictly after t, as an aware UTC time."""
    local = t.astimezone(tz)
    day = local.date() + dt.timedelta(days=1)
    # Build the next midnight from calendar fields, so a daylight saving change cannot shift it.
    return dt.datetime(day.year, day.month, day.day, tzinfo=tz).astimezone(UTC)


def resets_between(start: dt.datetime, end: dt.datetime, tz: dt.tzinfo) -> list[dt.datetime]:
    out = []
    t = next_midnight_after(start, tz)
    while t <= end:
        out.append(t)
        t = next_midnight_after(t, tz)
    return out


class Pool:
    def __init__(self, name: str, unit: str, left: float, need: float, daily: float, tz: dt.tzinfo, reset_label: str):
        self.name, self.unit, self.left, self.need, self.daily = name, unit, left, need, daily
        self.tz, self.reset_label = tz, reset_label

    def headroom(self, now: dt.datetime, start: dt.datetime, minutes: float) -> float:
        """The lowest level the pool reaches during the run (can be negative: the pool would be short)."""
        end = start + dt.timedelta(minutes=minutes)
        rate = self.need / minutes  # units per minute

        def used(a: dt.datetime, b: dt.datetime) -> float:
            lo, hi = max(a, start), min(b, end)
            return rate * max(0.0, (hi - lo).total_seconds() / 60.0)

        level, since = self.left, now
        lowest = None
        for r in resets_between(now, end, self.tz):
            if r > start:  # a pool that refills before the run starts is not touched by it
                v = level - used(since, r)
                lowest = v if lowest is None else min(lowest, v)
            level, since = self.daily, r  # refilled to the daily size, not topped up
        v = level - used(since, end)
        return v if lowest is None else min(lowest, v)


def fmt(t: dt.datetime) -> str:
    return t.astimezone(DHAKA).strftime("%a %d %b %H:%M") + " Dhaka"


def parse_when(text: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"cannot read the time '{text}' (use 2026-12-19T06:30 or with an offset such as +06:00)")
    return t.replace(tzinfo=DHAKA) if t.tzinfo is None else t


def candidates(now: dt.datetime, hours: float, span_hours: float, pools: list[Pool], after_reset_min: int, latest: dt.datetime | None):
    """Every 15 minutes from now, plus a few minutes after each daily reset."""
    first = now + dt.timedelta(minutes=1)
    step = dt.timedelta(minutes=15)
    base = first.replace(second=0, microsecond=0)
    base += dt.timedelta(minutes=(15 - base.minute % 15) % 15)
    horizon = now + dt.timedelta(hours=span_hours)
    out = {base + step * i for i in range(int(span_hours * 4) + 1) if base + step * i <= horizon}
    for p in pools:
        for r in resets_between(now, horizon, p.tz):
            out.add(r + dt.timedelta(minutes=after_reset_min))
    out.add(first.replace(second=0, microsecond=0))
    out = {c for c in out if c > now and c <= horizon}
    if latest is not None:
        out = {c for c in out if c + dt.timedelta(hours=hours) <= latest}
    return sorted(out)


def evaluate(now, start, hours, pools):
    rows = []
    for p in pools:
        h = p.headroom(now, start, hours * 60)
        rows.append((p, h))
    return rows


def plan(now, hours, pools, reserve, span_hours, after_reset_min, latest):
    """Return (chosen start, all rows) or None if there are no candidates."""
    cands = candidates(now, hours, span_hours, pools, after_reset_min, latest)
    if not cands:
        return None
    scored = []
    for c in cands:
        rows = evaluate(now, c, hours, pools)
        # fraction of the need that is left spare; negative when short
        worst = min(h / p.need for p, h in rows)
        scored.append((c, rows, worst))
    ok = [s for s in scored if s[2] >= reserve]
    # none acceptable: the most spare, then the earliest (start times are unique, so rows are never compared)
    best = min((-w, c, r) for c, r, w in scored)
    chosen = ok[0] if ok else (best[1], best[2], -best[0])
    return chosen, scored, bool(ok)


def build_pools(a) -> list[Pool]:
    pools = []
    if a.gemini31_need > 0:
        pools.append(Pool("gemini-3.1-flash-lite", "requests", a.gemini31_left, a.gemini31_need, a.gemini_daily, PACIFIC, "midnight Pacific"))
    if a.gemini35_need > 0:
        pools.append(Pool("gemini-3.5-flash-lite", "requests", a.gemini35_left, a.gemini35_need, a.gemini_daily, PACIFIC, "midnight Pacific"))
    if a.gptoss_need > 0:
        pools.append(Pool("gpt-oss-120b", "tokens", a.gptoss_left, a.gptoss_need, a.gptoss_daily, UTC, "00:00 UTC"))
    return pools


def num(x: float, unit: str) -> str:
    return f"{x/1e6:.2f}M {unit}" if unit == "tokens" else f"{x:,.0f} {unit}"


def report(now, hours, pools, result, reserve, a) -> int:
    chosen, scored, met = result
    start, rows, worst = chosen
    end = start + dt.timedelta(hours=hours)
    print(f"Now:          {fmt(now)}")
    print(f"Run length:   {hours:g} hours, pools used evenly")
    print("Next resets:")
    seen = set()
    for p in pools:
        for r in resets_between(now, now + dt.timedelta(hours=a.span_hours), p.tz)[:2]:
            slot = (p.reset_label, r)
            if slot not in seen:
                seen.add(slot)
                print(f"  {fmt(r)}   {p.reset_label}")
    print()
    head = "BEST START" if met else "BEST START (no start keeps the reserve: this is the least bad)"
    print(f"{head}: {fmt(start)}   (run ends about {fmt(end)})")
    print(f"{'pool':<24}{'left now':>16}{'run needs':>16}{'lowest level':>16}{'spare':>8}")
    for p, h in rows:
        mark = "" if h >= reserve * p.need else "   <-- below reserve" if h >= 0 else "   <-- SHORT: fallback will carry it"
        print(f"{p.name:<24}{num(p.left, p.unit):>16}{num(p.need, p.unit):>16}{num(h, p.unit):>16}{h / p.need:>7.0%}{mark}")
    print(f"(reserve asked for: {reserve:.0%} of the need left spare)")
    # the earliest start that needs no fallback at all, when the reserve forced a later one
    nofall = next((s for s in scored if s[2] >= 0), None)
    if nofall is not None and nofall[0] < start:
        print(f"\nEarliest start with no pool short (spare 0% or more, but under the reserve): {fmt(nofall[0])}, "
              f"lowest spare {nofall[2]:.0%}")
    # compare with starting right away
    first = scored[0]
    if first[0] != start:
        fr = ", ".join(f"{p.name} {h / p.need:.0%}" for p, h in first[1])
        print(f"\nStarting at {fmt(first[0])} instead would leave: {fr}")
    for p in pools:
        if p.unit == "requests":
            rpm = p.need / (hours * 60)
            cap = a.gemini_rpm * a.gemini_projects
            if rpm > 0.5 * cap:
                print(f"warning: {p.name} averages {rpm:.1f} requests a minute; the key pool allows about {cap:.0f} "
                      f"({a.gemini_projects} projects x {a.gemini_rpm:g}). Bursts will hit it: lengthen --hours or expect 429s.")
    for w in WARNINGS:
        print(f"warning: {w}")
    return 0 if met else 1


def selftest() -> int:
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name)
        ok = ok and cond

    now = dt.datetime(2026, 12, 19, 3, 30, tzinfo=DHAKA)

    class A:  # a stand-in for the parsed arguments
        gemini_daily, gptoss_daily = 3000, 3_600_000

    # 1. plenty everywhere: start at once
    pools = [Pool("g", "requests", 2800, 1000, 3000, PACIFIC, "p"), Pool("c", "tokens", 3_000_000, 2_000_000, 3_600_000, UTC, "u")]
    r = plan(now, 6, pools, 0.2, 48, 10, None)
    check("full pools: start within 15 minutes", r and r[0][0] - now <= dt.timedelta(minutes=16) and r[2])
    # 2. Cloudflare pool nearly empty, resets 06:00 Dhaka (00:00 UTC): start just after the reset
    pools = [Pool("c", "tokens", 100_000, 2_000_000, 3_600_000, UTC, "u")]
    r = plan(now, 6, pools, 0.2, 48, 10, None)
    check("empty pool: start right after 06:00 Dhaka",
          r and r[2] and dt.datetime(2026, 12, 19, 6, 0, tzinfo=DHAKA) <= r[0][0] <= dt.datetime(2026, 12, 19, 6, 30, tzinfo=DHAKA))
    # 3. a run that needs more than the pool left plus one full refill cannot get the reserve: reported, not hidden
    pools = [Pool("c", "tokens", 3_000_000, 8_000_000, 3_600_000, UTC, "u")]
    r = plan(now, 6, pools, 0.2, 48, 10, None)
    check("need above what one refill can cover: no start meets the reserve", r and not r[2])
    # 4. the Pacific reset is 14:00 Dhaka in December
    p = Pool("g", "requests", 0, 1, 3000, PACIFIC, "p")
    r1 = resets_between(now, now + dt.timedelta(hours=24), p.tz)[0].astimezone(DHAKA)
    if ZoneInfo is not None and not WARNINGS:
        check("Pacific midnight in December is 14:00 Dhaka", (r1.hour, r1.minute) == (14, 0))
    # 5. headroom arithmetic: 1000 left, run of 600 uses 600, no reset inside
    q = Pool("x", "requests", 1000, 600, 3000, UTC, "u")
    s = dt.datetime(2026, 12, 19, 7, 0, tzinfo=DHAKA)  # 01:00 UTC, run ends 07:00 UTC, no UTC midnight inside
    check("headroom 1000 - 600 = 400", abs(q.headroom(s - dt.timedelta(minutes=5), s, 360) - 400) < 1e-6)
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Pick the best start time (Dhaka time) for the final run from what is left in each daily pool.",
        epilog="Exit code: 0 = a start keeps the reserve; 1 = none does (the least bad is printed); 2 = bad input.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--hours", type=float, default=6.0, help="expected length of the run in hours (default 6)")
    ap.add_argument("--now", help="the time to plan from, e.g. 2026-12-19T03:30 (no zone means Dhaka). Default: the clock")
    ap.add_argument("--latest", help="the run must be finished by this time (same format), e.g. 2026-12-20T20:00")
    ap.add_argument("--reserve", type=float, default=0.25, help="spare capacity wanted, as a fraction of each pool's need (default 0.25)")
    ap.add_argument("--span-hours", type=float, default=48.0, help="how far ahead to look for a start (default 48)")
    ap.add_argument("--after-reset-min", type=int, default=10, help="minutes after a reset to also try a start (default 10)")
    ap.add_argument("--gemini31-left", type=float, default=0, help="requests left today, gemini-3.1-flash-lite, all projects together")
    ap.add_argument("--gemini31-need", type=float, default=0, help="requests the run needs from gemini-3.1-flash-lite")
    ap.add_argument("--gemini35-left", type=float, default=0, help="requests left today, gemini-3.5-flash-lite")
    ap.add_argument("--gemini35-need", type=float, default=0, help="requests the run needs from gemini-3.5-flash-lite")
    ap.add_argument("--gptoss-left", type=float, default=0, help="prompt+completion tokens left today on Cloudflare gpt-oss-120b, all accounts together")
    ap.add_argument("--gptoss-need", type=float, default=0, help="tokens the run needs from gpt-oss-120b")
    ap.add_argument("--gemini-daily", type=float, default=3000, help="daily size of one Gemini model pool: 500 per project x 6 projects (default 3000)")
    ap.add_argument("--gptoss-daily", type=float, default=3_600_000, help="daily size of the gpt-oss pool in tokens: about 180 steps of 20k (default 3,600,000)")
    ap.add_argument("--gemini-rpm", type=float, default=14, help="requests a minute per Gemini project (default 14)")
    ap.add_argument("--gemini-projects", type=int, default=6, help="number of Gemini projects (default 6)")
    ap.add_argument("--selftest", action="store_true", help="run the built-in checks and exit")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()
    if a.hours <= 0 or a.reserve < 0 or a.span_hours <= 0:
        print("error: --hours and --span-hours must be positive, --reserve not negative", file=sys.stderr)
        return 2
    pools = build_pools(a)
    if not pools:
        print("error: give at least one need, e.g. --gptoss-need 3000000 --gptoss-left 2400000 (see --help)", file=sys.stderr)
        return 2
    if any(p.left < 0 for p in pools):
        print("error: a --*-left value is negative", file=sys.stderr)
        return 2
    try:
        now = parse_when(a.now) if a.now else dt.datetime.now(UTC)
        latest = parse_when(a.latest) if a.latest else None
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    result = plan(now.astimezone(UTC), a.hours, pools, a.reserve, a.span_hours, a.after_reset_min, latest)
    if result is None:
        print("error: no start time fits before --latest; shorten --hours or move --latest", file=sys.stderr)
        return 2
    return report(now.astimezone(UTC), a.hours, pools, result, a.reserve, a)


if __name__ == "__main__":
    sys.exit(main())
