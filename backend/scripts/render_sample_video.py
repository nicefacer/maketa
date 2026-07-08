"""
CLI: prove the video pipeline renders one playable file end-to-end.

    cd backend
    python scripts/render_sample_video.py           # render + validate only
    python scripts/render_sample_video.py --post     # also post via Postiz
"""
import argparse
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from video_engine.sample import render_sample  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post", action="store_true", help="Also post the sample via Postiz")
    ap.add_argument("--voice", default=None, help="edge-tts voice id")
    args = ap.parse_args()

    report = asyncio.run(render_sample(voice_id=args.voice, post=args.post))
    print(json.dumps(report, indent=2, default=str))
    sys.exit(0 if report.get("success") else 1)


if __name__ == "__main__":
    main()
