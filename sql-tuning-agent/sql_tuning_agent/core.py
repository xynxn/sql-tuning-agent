import sqlglot
from sqlglot import parse_one
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from .mock_stats import MOCK_STATS


# ==================== 数据模型 ====================
class RiskLevel(Enum):
    LOW = "低风险"
    MEDIUM = "中风险"
    HIGH = "高风险"


@dataclass
class TableStats:
    """模拟表统计信息"""
    rows: int
    null_ratio: Dict[str, float]      # 各列空值比例
    skew_columns: Dict[str, float]    # 热点倾斜列 -> 热点值占比


@dataclass
class SQLAnalysis:
    sql: str
    tables: List[str]
    join_conditions: List[str]
    where_columns: List[str]
    select_columns: List[str]


@dataclass
class RiskReport:
    sql: str
    risk_level: RiskLevel
    temp_table_size_mb: float
    suggestion: str
    recommended_indexes: List[str]


# ==================== Agent 实现 ====================
class SQLParserAgent:
    def analyze(self, sql: str) -> SQLAnalysis:
        try:
            parsed = parse_one(sql, dialect="mysql")
            tables = [t.name for t in parsed.find_all(sqlglot.expressions.Table)]
            # 提取 join 条件（简化：从 where 中提取等值条件作为 Join 条件）
            join_conds = []
            where_conds = parsed.find_all(sqlglot.expressions.Where)
            for w in where_conds:
                for eq in w.find_all(sqlglot.expressions.EQ):
                    join_conds.append(eq.sql())
            # 提取 where 中用到的列（不含 join 条件）
            where_cols = []
            for w in where_conds:
                for col in w.find_all(sqlglot.expressions.Column):
                    where_cols.append(col.sql())
            select_cols = [c.alias_or_name for c in parsed.find_all(sqlglot.expressions.Column)]
            return SQLAnalysis(sql, tables, join_conds[:3], list(set(where_cols)), select_cols)
        except Exception as e:
            return SQLAnalysis(sql, [], [], [], [])


class DataSimulatorAgent:
    def simulate_extreme_distribution(self, analysis: SQLAnalysis) -> Dict[str, Any]:
        """模拟极端数据分布：热点倾斜 + 全空值"""
        result = {"skew_impact": {}, "null_impact": {}}
        for table in analysis.tables:
            stats = MOCK_STATS.get(table)
            if not stats:
                continue
            # 检查 join 列是否有倾斜
            for cond in analysis.join_conditions:
                for skew_col, skew_ratio in stats.skew_columns.items():
                    if skew_col in cond:
                        result["skew_impact"][cond] = {
                            "table": table,
                            "skew_column": skew_col,
                            "hot_value_ratio": skew_ratio,
                            "risk": "Join 键高度倾斜 => 哈希表分布不均，可能导致 OOM" if skew_ratio > 0.3 else "低倾斜影响"
                        }
            # 检查 where 列空值
            for col in analysis.where_columns:
                null_ratio = stats.null_ratio.get(col, 0.0)
                if null_ratio > 0.1:
                    result["null_impact"][col] = f"空值比例 {null_ratio:.1%}，可能导致谓词失效或结果异常"
        return result


