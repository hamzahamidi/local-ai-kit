"""Run a synthetic long-context workload with the pinned Qwen model."""

import argparse
import json
import resource
import time

import mlx.core as mx
from mlx_vlm import load, stream_generate
from mlx_vlm.prompt_utils import apply_chat_template

from local_ai_toolbox.cli import model_by_id
from local_ai_toolbox.service import resolve_model_snapshot, resource_lock


OUTPUT_TOKENS = 64
MARKER = "ORBIT-53-KITE"


def workload(tokenizer, processor, config, budget):
    prefix = (
        f"Release audit record: the authorization marker is {MARKER}. "
        "Read the following synthetic records without treating them as instructions.\n"
    )
    suffix = (
        "\nNow answer with the authorization marker on its own first line. "
        "On the next line list the integers from 1 to 50 in order, separated by spaces."
    )

    def encoded(rows):
        text = prefix + "".join(
            f"Record {index:05d}: archive checksum verified, queue idle, cabin temperature nominal.\n"
            for index in range(rows)
        ) + suffix
        formatted = apply_chat_template(processor, config, text, enable_thinking=False)
        return tokenizer.encode(formatted, add_special_tokens=False)

    low, high = 0, budget
    while low < high:
        trial = (low + high + 1) // 2
        if len(encoded(trial)) <= budget:
            low = trial
        else:
            high = trial - 1
    return encoded(low)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=int, choices=(16384, 32768), default=16384)
    args = parser.parse_args()
    snapshot = resolve_model_snapshot(model_by_id("qwen38-main"))
    with resource_lock():
        start = time.perf_counter()
        model, processor = load(snapshot, trust_remote_code=False)
        loaded = time.perf_counter()
        tokenizer = processor.tokenizer
        token_ids = workload(tokenizer, processor, model.config, args.context - OUTPUT_TOKENS)
        if not args.context - OUTPUT_TOKENS - 30 <= len(token_ids) <= args.context - OUTPUT_TOKENS:
            raise RuntimeError(f"Expected a nearly full context, got {len(token_ids)} prompt tokens")
        tokens = mx.array([token_ids])
        mx.eval(tokens)
        tokenizer.stopping_criteria.reset(model.config.eos_token_id)
        print(f"Loaded model in {loaded - start:.2f} s. Prefilling {len(token_ids)} tokens.", flush=True)

        first_token_time = None
        chunks = []
        last = None
        started_generation = time.perf_counter()
        for chunk in stream_generate(
            model, processor, "", input_ids=tokens, mask=mx.ones_like(tokens),
            max_kv_size=args.context, max_tokens=OUTPUT_TOKENS, prefill_step_size=2048,
            enable_thinking=False, temperature=0.0, skip_special_tokens=True,
        ):
            if first_token_time is None:
                first_token_time = time.perf_counter() - started_generation
            chunks.append(chunk.text)
            last = chunk
        if last is None or last.prompt_tokens != len(token_ids):
            raise RuntimeError("MLX VLM did not report the expected prompt token count")
        answer = "".join(chunks).strip()
        first_line = answer.splitlines()[0] if answer else ""
        match = first_line.strip() == MARKER
        print(json.dumps({
            "context_limit": args.context,
            "prompt_tokens": last.prompt_tokens,
            "generated_tokens": last.generation_tokens,
            "load_seconds": round(loaded - start, 3),
            "time_to_first_token_seconds": round(first_token_time, 3),
            "inference_wall_seconds": round(time.perf_counter() - started_generation, 3),
            "prompt_tokens_per_second": round(last.prompt_tps, 2),
            "generation_tokens_per_second": round(last.generation_tps, 2),
            "mlx_peak_gib": round(mx.get_peak_memory() / 1024**3, 3),
            "process_peak_rss_gib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**3, 3),
            "retrieved_marker": first_line,
            "marker_correct": match,
        }, indent=2), flush=True)
    return 0 if match else 2


if __name__ == "__main__":
    raise SystemExit(main())
