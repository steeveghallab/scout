from setuptools import setup, find_packages

setup(
    name="scout",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    python_requires=">=3.11",
    install_requires=[
        "click>=8.0",
        "sqlalchemy>=2.0",
        "alembic>=1.13",
        "pydantic>=2.0",
        "jinja2>=3.1",
        "requests>=2.31",
        "PyYAML>=6.0",
        "anthropic>=0.30",
    ],
    entry_points={
        "console_scripts": [
            "scout=cli:main",
        ],
    },
)
