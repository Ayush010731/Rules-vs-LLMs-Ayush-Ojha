"""Run B locally. No packages or credentials required in offline mode."""

import argparse, os, sys, unittest
from pathlib import Path
from project_b.benchmark import run
from project_b.report import render

if __name__ == "__main__":
    os.chdir(Path(__file__).parent)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live", type=int, default=0, help="Maximum additional Gemini responses"
    )
    parser.add_argument("--rate", type=float, default=0.10)
    parser.add_argument(
        "--hourly", type=float, default=0.05, help="Assumed worker USD per hour"
    )
    args = parser.parse_args()
    if not (0 < args.rate <= 0.25 and args.hourly >= 0 and args.live >= 0):
        parser.error("Invalid arguments")
    tests = unittest.defaultTestLoader.loadTestsFromName("project_b.test_b")
    if not unittest.TextTestRunner().run(tests).wasSuccessful():
        sys.exit(1)
    print("Fitting and evaluating on the NYC snapshot...", flush=True)
    x = run(args.live, args.rate)
    render(x, args.hourly)
    print(
        "Hybrid:",
        x["summary"]["detected"],
        "/",
        x["batches"] * 12,
        "dirty batches detected;",
        x["summary"]["false"],
        "/",
        x["batches"],
        "controls alerted.",
    )
    print("Gemini evidence:", x["live"]["calls"], "/", x["batches"] * 13)
    print("Open Dashboard_B.html and RESULTS_B.md")
