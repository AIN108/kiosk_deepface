"""data/seed/*.csv로 앱이 읽는 SQLite DB(data.db)를 다시 만든다.

사용 (ksitscma-sef/data 폴더 기준):
    python build_data_db.py                      # data.db가 없을 때 새로 만든다
    python build_data_db.py --output other.db    # 다른 경로에 만든다
    python build_data_db.py --force              # 이미 있는 data.db를 덮어쓴다

테이블 정의(CREATE TABLE 문)는 저장소의 data.db에서 그대로 옮겼다. 열의 선언 타입(INTEGER/TEXT)에 따라
SQLite가 CSV 문자열을 정수·문자열로 저장하므로, 값과 저장 타입이 원래 DB와 같아진다.
seed/*.csv는 저장소의 data.db에서 내보낸 것이다. 같은 폴더의 drinks_*.csv(앱이 직접 읽는 파일)와는 내용이 다르다.
"""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED_DIR = HERE / "seed"

# 저장소 data.db의 sqlite_master.sql 값 그대로 (공백·탭 포함)
TABLES = {
    "drinks_price": 'CREATE TABLE "drinks_price" (\n\t"choose_id"\tINTEGER,\n\t"choose_option"\tTEXT,\n\t"noraml_drink"\tINTEGER,\n\t"mega_drink"\tINTEGER,\n\tPRIMARY KEY("choose_id")\n)',
    "drinks_menu": 'CREATE TABLE "drinks_menu" (\n\t"id"\tINTEGER,\n\t"category"\tTEXT,\n\t"category_num"\tINTEGER,\n\t"degree"\tTEXT,\n\t"menu_name"\tTEXT,\n\t"sold_out"\tINTEGER,\n\t"price"\tINTEGER,\n\t"info"\tTEXT,\n\t"cinnamon"\tTEXT,\n\t"whip"\tTEXT,\n\t"strong_or_weak"\tTEXT,\n\t"syrup_add"\tTEXT,\n\t"light_vanilia_add"\tTEXT,\n\t"stevia_changed"\tTEXT,\n\t"stevia_add"\tTEXT,\n\t"honey_add"\tTEXT,\n\t"choose_milk"\tTEXT,\n\t"choose_topping"\tTEXT,\n\t"zero_cider_changed"\tTEXT,\n\tPRIMARY KEY("id")\n)',
    "drinks_img_path": 'CREATE TABLE "drinks_img_path" (\n"id" INTEGER,\n  "menu_name" TEXT,\n  "img_path" TEXT\n)',
    # 주문은 실행 중에 쌓이고 결제 완료·전체 삭제 때 지워진다. seed/order_table.csv는 머리글만 있다(빈 테이블).
    "order_table": 'CREATE TABLE "order_table" (\n"id" TEXT,\n  "customer_id" TEXT,\n  "drink_cnt" INTEGER,\n  "order_drink" TEXT,\n  "price" TEXT,\n  "custom_option" TEXT,\n  "for_here_or_to_go" TEXT,\n  "discount_price" TEXT\n)',
}


def build(output):
    tmp = output.with_name(output.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        for table, ddl in TABLES.items():
            con.execute(ddl)
            columns = [c[1] for c in con.execute(f'PRAGMA table_info("{table}")')]
            with open(SEED_DIR / f"{table}.csv", encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                header = next(reader)
                if header != columns:
                    raise ValueError(f"seed/{table}.csv 머리글 {header}이 테이블 열 {columns}과 다릅니다")
                placeholders = ", ".join("?" for _ in columns)
                con.executemany(f'INSERT INTO "{table}" VALUES ({placeholders})', reader)
        con.commit()
    finally:
        con.close()
    tmp.replace(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description="seed/*.csv로 data.db를 만든다.")
    parser.add_argument("--output", type=Path, default=HERE / "data.db", help="만들 DB 경로 (기본: 이 폴더의 data.db)")
    parser.add_argument("--force", action="store_true", help="이미 있는 파일을 덮어쓴다")
    args = parser.parse_args(argv)
    if args.output.exists() and not args.force:
        print(f"{args.output}이(가) 이미 있습니다. 덮어쓰려면 --force를 붙이세요.", file=sys.stderr)
        return 1
    build(args.output)
    print(f"{args.output} 생성 완료 ({', '.join(TABLES)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
