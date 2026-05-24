from .core import TableStats

# 模拟生产环境统计信息（实际应从数据库字典/统计信息中获取）
MOCK_STATS = {
    "orders": TableStats(
        rows=10_000_000,
        null_ratio={"customer_id": 0.01, "status": 0.0},
        skew_columns={"customer_id": 0.40}
    ),
    "customers": TableStats(
        rows=2_000_000,
        null_ratio={"region": 0.02, "name": 0.0},
        skew_columns={"region": 0.60}
    ),
    "products": TableStats(
        rows=500_000,
        null_ratio={"category": 0.05},
        skew_columns={"category": 0.30}
    ),
}