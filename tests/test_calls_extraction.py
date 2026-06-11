"""Verify AST-based call extraction (Phase 26 Sprint 2.3).

Tests SymbolVisitor.visit_Call() on simple Name() and Attribute().chain()
calls, _resolve_call_target() tuple returns, and PythonSymbolExtractor.extract_calls().
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "extractors"))

from python_symbol_extractor import SymbolVisitor, PythonSymbolExtractor


# ── Helpers ─────────────────────────────────────────────────────────────────

def _parse_calls(source: str, module_name: str = "test_module") -> list:
    """Parse a Python source string and return extracted calls."""
    import ast
    visitor = SymbolVisitor(
        file_path=Path(f"{module_name}.py"),
        file_id="file_test123",
        module_name=module_name,
    )
    tree = ast.parse(source)
    visitor.visit(tree)
    return visitor.calls


# ── visit_Call tests ────────────────────────────────────────────────────────

class TestVisitCall:
    def test_simple_function_call(self):
        """detect foo() inside a function."""
        source = """
def outer():
    foo()
"""
        calls = _parse_calls(source)
        assert len(calls) >= 1, f"Expected at least 1 call, got {len(calls)}"
        call = calls[0]
        assert call["callee_expression"] == "foo"
        assert call["callee_qualified_name"] == "foo"
        assert "caller_qualified_name" in call

    def test_method_call_on_object(self):
        """detect obj.method() inside a function."""
        source = """
def handler():
    db.save()
"""
        calls = _parse_calls(source)
        assert len(calls) >= 1
        call = calls[0]
        assert call["callee_expression"] == "db.save"
        assert call["callee_qualified_name"] == "db.save"

    def test_chained_attribute_call(self):
        """detect a.b.c() inside a function."""
        source = """
def process():
    util.helper.format()
"""
        calls = _parse_calls(source)
        assert len(calls) >= 1
        call = calls[0]
        assert call["callee_expression"] == "util.helper.format"

    def test_multiple_calls_in_same_function(self):
        """detect multiple calls inside one function."""
        source = """
def multi():
    init()
    setup()
    run()
"""
        calls = _parse_calls(source)
        # 3 distinct calls: init, setup, run
        expressions = {c["callee_expression"] for c in calls}
        assert expressions >= {"init", "setup", "run"}

    def test_module_level_calls_ignored(self):
        """module-level calls (not inside a function) are ignored."""
        source = """
x = setup()
"""
        calls = _parse_calls(source)
        assert len(calls) == 0, "Module-level calls should be ignored"

    def test_class_body_calls_ignored(self):
        """calls in class body (not inside a method) are ignored."""
        source = """
class MyClass:
    value = default_value()
"""
        calls = _parse_calls(source)
        assert len(calls) == 0, "Class body calls should be ignored"

    def test_nested_function_call(self):
        """detect call inside a nested function."""
        source = """
def outer():
    def inner():
        helper()
    inner()
"""
        calls = _parse_calls(source)
        assert len(calls) >= 1
        helper_calls = [c for c in calls if c["callee_expression"] == "helper"]
        assert len(helper_calls) >= 1

    def test_call_line_number(self):
        """call record includes the source line number."""
        source = """
def fn():
    target()
"""
        calls = _parse_calls(source)
        assert len(calls) >= 1
        assert calls[0]["start_line"] == 3  # source line 3

    def test_call_has_file_id(self):
        """every call record includes the file_id."""
        source = """
def fn():
    foo()
"""
        calls = _parse_calls(source)
        assert all(c["file_id"] == "file_test123" for c in calls)


# ── _resolve_call_target tests ──────────────────────────────────────────────

class TestResolveCallTarget:
    def test_simple_name(self):
        import ast
        node = ast.parse("foo()").body[0].value
        visitor = SymbolVisitor(Path("test.py"), "f1", "test")
        expr, qname = visitor._resolve_call_target(node.func)
        assert expr == "foo"
        assert qname == "foo"

    def test_attribute_chain(self):
        import ast
        node = ast.parse("obj.method()").body[0].value
        visitor = SymbolVisitor(Path("test.py"), "f1", "test")
        expr, qname = visitor._resolve_call_target(node.func)
        assert expr == "obj.method"
        assert qname == "obj.method"

    def test_subscript_skipped(self):
        import ast
        node = ast.parse("d['key']()").body[0].value
        visitor = SymbolVisitor(Path("test.py"), "f1", "test")
        expr, qname = visitor._resolve_call_target(node.func)
        assert expr is None

    def test_lambda_skipped(self):
        import ast
        node = ast.parse("x = lambda: 1").body[0].value
        visitor = SymbolVisitor(Path("test.py"), "f1", "test")
        expr, qname = visitor._resolve_call_target(node)
        assert expr is None


# ── PythonSymbolExtractor integration test ──────────────────────────────────

class TestPythonSymbolExtractorCalls:
    def test_extract_calls_from_file(self):
        """End-to-end: parse a temp .py file and extract calls."""
        source = """
def process_data():
    validate()
    db.save()
    logger.info("done")

def validate():
    check_format()
"""
        import os
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(source)
            tmp_path = f.name

        try:
            extractor = PythonSymbolExtractor(
                project_root=os.path.dirname(tmp_path),
                files_metadata=[
                    {
                        "file_id": "file_test999",
                        "path": os.path.basename(tmp_path),
                        "extension": ".py",
                    }
                ],
            )
            extractor.extract()
            calls = extractor.extract_calls()

            expressions = {c["callee_expression"] for c in calls}
            assert "validate" in expressions
            assert "db.save" in expressions
            assert "logger.info" in expressions
            assert "check_format" in expressions
        finally:
            os.unlink(tmp_path)

    def test_empty_extract_calls(self):
        """extract_calls() returns empty list before extract()."""
        extractor = PythonSymbolExtractor(".", [])
        assert extractor.extract_calls() == []