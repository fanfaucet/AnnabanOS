from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from annaban import AuditChain, TelemetryRecord, evaluate_batch


def load_records(jsonl_path: Path) -> list[TelemetryRecord]:
    """Load JSONL records; blank lines are ignored and malformed rows are rejected."""
    records: list[TelemetryRecord] = []
    with jsonl_path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            raw = line.strip()
            if not raw:
                continue
            try:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("each JSONL line must be a JSON object")
                records.append(TelemetryRecord(**data))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid record on line {line_number}: {exc}") from exc

    ids = [record.record_id for record in records]
    duplicates = sorted({record_id for record_id in ids if ids.count(record_id) > 1})
    if duplicates:
        raise ValueError("duplicate record_id(s): " + ", ".join(duplicates))
    return records


def print_summary_report(
    input_path: Path,
    audit_path: Path,
    records: list[TelemetryRecord],
    dispositions: dict[str, str],
    results: dict,
    chain_ok: bool,
    chain_info: str,
    checkpoint_status: str,
) -> None:
    counts: dict[str, int] = {}
    for disposition in dispositions.values():
        counts[disposition] = counts.get(disposition, 0) + 1

    print("=== ANNABAN BATCH EVALUATION REPORT ===")
    print(f"Input file:        {input_path}")
    print(f"Audit log:         {audit_path}")
    print(f"Records evaluated: {len(records)}")
    print(f"Audit chain valid: {chain_ok} ({chain_info})")
    print(f"Checkpoint check:  {checkpoint_status}")
    print("\nDisposition Counts:")
    if not counts:
        print("  (no records)")
    for disposition in sorted(counts):
        print(f"  - {disposition}: {counts[disposition]}")

    with_findings = [result for result in results.values() if result.findings]
    print(f"\nRecords with Findings ({len(with_findings)}):")
    for result in with_findings:
        print(f"  [{result.record_id}] -> {result.disposition}")
        for finding in result.findings:
            print(f"      * {finding}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate JSONL telemetry records and write a hash-chained audit log."
    )
    parser.add_argument("input_jsonl", type=Path, help="Input JSONL telemetry file.")
    parser.add_argument("--audit-log", type=Path, default=Path("annaban_audit.jsonl"))
    parser.add_argument(
        "--fresh", action="store_true",
        help="Start a new chain by removing the existing audit log after input validation.",
    )
    parser.add_argument("--checkpoint-out", type=Path, default=None)
    parser.add_argument(
        "--verify-checkpoint", type=str, default=None,
        help="Expected SHA-256 head hash for the resulting audit chain.",
    )
    args = parser.parse_args(argv)

    if args.fresh and args.verify_checkpoint is not None:
        print("Error: --fresh cannot be combined with --verify-checkpoint.", file=sys.stderr)
        return 2
    if not args.input_jsonl.is_file():
        print(f"Error: input file not found: {args.input_jsonl}", file=sys.stderr)
        return 2
    try:
        if args.input_jsonl.resolve() == args.audit_log.resolve():
            raise ValueError("input file and audit log must be different paths")
        # Validate all records before a destructive --fresh reset.
        records = load_records(args.input_jsonl)
        _, dispositions, results = evaluate_batch(records)
        if args.fresh and args.audit_log.exists():
            args.audit_log.unlink()
        chain = AuditChain(str(args.audit_log))
        head_hash = ""
        for record in records:
            result = results[record.record_id]
            head_hash = chain.append({
                "record_id": record.record_id,
                "provenance": record.provenance,
                "disposition": result.disposition,
                "findings": result.findings,
                "record": asdict(record),
            })
        chain_ok, chain_info = chain.verify()
        if args.verify_checkpoint is not None:
            checkpoint_ok, checkpoint_message = chain.verify_checkpoint(args.verify_checkpoint)
            checkpoint_status = "PASS" if checkpoint_ok else f"FAIL ({checkpoint_message})"
        else:
            checkpoint_ok = True
            checkpoint_status = f"UNCHECKED (head={head_hash or 'EMPTY'})"

        if args.checkpoint_out is not None:
            if head_hash:
                args.checkpoint_out.parent.mkdir(parents=True, exist_ok=True)
                args.checkpoint_out.write_text(head_hash + "\n", encoding="utf-8")
            elif args.fresh and args.checkpoint_out.exists():
                # A reset to an empty chain has no head; do not leave a stale checkpoint.
                args.checkpoint_out.unlink()
        print_summary_report(
            args.input_jsonl, args.audit_log, records, dispositions, results,
            chain_ok, chain_info, checkpoint_status,
        )
        return 0 if chain_ok and checkpoint_ok else 1
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
