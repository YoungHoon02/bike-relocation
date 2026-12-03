import argparse
import csv
from pathlib import Path

from openpyxl import Workbook

TEXT_COLUMNS = {"period_start", "period_end", "region_id", "region_name", "station_id", "station_name", "hour_start"}


def convert(src: Path, dst: Path) -> int:
    with src.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = list(reader)
    wb = Workbook()
    ws = wb.active
    ws.title = "result"
    ws.append(header)
    for row in rows:
        ws.append([value if name in TEXT_COLUMNS else int(value) for name, value in zip(header, row)])
    # station_id 앞자리 0이 Excel에서 숫자로 바뀌지 않도록 텍스트 서식을 고정한다.
    for idx, name in enumerate(header, start=1):
        if name in TEXT_COLUMNS:
            for (cell,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell.number_format = "@"
    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="SYNCBOX station_hourly CSV를 웹앱 업로드용 Excel(result 시트)로 변환")
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    args = parser.parse_args()
    print(f"{convert(args.src, args.dst)} rows -> {args.dst}")


if __name__ == "__main__":
    main()
