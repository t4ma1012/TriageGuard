"""Trích xuất văn bản đã render cho từng alert để đưa vào TF-IDF hoặc prompt."""
import json

from src.data.schema import render


def alert_texts(df, show_level=True, drop_groups=()) -> list[str]:
    """Chuyển mỗi dòng của DataFrame alert thành văn bản `key: value`."""
    return [
        render(
            json.loads(row.fields),
            rule_level=row.rule_level if show_level else None,
            drop_groups=drop_groups,
        )
        for row in df.itertuples(index=False)
    ]
