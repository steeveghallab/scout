from setuptools import setup, find_packages

setup(
    name="scout",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    py_modules=["config"],
    python_requires=">=3.11",
    install_requires=[
        "click>=8.0",
        "requests>=2.31",
        "PyYAML>=6.0",
        "beautifulsoup4>=4.12",
        "lxml>=5.0",
        "feedparser>=6.0",
    ],
    extras_require={
        "browser": ["playwright>=1.40"],
    },
    entry_points={},
)
