"""Check the rendered submission texts against their length budgets and write the counts files.

    python -I check_budget.py DIR

Form text: summary <= 2,000 characters and "what has been built" <= 1,500 (secondhand limits; confirm on the
dashboard). Video script: narration read at 150 words a minute must fit the 3:00 cap, and no beat may need
more than 165 words a minute (a speaker cannot keep that pace on camera).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def main() -> int:
    d = Path(sys.argv[1])
    bad: list[str] = []

    form = d / "2026-11-16-form-text.md"
    if form.exists():
        t = form.read_text(encoding="utf-8")

        def section(h: str) -> str:
            m = re.search(
                r"^## " + re.escape(h) + r".*?\n\n(.*?)(?=^## )",
                t,
                re.DOTALL | re.MULTILINE,
            )
            if not m:
                raise ValueError(f"section not found: {h}")
            return m.group(1).strip()

        s, b = (
            section("Solution summary"),
            section("What has been built during the challenge"),
        )
        out = f"summary: {len(s)} characters (limit 2000)\nbuilt: {len(b)} characters (limit 1500)\n"
        (d / "form-text-counts.txt").write_text(out, encoding="utf-8")
        print(out, end="")
        if len(s) > 2000:
            bad.append("summary over 2000 characters")
        if len(b) > 1500:
            bad.append("built over 1500 characters")

    script = d / "2026-11-16-video-script.md"
    if script.exists():
        t = script.read_text(encoding="utf-8")
        total = 0
        lines: list[str] = []
        for beat in re.split(r"^### ", t, flags=re.MULTILINE)[1:]:
            head = beat.splitlines()[0]
            vo = " ".join(
                ln[4:].strip() for ln in beat.splitlines() if ln.startswith("VO:")
            )
            words = len(re.findall(r"[A-Za-z0-9'%.,]+", vo))
            m = re.match(r"(\d+):(\d+)-(\d+):(\d+)", head)
            if not m:
                continue
            dur = (int(m[3]) * 60 + int(m[4])) - (int(m[1]) * 60 + int(m[2]))
            wpm = words / dur * 60
            total += words
            lines.append(f"{head:<34} {words:>3} words in {dur:>2}s -> {wpm:>4.0f} wpm")
            if wpm > 165:
                bad.append(f"beat '{head}' needs {wpm:.0f} wpm (max 165)")
        lines.append(
            f"TOTAL narration: {total} words; at 150 wpm = {total / 150 * 60:.0f}s of speech in a 180s video"
        )
        if total / 150 * 60 > 175:
            bad.append("narration does not fit the 3:00 cap with room to breathe")
        (d / "video-script-timing.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        print("\n".join(lines))

    if bad:
        print("BUDGET FAILED:\n  " + "\n  ".join(bad), file=sys.stderr)
        return 1
    print("budgets ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
