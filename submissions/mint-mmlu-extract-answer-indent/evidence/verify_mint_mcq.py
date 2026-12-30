#!/usr/bin/env python3
"""Standalone verification script for the MINT MultipleChoiceTask.extract_answer bug.

Pinned sources (accessed 2026-12-30):
  Paper:  https://arxiv.org/abs/2309.10691v3 (ICLR 2024 camera-ready, 2024-03-12)
  Repo:   https://github.com/xingyaoww/mint-bench
  Commit: 3f7f12c10bf763be1e6dbdeb42feb57624121f61 (2024-06-04)
  Code:   mint/tasks/reasoning.py:68-77 (extract_answer)
          mint/tasks/reasoning.py:79-83 (compare_w_digits)
          mint/tasks/reasoning.py:85-105 (success)
  Config: mint/configs/config_variables.py:24 ("mmlu": MultipleChoiceTask)

Usage:
  python3 -I verify_mint_mcq.py                      # offline synthetic check
  python3 -I verify_mint_mcq.py --repo-path PATH     # also re-score local mint-bench clone

License: MITNC-1.0 (No Claude). Standard library only; Python 3.9+.
"""
import argparse
import glob
import json
import os
import re
from collections import defaultdict


# Exact logic of mint/tasks/reasoning.py:68-77
def extract_answer_repo(solution: str) -> str:
    solution = solution.lower().strip()
    for letter in "abcdefghijklmnopqrstuvwxyz":
        if f"{letter})" in solution or f"{letter} )" in solution:
            return letter
        else:
            # Indentation bug: returns raw string on iteration 1 (letter == 'a')
            return solution
    return solution


# Minimal single-bug fix: move `return solution` outside the loop
def extract_answer_fix_a(solution: str) -> str:
    solution = solution.lower().strip()
    for letter in "abcdefghijklmnopqrstuvwxyz":
        if f"{letter})" in solution or f"{letter} )" in solution:
            return letter
    return solution


# Exact logic of mint/tasks/reasoning.py:79-83
def compare_w_digits(reference: str, answer: str) -> bool:
    if reference.isdigit() and answer.isdigit():
        return abs(float(reference) - float(answer)) <= 0.05 * float(reference)
    else:
        return reference in answer


# Exact logic of mint/tasks/reasoning.py:85-105
def score_mcq(reference: str, options: dict, solution: str, extract_fn) -> bool:
    ref = reference.strip().lower()
    answer = extract_fn(solution)
    if compare_w_digits(ref, answer):
        return True
    else:
        correct_option = options[ref]
        wrong_option_list = list(options.values())
        for item in wrong_option_list:
            if item in correct_option:
                wrong_option_list.remove(item)
        for item in wrong_option_list:
            if compare_w_digits(item, answer) or (item in answer):
                return False
        if compare_w_digits(correct_option, answer) or (correct_option in answer):
            return True
        else:
            return False


def parse_solutions(history: list) -> list:
    solutions = []
    for msg in history:
        if msg.get("role") == "assistant":
            matches = re.findall(
                r"<solution>(.*?)</solution>", msg.get("content", ""), re.DOTALL
            )
            if matches:
                solutions.append("\n".join(x.strip() for x in matches if x.strip()))
    return solutions


def run_synthetic_checks() -> None:
    print("=== 1. Offline Synthetic Control & Minimal Counterexamples ===")
    geo_opts = {"a": "germany", "b": "italy", "c": "france", "d": "spain"}
    neutral_opts = {"a": "alpha", "b": "beta", "c": "gamma", "d": "delta"}
    cases = [
        ("Control: correct A)", "a", geo_opts, "A) Germany", True, True),
        ("Control: wrong B), no 'a'", "a", geo_opts, "B) Dog", False, False),
        ("Counterexample: wrong C) containing 'a'", "a", geo_opts, "C) France", True, False),
        ("Counterexample: wrong D) containing 'c'", "c", neutral_opts, "D) K2Cr2O7", True, False),
        ("Counterexample: wrong C) containing 'd'", "d", neutral_opts, "C ) identity modulo 10", True, False),
    ]
    for label, ref, opts, sol, exp_repo, exp_fix in cases:
        got_repo = score_mcq(ref, opts, sol, extract_answer_repo)
        got_fix = score_mcq(ref, opts, sol, extract_answer_fix_a)
        assert got_repo is exp_repo, f"{label}: repo expected {exp_repo}, got {got_repo}"
        assert got_fix is exp_fix, f"{label}: fixA expected {exp_fix}, got {got_fix}"
        print(f"  {label}")
        print(f"    ref={ref!r}, solution={sol!r}")
        print(f"    repo -> extract={extract_answer_repo(sol)!r}, success={got_repo}")
        print(f"    fixA -> extract={extract_answer_fix_a(sol)!r}, success={got_fix}")
    print("  All 5 synthetic assertions passed.")


