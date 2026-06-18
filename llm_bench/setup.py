from setuptools import setup, find_packages

setup(
    name="llm_bench",
    version="0.2.0",
    packages=find_packages(include=["llm_bench", "llm_bench.*"]),
    include_package_data=True,
    entry_points={
        "console_scripts": [
            "llm_bench=llm_bench.cli:main",
        ],
    },
    install_requires=[
        "litellm>=1.0.0",
        "rich>=10.0.0",
        "tabulate>=0.9.0",
    ],
    python_requires=">=3.10",
    description="Personal LLM Benchmark Tool — compare models from any provider or router",
)
