"""E-commerce Order Analyzer package."""

from .core import analyze, analyze_file, normalize_orders, read_orders

__all__ = ["analyze", "analyze_file", "normalize_orders", "read_orders"]
__version__ = "0.1.0"
