from setuptools import find_packages, setup

setup(
    name="career-ops-hermes",
    version="1.0.0",
    description="Multi-Person AI Job Search Command Center Plugin for Hermes Agent",
    author="Career-Ops Team",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "pyyaml>=6.0",
        "requests>=2.31.0",
    ],
    extras_require={
        "jobspy": ["python-jobspy>=1.1.0"],
        "dev": ["pytest>=7.0.0"],
    },
    entry_points={
        "hermes.plugins": [
            "career_ops = career_ops:register",
        ],
        "console_scripts": [
            "career-ops = career_ops.cli:main",
        ],
    },
)