def run_repo_audit(repo_path: str) -> None:
    print(f"\n=== 2. Re-scoring Committed Logs in {os.path.basename(os.path.abspath(repo_path))} ===")
    pattern = os.path.join(repo_path, "data", "outputs", "**", "mmlu", "results.jsonl")
    files = sorted(glob.glob(pattern, recursive=True))
    if not files:
        raise FileNotFoundError(f"No MMLU results.jsonl files found under {pattern}")

    total = exact_match = rec_succ = fix_succ = fp_all = fn_all = 0
    fp_final = fp_early = fp_bcd = fp_bcd_multi = fp_other = 0
    slices = {
        "max1_none": {"n": 0, "rec": 0, "fix": 0, "fp": 0, "fn": 0},
        "max5_none": {"n": 0, "rec": 0, "fix": 0, "fp": 0, "fn": 0},
        "max5_gpt4fb": {"n": 0, "rec": 0, "fix": 0, "fp": 0, "fn": 0},
    }
    by_model = defaultdict(lambda: {"n": 0, "rec": 0, "fix": 0})

    for filepath in files:
        rel = os.path.relpath(filepath, repo_path).replace(os.sep, "/")
        parts = rel.split("/")
        model = parts[2]
        max_p = 1 if "max1_p1" in rel else 2
        is_max1_none = "/F=None/max1_p1+tool+cd/" in rel
        is_max5_none = "/F=None/max5_p2+tool+cd/" in rel
        is_max5_fb = "/F=gpt-4-0613/PHF=no_GT-textual/max5_p2+tool+cd/" in rel

        with open(filepath, encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                total += 1
                rec = bool(row["state"]["success"])
                ref = row["task"]["reference"].strip().lower()
                opts = row["task"]["metadata"]["options"]
                sols = parse_solutions(row["state"]["history"])[:max_p]

                try:
                    pred_repo = any(score_mcq(ref, opts, s, extract_answer_repo) for s in sols)
                except Exception:
                    pred_repo = False
                if pred_repo == rec:
                    exact_match += 1

                try:
                    pred_fix = any(score_mcq(ref, opts, s, extract_answer_fix_a) for s in sols)
                except Exception:
                    pred_fix = False

                rec_succ += int(rec)
                fix_succ += int(pred_fix)
                if rec and not pred_fix:
                    fp_all += 1
                    if max_p == 1 or len(sols) >= max_p:
                        fp_final += 1
                    else:
                        fp_early += 1
                    for s in sols:
                        try:
                            hit = score_mcq(ref, opts, s, extract_answer_repo)
                        except Exception:
                            hit = False
                        if hit:
                            ext = extract_answer_fix_a(s)
                            if ext in ("b", "c", "d"):
                                fp_bcd += 1
                                sl = s.lower()
                                if f"{ref})" in sl or f"{ref} )" in sl:
                                    fp_bcd_multi += 1
                            else:
                                fp_other += 1
                            break
                if not rec and pred_fix:
                    fn_all += 1

                for flag, key in [
                    (is_max1_none, "max1_none"),
                    (is_max5_none, "max5_none"),
                    (is_max5_fb, "max5_gpt4fb"),
                ]:
                    if flag:
                        b = slices[key]
                        b["n"] += 1
                        b["rec"] += int(rec)
                        b["fix"] += int(pred_fix)
                        b["fp"] += int(rec and not pred_fix)
                        b["fn"] += int(not rec and pred_fix)
                        if key in ("max5_none", "max5_gpt4fb"):
                            mb = by_model[(key, model)]
                            mb["n"] += 1
                            mb["rec"] += int(rec)
                            mb["fix"] += int(pred_fix)

    print(f"  Files: {len(files)} | Rows: {total}")
    print(f"  Exact repo reproduction: {exact_match}/{total} ({100 * exact_match / total:.3f}%)")
    print(
        f"  Fix A across all rows: rec_succ={rec_succ}, fix_succ={fix_succ}, "
        f"FP={fp_all} ({100 * fp_all / rec_succ:.2f}% of recorded successes), FN={fn_all}"
    )
    print(f"  FP attempt split: final/only attempt={fp_final}, attempt 1 of 2 (early-stopped)={fp_early}")
    print(
        f"  FP extracted-letter split (extract_answer_fix_a): "
        f"explicit b/c/d={fp_bcd} (of which {fp_bcd_multi} also contain ref)/ref )), "
        f"other X)={fp_other}"
    )
    for key, label in [
        ("max1_none", "F=None, max1_p1+tool+cd (0 branching)"),
        ("max5_none", "F=None, max5_p2+tool+cd"),
        ("max5_gpt4fb", "F=gpt-4-0613, PHF=no_GT-textual, max5_p2+tool+cd"),
    ]:
        b = slices[key]
        print(
            f"  {label}: N={b['n']}, Rec={b['rec']} ({100 * b['rec'] / b['n']:.2f}%), "
            f"FixA={b['fix']} ({100 * b['fix'] / b['n']:.2f}%), FP={b['fp']}, FN={b['fn']}"
        )
    print("  Spot-checked Table 3 models (MMLU N=76):")
    for key, model in [
        ("max5_none", "Llama-2-13b-chat-hf"),
        ("max5_gpt4fb", "Llama-2-13b-chat-hf"),
        ("max5_gpt4fb", "chat-bison-001"),
        ("max5_none", "Mistral-7B-Instruct-v0.2"),
        ("max5_none", "Mixtral-8x7B-Instruct-v0.1"),
    ]:
        mb = by_model[(key, model)]
        print(
            f"    {key} | {model}: {mb['rec']}/{mb['n']} ({100 * mb['rec'] / mb['n']:.2f}%) "
            f"-> {mb['fix']}/{mb['n']} ({100 * mb['fix'] / mb['n']:.2f}%)"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-path",
        help="Optional path to a local clone of xingyaoww/mint-bench to audit committed MMLU logs.",
    )
    args = parser.parse_args()
    run_synthetic_checks()
    if args.repo_path:
        run_repo_audit(args.repo_path)
    else:
        print("\n[Offline mode] Pass --repo-path <mint-bench-dir> to re-score the 315 committed MMLU JSONL files.")


if __name__ == "__main__":
    main()
