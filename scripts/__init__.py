"""Adversary Framework: generator–evaluator–refiner loop for engineering outputs.

This package contains the orchestration loop, cache helpers, and task plugins.
The package directory is kept importable both as a package and as a flat
``sys.path`` entry so the existing ``from cache import ...`` and
``from tasks.base_task import ...`` imports keep working.
"""
