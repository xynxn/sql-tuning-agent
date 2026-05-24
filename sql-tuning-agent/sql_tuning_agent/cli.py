import argparse
from .core import SQLTuningOrchestrator


def main():
    parser = argparse.ArgumentParser(description="SQL 预发布调优 Agent 命令行工具")
    parser.add_argument("--sql", type=str, help="单条 SQL 语句")
    parser.add_argument("--file", type=str, help="包含多条 SQL 的文件（每行一条）")
    parser.add_argument("--workers", type=int, default=4, help="并行线程数")
    args = parser.parse_args()

    orchestrator = SQLTuningOrchestrator()

    if args.sql:
        report = orchestrator.analyze_single_sql(args.sql)
        print(f"SQL: {report.sql[:80]}...")
        print(f"风险等级: {report.risk_level.value}")
        print(f"临时表大小: {report.temp_table_size_mb:.2f} MB")
        print(f"建议: {report.suggestion}")
        print(f"索引: {report.recommended_indexes}")
    elif args.file:
        with open(args.file, "r") as f:
            sqls = [line.strip() for line in f if line.strip()]
        reports = orchestrator.analyze_batch(sqls, max_workers=args.workers)
        for r in reports:
            print(f"\nSQL: {r.sql[:80]}...")
            print(f"风险: {r.risk_level.value} | 大小: {r.temp_table_size_mb:.2f} MB")
            print(f"建议: {r.suggestion[:100]}...")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()