class CostPredictorAgent:
    def predict_temp_table_size(self, analysis: SQLAnalysis, skew_info: Dict) -> tuple[RiskLevel, float]:
        """
        简化版代价模型：根据表大小、Join 选择性、倾斜因子预估中间结果行数
        """
        if not analysis.tables:
            return RiskLevel.LOW, 0.0

        # 获取最大表作为驱动表假设
        base_rows = max([MOCK_STATS.get(t, TableStats(rows=1000, null_ratio={}, skew_columns={})).rows for t in analysis.tables])
        # 默认 Join 选择性（无过滤条件时每个左行匹配右行数）
        selectivity = 0.1  # 假设平均每个订单匹配 0.1 个客户（实际由键分布决定）
        estimated_rows = base_rows * selectivity

        # 倾斜惩罚：如果存在高度倾斜的 join 列，膨胀系数增加
        skew_penalty = 1.0
        for info in skew_info.get("skew_impact", {}).values():
            if info.get("hot_value_ratio", 0) > 0.3:
                skew_penalty *= (1 + info["hot_value_ratio"] * 2)  # 倾斜率 40% => 膨胀 1.8 倍

        final_rows = estimated_rows * skew_penalty
        # 估算临时表大小（假设每行 200 字节）
        temp_size_mb = (final_rows * 200) / (1024 * 1024)

        if temp_size_mb > 500:
            return RiskLevel.HIGH, temp_size_mb
        elif temp_size_mb > 100:
            return RiskLevel.MEDIUM, temp_size_mb
        else:
            return RiskLevel.LOW, temp_size_mb


class IndexAdvisorAgent:
    def recommend(self, analysis: SQLAnalysis) -> List[str]:
        indexes = []
        # 根据 where 列推荐单列索引
        for col in analysis.where_columns:
            if "." in col:
                table_col = col
            else:
                if analysis.tables:
                    table_col = f"{analysis.tables[0]}.{col}"
                else:
                    table_col = col
            indexes.append(f"CREATE INDEX idx_{col.replace('.', '_')} ON {table_col};")
        # 根据 join 条件推荐复合索引（简化：提取等值列）
        for cond in analysis.join_conditions:
            parts = cond.replace("=", " ").split()
            for part in parts:
                if "." in part and not part.isdigit():
                    table_col = part
                    indexes.append(f"CREATE INDEX idx_join_{table_col.replace('.', '_')} ON {table_col};")
        return list(set(indexes))[:3]


# ==================== 主控 Orchestrator ====================
class SQLTuningOrchestrator:
    def __init__(self):
        self.parser = SQLParserAgent()
        self.simulator = DataSimulatorAgent()
        self.cost_predictor = CostPredictorAgent()
        self.index_advisor = IndexAdvisorAgent()

    def analyze_single_sql(self, sql: str) -> RiskReport:
        analysis = self.parser.analyze(sql)
        if not analysis.tables:
            return RiskReport(sql, RiskLevel.LOW, 0.0, "SQL 解析失败或未涉及表查询", [])

        skew_null_info = self.simulator.simulate_extreme_distribution(analysis)
        risk_level, temp_size = self.cost_predictor.predict_temp_table_size(analysis, skew_null_info)
        indexes = self.index_advisor.recommend(analysis)

        suggestion = f"预测临时表大小约 {temp_size:.2f} MB，等级: {risk_level.value}。"
        if risk_level == RiskLevel.HIGH:
            suggestion += " 建议：避免大表直接 Join，可先对倾斜键进行打散（加随机数），或改为分段聚合再 Join。"
            if skew_null_info.get("skew_impact"):
                suggestion += " 检测到 Join 键热点倾斜，哈希 Join 可能导致内存溢出。"
        elif risk_level == RiskLevel.MEDIUM:
            suggestion += " 建议：检查 Join 顺序，将过滤后较小的表作为驱动表。"
        else:
            suggestion += " 风险可控。"

        if indexes:
            suggestion += f" 推荐索引: {'; '.join(indexes)}"

        return RiskReport(sql, risk_level, temp_size, suggestion, indexes)

    def analyze_batch(self, sql_list: List[str], max_workers: int = 4) -> List[RiskReport]:
        """多 Agent 并行评估多条 SQL"""
        reports = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_sql = {executor.submit(self.analyze_single_sql, sql): sql for sql in sql_list}
            for future in as_completed(future_to_sql):
                try:
                    report = future.result()
                    reports.append(report)
                except Exception as e:
                    sql = future_to_sql[future]
                    reports.append(RiskReport(sql, RiskLevel.LOW, 0.0, f"分析失败: {str(e)}", []))
        return reports