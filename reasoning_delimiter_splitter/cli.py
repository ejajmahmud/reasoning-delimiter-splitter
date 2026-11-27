"""CLI for Reasoning Delimiter Splitter."""
import argparse
import json
from .core import ReasoningDelimiterSplitter


def main():
    parser = argparse.ArgumentParser(description="Reasoning Delimiter Splitter CLI")
    parser.add_argument("--chunks", nargs="+", required=True, help="Token chunks")
    args = parser.parse_args()

    splitter = ReasoningDelimiterSplitter()
    deltas = []
    for c in args.chunks:
        for d in splitter.feed(c):
            deltas.append({"channel": d.channel, "text": d.text})
    for d in splitter.flush():
        deltas.append({"channel": d.channel, "text": d.text})
    print(json.dumps({"deltas": deltas, "totals": splitter.totals}, indent=2))


if __name__ == "__main__":
    main()
