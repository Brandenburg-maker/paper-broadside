#!/usr/bin/env python3
"""Check AgentBoard's resumed-task metric record without running an LLM.

The script reads eval_main.py and SummaryLogger from the fixed git commit.
Only external services and heavyweight presentation dependencies are stubbed:
the real main(), skip branch, argument parser, and log_run_result run.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import yaml


COMMIT = "bb7255e2daf1989069a186dad9e53f70680961db"
SHA256 = {
    "agentboard/eval_main.py": "287562667ceedd26f7faddecc76cbb87414eac736c7fd4be1fead7698bd28237",
    "agentboard/utils/logging/logger.py": "3c3fe61780970182ce01f7c274b76666131eaa467715fc8c36031c4043c9005e",
}


def git_blob(repo: Path, relpath: str) -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{COMMIT}:{relpath}"]
    )


def module(name: str, **attrs) -> types.ModuleType:
    m = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(m, key, value)
    sys.modules[name] = m
    return m


class DummySummaryLogger:
    """Placeholder only for the small live evaluation task."""


def make_task(easy_sr: float, hard_sr: float, easy_pr: float, hard_pr: float):
    class Task:
        def evaluate(self):
            # Means are 0.5, 0.5, and 0.75; hard/easy values are distinct.
            return (
                [1, 0],
                [0.8, 0.2],
                [1.0, 0.5],
                [],
                easy_sr,
                hard_sr,
                easy_pr,
                hard_pr,
            )

    return Task()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()

    head = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    print("AgentBoard commit:", head)
    assert head == COMMIT, (head, COMMIT)

    blobs = {}
    for rel, expected in SHA256.items():
        data = git_blob(repo, rel)
        got = hashlib.sha256(data).hexdigest()
        print(f"sha256 {got}  {rel}")
        assert got == expected, (rel, got, expected)
        blobs[rel] = data.decode("utf-8")

    for i, line in enumerate(
        blobs["agentboard/eval_main.py"].splitlines(), start=1
    ):
        if 149 <= i <= 155:
            print(f"eval_main.py:{i}: {line}")
    for i, line in enumerate(
        blobs["agentboard/utils/logging/logger.py"].splitlines(), start=1
    ):
        if 40 <= i <= 49:
            print(f"logger.py:{i}: {line}")

    # Presentation and external-service modules are not part of the tested path.
    for name in ["plotly", "plotly.graph_objects", "plotly.subplots", "plotly.express"]:
        module(name)
    module("plotly", graph_objects=sys.modules["plotly.graph_objects"])
    module("plotly.subplots", make_subplots=lambda *a, **k: None)
    module("plotly.express")
    module("matplotlib")
    module("matplotlib.pyplot")
    module("pandas")
    module("wandb", init=lambda *a, **k: None, Table=lambda *a, **k: None)
    module("dotenv", load_dotenv=lambda *a, **k: None)

    # Load the real SummaryLogger class, with only plotting imports stubbed.
    logger_path = repo / "agentboard/utils/logging/logger.py"
    logger_spec = importlib.util.spec_from_file_location(
        "agentboard_real_summary_logger", logger_path
    )
    assert logger_spec and logger_spec.loader
    real_logger = importlib.util.module_from_spec(logger_spec)
    logger_spec.loader.exec_module(real_logger)
    real_logger.SummaryLogger.log_summary = lambda self: None
    sys.modules["utils.logging.logger"] = real_logger

    # Lightweight package placeholders for the real logger import.
    utils = module("utils")
    utils.__path__ = []
    logging_pkg = module("utils.logging")
    logging_pkg.__path__ = []
    utils.logging = logging_pkg
    logging_pkg.logger = real_logger

    class FakeLog:
        def info(self, *args, **kwargs):
            pass

        def finish(self, *args, **kwargs):
            pass

    logging_pkg.agent_logger = module(
        "utils.logging.agent_logger", AgentLogger=lambda *a, **k: FakeLog()
    )
    module("llm", load_llm=lambda *a, **k: object())

    task_calls = []

    def load_task(*a, **k):
        task_calls.append(1)
        return make_task(0.4, 0.1, 0.3, 0.05)

    module("tasks", load_task=load_task)

    eval_main_path = repo / "agentboard/eval_main.py"
    eval_spec = importlib.util.spec_from_file_location(
        "agentboard_real_eval_main", eval_main_path
    )
    assert eval_spec and eval_spec.loader
    eval_main = importlib.util.module_from_spec(eval_spec)
    eval_spec.loader.exec_module(eval_main)

    records = []
    original_log_run_result = real_logger.SummaryLogger.log_run_result

    def spy(self, *a, **k):
        ret = original_log_run_result(self, *a, **k)
        records.append(dict(self.current_run_metrics[-1]))
        return ret

    real_logger.SummaryLogger.log_run_result = spy

    with tempfile.TemporaryDirectory(prefix="agentboard_verify_") as td:
        td = Path(td)
        cfg = td / "cfg.yaml"
        cfg.write_text(
            "llm:\n"
            "  dummy:\n"
            "    name: dummy\n"
            "    engine: dummy\n"
            "agent:\n"
            "  name: fake\n"
            "env:\n"
            "  webshop: {}\n"
            "run: {}\n",
            encoding="utf-8",
        )

        def run(tasks, log_dir):
            sys.argv = [
                "eval_main.py",
                "--cfg-path",
                str(cfg),
                "--tasks",
                *tasks,
                "--model",
                "dummy",
                "--log_path",
                str(log_dir),
                "--baseline_dir",
                str(td / "baseline"),
            ]
            records.clear()
            task_calls.clear()
            eval_main.main()
            assert len(records) == len(tasks), records
            return list(records)

        fresh = run(["webshop"], td / "fresh")
        resumed = run(["webshop"], td / "fresh")
        print("\nfresh run record:", json.dumps(fresh[0], sort_keys=True))
        print("resumed run record:", json.dumps(resumed[0], sort_keys=True))
        print("fresh task evaluate calls:", 1)
        print("resumed task evaluate calls:", len(task_calls))
        assert len(task_calls) == 0
        assert fresh[0]["success_rate_easy"] == 0.4
        assert fresh[0]["success_rate_hard"] == 0.1
        assert resumed[0]["success_rate_easy"] == 0.1
        assert resumed[0]["success_rate_hard"] == 0.1
        assert resumed[0]["progress_rate_easy"] == 0.3
        assert resumed[0]["progress_rate_hard"] == 0.05
        assert resumed[0]["success_rate"] == fresh[0]["success_rate"] == 0.5
        assert resumed[0]["progress_rate"] == fresh[0]["progress_rate"] == 0.5
        assert resumed[0]["grounding_acc"] == fresh[0]["grounding_acc"] == 0.75
        print("RESULT: fresh easy_sr=0.4, resumed easy_sr=0.1 (hard_sr=0.1); real skip branch did not call load_task.")


if __name__ == "__main__":
    main()
