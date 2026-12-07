"""CLI tool for blind manual annotation of items from a CSV file."""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

OUTPUT_FIELDS = ["item_id", "answer", "note", "ts"]


def _load_done_ids(output_path: Path) -> set[str]:
    """Read already-annotated item_ids from an existing output CSV."""
    done_ids: set[str] = set()
    if not output_path.exists() or output_path.stat().st_size == 0:
        return done_ids
    with output_path.open("r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            item_id = row.get("item_id")
            if item_id is not None and item_id != "":
                done_ids.add(item_id)
    return done_ids


def _parse_response(raw: str) -> tuple[str, str]:
    """Split user input like 'TP # note' into (answer, note)."""
    if "#" in raw:
        answer_part, note_part = raw.split("#", 1)
        return answer_part.strip(), note_part.strip()
    return raw.strip(), ""


def run(
    input_csv: str | Path,
    output_csv: str | Path,
    choices: Iterable[str],
    ask: Callable[[str], str] = input,
    show: Callable[[str], None] = print,
) -> int:
    """Run an interactive blind-annotation session and return the count of newly annotated items."""
    in_path = Path(input_csv)
    out_path = Path(output_csv)
    choice_list = [c.strip() for c in choices if c.strip()]
    choice_map = {c.lower(): c for c in choice_list}

    with in_path.open("r", newline="", encoding="utf-8-sig") as f:
        items = list(csv.DictReader(f))

    done_ids = _load_done_ids(out_path)
    total = len(items)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    need_header = not out_path.exists() or out_path.stat().st_size == 0

    prompt = f"Chọn [{'/'.join(choice_list)}] (q để thoát): "
    annotated_count = 0

    with out_path.open("a", newline="", encoding="utf-8") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=OUTPUT_FIELDS)
        if need_header:
            writer.writeheader()
            out_f.flush()

        for idx, row in enumerate(items, start=1):
            item_id = row["item_id"]
            if item_id in done_ids:
                continue

            text = row["text"]
            frame = "\n".join([
                f"[{idx}/{total}] item {item_id}",
                "-" * 40,
                text,
            ])
            show(frame)

            while True:
                raw = ask(prompt)
                if raw.strip().lower() == "q":
                    return annotated_count

                answer_raw, note = _parse_response(raw)
                matched = choice_map.get(answer_raw.lower())
                if matched is not None:
                    break
                show(
                    f"Lựa chọn không hợp lệ: {answer_raw!r}. "
                    f"Hợp lệ: {', '.join(choice_list)}"
                )

            writer.writerow({
                "item_id": item_id,
                "answer": matched,
                "note": note,
                "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            })
            out_f.flush()
            done_ids.add(item_id)
            annotated_count += 1

    return annotated_count


def main() -> None:
    """CLI entry point for manual annotation."""
    parser = argparse.ArgumentParser(
        description="Công cụ dòng lệnh để chấm nhãn thủ công (chấm mù)."
    )
    parser.add_argument("--input", required=True, help="Đường dẫn file CSV đầu vào.")
    parser.add_argument("--output", required=True, help="Đường dẫn file CSV đầu ra.")
    parser.add_argument(
        "--choices",
        default="TP,FP,?",
        help="Danh sách lựa chọn phân tách bởi dấu phẩy (mặc định: TP,FP,?).",
    )
    parser.add_argument(
        "--guide",
        default=None,
        help="Đường dẫn file markdown hướng dẫn chấm (tuỳ chọn).",
    )
    args = parser.parse_args()

    if args.guide:
        guide_text = Path(args.guide).read_text(encoding="utf-8")
        print(guide_text)
        print("=" * 40)

    choices = [c.strip() for c in args.choices.split(",") if c.strip()]
    count = run(args.input, args.output, choices=choices)
    print(f"Đã chấm {count} item.")


if __name__ == "__main__":
    main()
