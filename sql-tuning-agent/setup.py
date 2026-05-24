from setuptools import setup, find_packages

setup(
    name="sql-tuning-agent",
    version="0.1.0",
    description="Multi-Agent SQL pre-deployment tuning and risk analysis tool",
    author="Your Name",
    packages=find_packages(),
    install_requires=[
        "sqlglot>=23.0.0",
        "pandas>=2.0.0",
    ],
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "sql-agent=sql_tuning_agent.cli:main",
        ],
    },
)