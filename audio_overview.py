"""
NotebookLM Studio CLI — Feature 1: Audio Overview (Deep Dive, Long)

Generates a DEEP_DIVE / LONG audio overview for a USCG Station Toledo
federal construction contract analysis, targeting both project managers
and field superintendents.

Extracted from: https://github.com/teng-lin/notebooklm-py
  - AudioFormat.DEEP_DIVE = 1   (rpc/types.py)
  - AudioLength.LONG = 3        (rpc/types.py)
  - generate_audio()             (_artifacts.py)
  - wait_for_completion()        (_artifacts.py)
  - download_audio()             (_artifacts.py)
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

from notebooklm import NotebookLM
from notebooklm.rpc import RPCError
from notebooklm.rpc.types import AudioFormat, AudioLength


# ── Configuration ─────────────────────────────────────────────────────────

NOTEBOOK_ID = os.environ.get("NOTEBOOKLM_NOTEBOOK_ID", "")

AUDIO_FORMAT = AudioFormat.DEEP_DIVE   # int value: 1
AUDIO_LENGTH = AudioLength.LONG        # int value: 3
LANGUAGE = "en"

INSTRUCTIONS = (
    "Break down this federal construction contract for USCG Station Toledo from "
    "the perspective of an experienced contractor preparing to bid and execute. "
    "Cover: the full scope of repairs across all building systems (HVAC, "
    "electrical, structural, interior), the 539-day performance timeline and key "
    "milestones, critical contractor requirements including bonds, insurance, "
    "safety, and site coordination rules, prevailing wage obligations under the "
    "Davis-Bacon Act, the RFI and submittals process, and any high-risk or complex "
    "items that a contractor must plan for carefully. Speak to both a project "
    "manager and a field superintendent audience."
)

WAIT_TIMEOUT = 1800  # 30 minutes — LONG Deep Dive can take 15-30+ min
RETRY_DELAYS = [30, 60, 120]  # exponential backoff for rate limits
OUTPUT_DIR = Path("./output")


# ── Helpers ───────────────────────────────────────────────────────────────

def timestamped_filename() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"audio_overview_deep_dive_long_{ts}.mp4"


def file_size_mb(path: str) -> str:
    size_bytes = os.path.getsize(path)
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def print_summary(output_path: str) -> None:
    print()
    print("=" * 60)
    print(f"  ✓ Format:       Deep Dive")
    print(f"  ✓ Length:       Long")
    print(f"  ✓ Language:     English")
    print(f"  ✓ Instructions: {INSTRUCTIONS[:80]}...")
    print(f"  ✓ Output:       {output_path}")
    print(f"  ✓ File size:    {file_size_mb(output_path)}")
    print("=" * 60)
    print()


# ── Main ──────────────────────────────────────────────────────────────────

async def generate_audio_overview(notebook_id: str) -> None:
    async with NotebookLM() as client:

        # ── 1. SOURCE GUARD ───────────────────────────────────────────
        sources = await client.sources.list(notebook_id)
        if not sources:
            print("ERROR: No sources found in notebook. Add your contract documents first.")
            sys.exit(1)

        print(f"Found {len(sources)} source(s) in notebook. Proceeding...")

        # ── 2. GENERATE with RATE LIMIT RETRY ────────────────────────
        status = None
        for attempt, delay in enumerate(RETRY_DELAYS + [None], start=1):
            try:
                print(f"Requesting Audio Overview (attempt {attempt})...")
                status = await client.artifacts.generate_audio(
                    notebook_id=notebook_id,
                    source_ids=None,           # use all sources
                    language=LANGUAGE,
                    instructions=INSTRUCTIONS,
                    audio_format=AUDIO_FORMAT,  # DEEP_DIVE = 1
                    audio_length=AUDIO_LENGTH,  # LONG = 3
                )
                print(f"Generation started. task_id: {status.task_id}")
                break
            except RPCError as exc:
                if delay is None:
                    # Final attempt exhausted
                    print(f"ERROR: Rate limit exceeded after {len(RETRY_DELAYS)} retries.")
                    print(f"  Last error: {exc}")
                    sys.exit(1)
                print(f"  Rate-limited. Retrying in {delay}s... ({exc})")
                await asyncio.sleep(delay)

        if status is None:
            print("ERROR: generate_audio returned no status.")
            sys.exit(1)

        # ── 3. WAIT with TIMEOUT GUARD ────────────────────────────────
        print(f"Waiting up to {WAIT_TIMEOUT}s for generation to complete...")
        try:
            final = await client.artifacts.wait_for_completion(
                notebook_id=notebook_id,
                task_id=status.task_id,
                timeout=WAIT_TIMEOUT,
            )
        except TimeoutError:
            print(
                f"Generation timed out. Your task_id is: {status.task_id}\n"
                f"  Resume with: notebooklm artifact poll {status.task_id}\n"
                f"  Then download with: notebooklm download audio ./output.mp4"
            )
            sys.exit(1)

        if not final.is_complete:
            print(f"Generation did not complete successfully. Status: {final.status}")
            sys.exit(1)

        print("Generation complete!")

        # ── 4. DOWNLOAD with TIMESTAMPED OUTPUT ───────────────────────
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        filename = timestamped_filename()
        output_path = str(OUTPUT_DIR / filename)

        print(f"Downloading to {output_path}...")
        saved = await client.artifacts.download_audio(
            notebook_id=notebook_id,
            output_path=output_path,
        )

        # ── 5. POST-GENERATION SUMMARY ────────────────────────────────
        print_summary(saved)


def main() -> None:
    notebook_id = NOTEBOOK_ID
    if not notebook_id:
        if len(sys.argv) > 1:
            notebook_id = sys.argv[1]
        else:
            print("Usage: python audio_overview.py <notebook_id>")
            print("  or set NOTEBOOKLM_NOTEBOOK_ID env var")
            sys.exit(1)

    asyncio.run(generate_audio_overview(notebook_id))


if __name__ == "__main__":
    main()
