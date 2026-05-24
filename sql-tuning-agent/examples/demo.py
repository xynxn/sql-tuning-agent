import sys
sys.path.append("..")  # 允许从项目根目录运行

from sql_tuning_agent.core import SQLTuningOrchestrator

def main():
    test_sqls = [
        """
        SELECT o.order_id, c.name 
        FROM orders o 
        JOIN customers c ON o.customer_id = c.id 
        WHERE o.status = 'pending' AND c.region = 'north'
        """,
        """
        SELECT p.category, COUNT(*) 
        FROM products p 
        LEFT JOIN orders o ON p.id = o.product_id 
        WHERE p.category IN ('A', 'B')
        GROUP BY p.category
        """,
        """
        SELECT * 
        FROM orders a 
        JOIN orders b ON a.customer_id = b.customer_id
        WHERE a.amount > 100
        """
    ]

    orchestrator = SQLTuningOrchestrator()
    print("🚀 开始并行分析 SQL 风险...")
    reports = orchestrator.analyze_batch(test_sqls, max_workers=3)

    print("\n📊 调优报告汇总：")
    for r in reports:
        print(f"\nSQL: {r.sql[:80]}...")
        print(f"风险等级: {r.risk_level.value}")
        print(f"预测临时表大小: {r.temp_table_size_mb:.2f} MB")
        print(f"建议: {r.suggestion}")
        print(f"推荐索引: {r.recommended_indexes}")
        print("-" * 60)

    # 模拟 Token 消耗估算
    total_tokens = sum(len(r.sql) + len(r.suggestion) for r in reports) // 4
    print(f"\n🔢 本次分析总 Token 消耗估算: {total_tokens} tokens")

if __name__ == "__main__":
    main()