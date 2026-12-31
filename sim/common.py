# SPDX-License-Identifier: MIT
"""Shared helpers for the simulators: a check recorder and a log writer."""
import os


class Lab:
    def __init__(self, out, name):
        self.out, self.name = out, name
        os.makedirs(out, exist_ok=True)
        self.checks = []
        self.lines = []

    def log(self, msg=""):
        self.lines.append(msg)

    def check(self, cid, title, passed, detail=""):
        self.checks.append({"id": cid, "title": title, "passed": bool(passed), "detail": detail,
                            "evidence": f"results/sim/{self.name}.log"})
        self.log(f"  [{'PASS' if passed else 'FAIL'}] {title} - {detail}")

    def save(self):
        with open(os.path.join(self.out, f"{self.name}.log"), "w") as fh:
            fh.write("\n".join(self.lines) + "\n")
        return self.checks
