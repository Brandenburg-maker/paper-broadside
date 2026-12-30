#!/usr/bin/env python3
"""
Minimal zero-dependency Python 3.9+ offline verification script for:
  Informer (AAAI 2021, arXiv:2012.07436v3, accessed 2026-12-30)
  Repo: zhouhaoyi/Informer2020 @ 29f2a739226a509202a092b464163da81fa74960
  File: models/attn.py:70-98 (ProbAttention._get_initial_context / _update_context)
  Trigger: main_informer.py:37 (--attn prob default) -> models/model.py:50 (Informer)
           and models/model.py:127 (InformerStack), both passing mask_flag=True.

License: MITNC-1.0 (No Claude)
Offline, stdlib only (no network access, no external packages required).

Compares:
  (a) Causal uniform baseline (cummean): (1/(t+1)) * sum_{j<=t} V[j] for unselected
      queries, matching uniform q(k_j|q_i) = 1/(t+1) and the unmasked branch fix at
      models/attn.py:73-74 (# V_sum = V.sum(dim=-2) -> V.mean(dim=-2)).
  (b) Informer implementation (cumsum): sum_{j<=t} V[j] at models/attn.py:78.

Usage:
  python3 -I evidence/verify_informer_probattn_cumsum.py
  python3 -I evidence/verify_informer_probattn_cumsum.py --repo-path /path/to/Informer2020
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import statistics


def softmax(xs: list[float]) -> list[float]:
    m = max(xs)
    exps = [math.exp(x - m) for x in xs]
    s = sum(exps)
    return [e / s for e in exps]


def prob_attention_1d(
    values: list[float],
    selected_indices: set[int],
    scores_by_idx: dict[int, list[float]],
    mask_flag: bool,
    mode: str,
) -> list[float]:
    """Pure-Python 1-head, D=1 equivalent of ProbAttention._get_initial_context + _update_context."""
    seq_len = len(values)
    if not mask_flag:
        mean_v = sum(values) / seq_len
        ctx = [mean_v] * seq_len
    elif mode == "informer_cumsum":
        # models/attn.py:78: contex = V.cumsum(dim=-2)
        running = 0.0
        ctx = []
        for v in values:
            running += v
            ctx.append(running)
    elif mode == "causal_cummean":
        # Causal uniform mean: (1/(t+1)) * sum_{j=0..t} V[j]
        running = 0.0
        ctx = []
        for t, v in enumerate(values):
            running += v
            ctx.append(running / (t + 1))
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    for idx in sorted(selected_indices):
        raw = list(scores_by_idx[idx])
        if mask_flag:
            # utils/masking.py:14-19 (ProbMask upper-triangular causal mask keeps keys 0..idx)
            masked = [raw[j] if j <= idx else -1e30 for j in range(seq_len)]
        else:
            masked = raw
        weights = softmax(masked)
        ctx[idx] = sum(weights[j] * values[j] for j in range(seq_len))
    return ctx


def active_config_stats() -> None:
    configs = [
        ("ETTh1.sh:3  (M, 48/48/24)", 48, 24, 3),
        ("ETTh1.sh:5  (M, 96/48/48)", 48, 48, 5),
        ("ETTh1.sh:7  (M, 168/168/168)", 168, 168, 5),
        ("ETTh1.sh:9  (M, 168/168/336)", 168, 336, 5),
        ("ETTh1.sh:11 (M, 336/336/720)", 336, 720, 5),
        ("ETTm1.sh:11 (M, 672/384/672)", 384, 672, 5),
        ("ETTh2.sh:11 (M, 720/336/720)", 336, 720, 5),
    ]
    print("=== Active decoder config coverage (models/attn.py:109) ===")
    for name, label_len, pred_len, factor in configs:
        length = label_len + pred_len
        u = min(factor * math.ceil(math.log(length)), length)
        fallback = length - u
        print(
            f"  {name}: L_dec={length:4d}, factor={factor}, u={u:2d}, "
            f"fallback={fallback:4d} ({100.0 * fallback / length:.1f}%)"
        )


def inspect_local_repo(repo_path: pathlib.Path) -> None:
    attn_file = repo_path / "models" / "attn.py"
    model_file = repo_path / "models" / "model.py"
    print(f"=== Static source check: {attn_file} ===")
    for path, lines in [(attn_file, (72, 74, 78, 109)), (model_file, (50, 127))]:
        if not path.is_file():
            print(f"  missing: {path}")
            continue
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln in lines:
            text = content[ln - 1].rstrip() if ln <= len(content) else "<EOF>"
            print(f"  {path.name}:{ln}: {text}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-path",
        type=pathlib.Path,
        default=None,
        help="Optional local path to Informer2020 checkout for static line check.",
    )
    args = parser.parse_args()

    # 1. Normal control: unmasked encoder branch (mask_flag=False), constant V=[1,1,1,1]
    v4 = [1.0, 1.0, 1.0, 1.0]
    scores_ctrl = {3: [0.0, 0.0, 0.0, 0.0]}
    out_unmasked = prob_attention_1d(v4, {3}, scores_ctrl, mask_flag=False, mode="informer_cumsum")
    print("=== Normal control (mask_flag=False, models/attn.py:73-74, V=[1,1,1,1], sel={3}) ===")
    print(f"  informer_unmasked : {out_unmasked} (unselected=1.0 == selected=1.0)")

    # 2. Minimal counterexample: masked decoder branch (mask_flag=True), same constant V=[1,1,1,1]
    out_cummean = prob_attention_1d(v4, {3}, scores_ctrl, mask_flag=True, mode="causal_cummean")
    out_cumsum = prob_attention_1d(v4, {3}, scores_ctrl, mask_flag=True, mode="informer_cumsum")
    print("=== Minimal counterexample (mask_flag=True, models/attn.py:78, V=[1,1,1,1], sel={3}) ===")
    print(f"  causal_cummean    : {out_cummean} (unselected t=2 -> 1.0, selected t=3 -> 1.0)")
    print(f"  informer_cumsum   : {out_cumsum} (unselected t=2 -> 3.0, selected t=3 -> 1.0)")
    assert out_unmasked == [1.0, 1.0, 1.0, 1.0]
    assert out_cummean == [1.0, 1.0, 1.0, 1.0]
    assert out_cumsum == [1.0, 2.0, 3.0, 1.0]

    # 3. Active script length L=1056 (ETTh1.sh:11: label_len=336 + pred_len=720)
    long_len = 1056
    v_long = [1.0] * long_len
    out_long_mean = prob_attention_1d(v_long, {0}, {0: [0.0] * long_len}, mask_flag=True, mode="causal_cummean")
    out_long_sum = prob_attention_1d(v_long, {0}, {0: [0.0] * long_len}, mask_flag=True, mode="informer_cumsum")
    print("=== Active length L=1056 (ETTh1.sh:11, constant V=1.0, sel={0}) ===")
    print(f"  t=1055 causal_cummean  : {out_long_mean[-1]:.1f}")
    print(f"  t=1055 informer_cumsum : {out_long_sum[-1]:.1f} ({out_long_sum[-1] / out_long_mean[-1]:.0f}x)")
    assert out_long_mean[-1] == 1.0
    assert out_long_sum[-1] == 1056.0

    # 4. Zero-mean i.i.d. N(0,1) V at t=1055 (200 trials, seed=0)
    rng = random.Random(0)
    last_mean_vals = []
    last_sum_vals = []
    for _ in range(200):
        seq = [rng.gauss(0.0, 1.0) for _ in range(long_len)]
        total = sum(seq)
        last_sum_vals.append(total)
        last_mean_vals.append(total / long_len)
    std_mean = statistics.pstdev(last_mean_vals)
    std_sum = statistics.pstdev(last_sum_vals)
    theo_mean = 1.0 / math.sqrt(long_len)
    theo_sum = math.sqrt(long_len)
    print(
        f"=== Zero-mean N(0,1) V at t=1055 (200 trials; theoretical std: "
        f"cummean={theo_mean:.4f}, cumsum={theo_sum:.4f}) ==="
    )
    print(f"  causal_cummean  std : {std_mean:.4f}")
    print(
        f"  informer_cumsum std : {std_sum:.4f} "
        f"({std_sum / std_mean:.0f}x vs cummean, {std_sum:.2f}x vs unit-var residual x)"
    )
    res_share = 100.0 / (1.0 + std_sum ** 2)
    sum_share = 100.0 * (std_sum ** 2) / (1.0 + std_sum ** 2)
    print(
        f"  residual energy share in Var(x + attn) at std(x)=1: "
        f"{res_share:.2f}% x vs {sum_share:.2f}% cumsum"
    )

    active_config_stats()

    if args.repo_path is not None:
        inspect_local_repo(args.repo_path)


if __name__ == "__main__":
    main()
