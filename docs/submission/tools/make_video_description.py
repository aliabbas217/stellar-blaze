"""Write the video description (YouTube or Vimeo text) from the rendered video script.

    python -I make_video_description.py DIR

The transcript is the narration lines of the rendered script, so the words on the page and the words in the video cannot
diverge. The attribution block carries what the data licences ask for (Open-Meteo CC BY 4.0, ECMWF CC-BY-4.0, IEM, Natural
Earth). The demo URL is fixed; a private repository has no link to print. `lint_claims.py --final` fails on any unresolved placeholder.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def main() -> int:
    d = Path(sys.argv[1])
    script = (d / "2026-11-16-video-script.md").read_text(encoding="utf-8")
    beats = re.split(r"^### ", script, flags=re.MULTILINE)[1:]
    transcript: list[str] = []
    for b in beats:
        head = b.splitlines()[0].strip()
        vo = " ".join(ln[4:].strip() for ln in b.splitlines() if ln.startswith("VO:"))
        if vo:
            transcript.append(f"{head.split(' ', 1)[0]}  {vo}")
    text = f"""Stellar Blaze: a checked, worker-first heat plan for UAE outdoor workers (Future Health Digital Innovation Challenge, Challenge 07)

Heat stops work in the UAE on a legal clock. Stellar Blaze turns tomorrow's forecast into a work-and-rest plan, checked against the law and built around the worker, and every number comes with its receipt.

Try it (no login): https://web.thankfulmeadow-500a93e1.francecentral.azurecontainerapps.io/en
Repository: private repository; access for the organisers on request.

What you will see: the summer-2026 replay at Abu Dhabi airport, scored against station observations (a derived heat-stress truth); the supervisor's plan and the law checker; the worker's one-sign view in Urdu (machine-translated, awaiting native review); and the governance refusal when an employer asks for a worker's health data. Real weather and forecasts; the crew is simulated and labelled.

Transcript
{chr(10).join(transcript)}

Data and credits
Forecast archives: Open-Meteo (CC BY 4.0), from ECMWF IFS and AIFS and NOAA GFS. Observations: Iowa Environmental Mesonet, Iowa State University. Production forecast path: ECMWF Open Data (CC-BY-4.0). Coastline: Made with Natural Earth. Fonts: Archivo, IBM Plex Mono and Noto families (SIL Open Font License). Not clinically reviewed; the zone engine is aligned with ADOSH-SF CoP 11.0, not certified.
"""
    (d / "video-description.md").write_text(text, encoding="utf-8", newline="")
    print(
        f"video description written: {len(text)} characters, {len(transcript)} transcript lines"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
