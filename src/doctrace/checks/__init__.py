"""Integrity checks, one module per family. Each returns a list of Finding objects."""

from doctrace.checks import balance, formats, payslip, structure

__all__ = ["balance", "formats", "payslip", "structure"]
