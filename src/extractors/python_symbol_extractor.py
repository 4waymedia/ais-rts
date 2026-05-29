# ****************************************************************************************
# File: python_symbol_extractor.py
# Location: extractors/
# Description: Extracts Python symbols from source files using AST for AIS-RTS scope intelligence.
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# 
# Configuration:
#   - project_root: Root directory used to resolve file metadata paths.
#   - files_metadata: File discovery records containing path, extension, and file_id.
#
# Dependencies:
#   - ast
#   - json
#   - hashlib
#   - pathlib
#   - typing
#
# Usage:
#   python3 python_symbol_extractor.py
#
# Notes:
#   - Emits data/extracted/symbols.json by default when run directly.
#   - Designed as a v1 AIS-RTS extractor component.
# ****************************************************************************************

import ast
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


FunctionNode = Union[ast.FunctionDef, ast.AsyncFunctionDef]


class SymbolVisitor(ast.NodeVisitor):
    """
    AST visitor that extracts classes, functions, methods, nested functions,
    and module-level constants from a Python module.
    """

    def __init__(self, file_path: Path, file_id: str, module_name: Optional[str] = None):
        self.file_path = file_path
        self.file_id = file_id
        self.module_name = module_name or file_path.stem
        self.symbols: List[Dict[str, Any]] = []
        self.current_class: Optional[str] = None
        self.current_function_stack: List[str] = []
        # Sprint 3: call tracking
        self.calls: List[Dict[str, Any]] = []
        self._call_id_counter = 0

    # -------------------------------------------------------------------------
    # General helpers
    # -------------------------------------------------------------------------

    def _get_docstring(self, node: ast.AST) -> str:
        """Return a clean docstring for supported AST nodes."""
        docstring = ast.get_docstring(node)
        return docstring.strip() if docstring else ""

    def _unparse(self, node: ast.AST) -> str:
        """Safely convert an AST node back into source-like text."""
        try:
            return ast.unparse(node)
        except Exception:
            return ""

    def _is_private_name(self, name: str) -> bool:
        """Return True when a symbol uses Python's private-name convention."""
        return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))

    def _make_symbol_id(self, qualified_name: str, symbol_type: str, start_line: int) -> str:
        """Create a stable deterministic symbol ID."""
        raw = f"{self.file_id}:{qualified_name}:{symbol_type}:{start_line}"
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
        return f"sym_{digest}"

    def _get_decorators(self, node: FunctionNode | ast.ClassDef) -> List[str]:
        """Extract decorator expressions as strings."""
        return [self._unparse(decorator) for decorator in node.decorator_list]

    def _get_bases(self, node: ast.ClassDef) -> List[str]:
        """Extract base classes from a class definition."""
        return [self._unparse(base) for base in node.bases]

    def _module_prefix(self) -> str:
        """Return the normalized module prefix used for qualified names."""
        return self.module_name

    def _current_parent_qualified_name(self) -> Optional[str]:
        """Return the current owning symbol, if inside a class or function."""
        parts = [self._module_prefix()]
        if self.current_class:
            parts.append(self.current_class)
        parts.extend(self.current_function_stack)
        return ".".join(parts) if len(parts) > 1 else None

    def _build_qualified_name(self, name: str) -> str:
        """Build a stable fully-qualified symbol name."""
        parts = [self._module_prefix()]
        if self.current_class:
            parts.append(self.current_class)
        parts.extend(self.current_function_stack)
        parts.append(name)
        return ".".join(parts)

    # -------------------------------------------------------------------------
    # Signature helpers
    # -------------------------------------------------------------------------

    def _format_arg(self, arg: ast.arg, default: Optional[ast.AST] = None) -> str:
        """Format a function argument with optional annotation and default."""
        value = arg.arg
        if arg.annotation:
            value += f": {self._unparse(arg.annotation)}"
        if default:
            value += f" = {self._unparse(default)}"
        return value

    def _get_signature(self, node: FunctionNode) -> str:
        """Build a richer function signature including annotations and defaults."""
        args = node.args
        parts: List[str] = []

        positional_args = list(args.posonlyargs) + list(args.args)
        positional_defaults: List[Optional[ast.AST]] = [None] * (
            len(positional_args) - len(args.defaults)
        ) + list(args.defaults)

        for index, arg in enumerate(positional_args):
            parts.append(self._format_arg(arg, positional_defaults[index]))
            if args.posonlyargs and index == len(args.posonlyargs) - 1:
                parts.append("/")

        if args.vararg:
            parts.append("*" + self._format_arg(args.vararg))
        elif args.kwonlyargs:
            parts.append("*")

        for arg, default in zip(args.kwonlyargs, args.kw_defaults):
            parts.append(self._format_arg(arg, default))

        if args.kwarg:
            parts.append("**" + self._format_arg(args.kwarg))

        prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
        signature = f"{prefix}{node.name}({', '.join(parts)})"

        if node.returns:
            signature += f" -> {self._unparse(node.returns)}"

        return signature

    # -------------------------------------------------------------------------
    # Visitor methods
    # -------------------------------------------------------------------------

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified_name = self._build_qualified_name(node.name)
        parent_symbol = self._current_parent_qualified_name()

        symbol = {
            "symbol_id": self._make_symbol_id(qualified_name, "class", node.lineno),
            "file_id": self.file_id,
            "name": node.name,
            "qualified_name": qualified_name,
            "symbol_type": "class",
            "scope": "module" if not self.current_class and not self.current_function_stack else "nested",
            "parent_symbol": parent_symbol,
            "signature": f"class {node.name}",
            "decorators": self._get_decorators(node),
            "bases": self._get_bases(node),
            "start_line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "docstring_summary": self._get_docstring(node),
            "is_async": False,
            "is_private": self._is_private_name(node.name),
            "is_entrypoint": False,
        }
        self.symbols.append(symbol)

        old_class = self.current_class
        self.current_class = node.name if not old_class else f"{old_class}.{node.name}"
        self.generic_visit(node)
        self.current_class = old_class

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._handle_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._handle_function(node)

    def _handle_function(self, node: FunctionNode) -> None:
        qualified_name = self._build_qualified_name(node.name)
        parent_symbol = self._current_parent_qualified_name()
        is_nested_function = bool(self.current_function_stack)
        is_method = bool(self.current_class) and not is_nested_function

        if is_method:
            symbol_type = "method"
            scope = "class"
        elif is_nested_function:
            symbol_type = "nested_function"
            scope = "function"
        else:
            symbol_type = "function"
            scope = "module"

        decorators = self._get_decorators(node)
        is_entrypoint = node.name == "main" or any(
            decorator.endswith(".command") or decorator.endswith(".group") for decorator in decorators
        )

        symbol = {
            "symbol_id": self._make_symbol_id(qualified_name, symbol_type, node.lineno),
            "file_id": self.file_id,
            "name": node.name,
            "qualified_name": qualified_name,
            "symbol_type": symbol_type,
            "scope": scope,
            "parent_symbol": parent_symbol,
            "signature": self._get_signature(node),
            "decorators": decorators,
            "bases": [],
            "start_line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "docstring_summary": self._get_docstring(node),
            "is_async": isinstance(node, ast.AsyncFunctionDef),
            "is_private": self._is_private_name(node.name),
            "is_entrypoint": is_entrypoint,
        }
        self.symbols.append(symbol)

        self.current_function_stack.append(node.name)
        self.generic_visit(node)
        self.current_function_stack.pop()

    def visit_Call(self, node: ast.Call) -> None:
        """Track function/method calls within functions and methods."""
        # Only track calls that occur inside a function/method body
        if not self.current_class and not self.current_function_stack:
            self.generic_visit(node)
            return

        # Determine the caller: the innermost function on the stack
        if self.current_function_stack:
            caller_name = self._build_qualified_name(self.current_function_stack[-1])
        elif self.current_class:
            # Class-level call (e.g., in a class body, not inside a method)
            self.generic_visit(node)
            return
        else:
            self.generic_visit(node)
            return

        # Determine the callee from the call expression
        callee_expr, callee_qualified = self._resolve_call_target(node.func)

        if callee_expr:
            self._call_id_counter += 1
            call_id = f"call_{self._make_symbol_id(caller_name + '->' + callee_expr, 'call', node.lineno)}"

            call_record = {
                "call_id": call_id,
                "file_id": self.file_id,
                "caller_qualified_name": caller_name,
                "callee_expression": callee_expr,
                "callee_qualified_name": callee_qualified,
                "start_line": node.lineno,
            }
            self.calls.append(call_record)

        self.generic_visit(node)

    def _resolve_call_target(self, func_node: ast.AST) -> tuple:
        """Resolve a call's target to a string expression and optional qualified name.
        
        Returns:
            (expression_string, qualified_name_or_None)
        """
        if isinstance(func_node, ast.Name):
            # Simple call: foo()
            return (func_node.id, func_node.id)

        if isinstance(func_node, ast.Attribute):
            # Method/attribute call: obj.method() or module.func()
            parts = []
            current = func_node
            while isinstance(current, ast.Attribute):
                parts.insert(0, current.attr)
                current = current.value
            if isinstance(current, ast.Name):
                parts.insert(0, current.id)
                full = ".".join(parts)
                return (full, full)
            # Fallback: just the attribute chain without a root name
            full = ".".join(parts)
            return (full, None)

        if isinstance(func_node, ast.Subscript):
            # Subscripted call: dict['key']() — skip for now
            return (None, None)

        if isinstance(func_node, ast.Call):
            # Chained call: foo()() — skip the inner resolution
            return (None, None)

        # Lambdas, comprehensions, etc. — skip
        return (None, None)

    def visit_Assign(self, node: ast.Assign) -> None:
        """Extract only module-level constants from simple assignments."""
        if self.current_class or self.current_function_stack:
            return

        if isinstance(node.value, ast.Constant):
            for target in node.targets:
                self._handle_constant_target(target, node)

        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        """Extract only module-level annotated constants."""
        if self.current_class or self.current_function_stack:
            return

        if isinstance(node.target, ast.Name):
            self._handle_constant_target(node.target, node, annotation=node.annotation)

        self.generic_visit(node)

    def _handle_constant_target(
        self,
        target: ast.AST,
        node: ast.AST,
        annotation: Optional[ast.AST] = None,
    ) -> None:
        """Add a module-level constant symbol for simple name targets."""
        if not isinstance(target, ast.Name):
            return

        name = target.id
        qualified_name = f"{self._module_prefix()}.{name}"
        annotation_text = f": {self._unparse(annotation)}" if annotation else ""

        symbol = {
            "symbol_id": self._make_symbol_id(qualified_name, "constant", node.lineno),
            "file_id": self.file_id,
            "name": name,
            "qualified_name": qualified_name,
            "symbol_type": "constant",
            "scope": "module",
            "parent_symbol": None,
            "signature": f"{name}{annotation_text} = ...",
            "decorators": [],
            "bases": [],
            "start_line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "docstring_summary": "",
            "is_async": False,
            "is_private": self._is_private_name(name),
            "is_entrypoint": False,
        }
        self.symbols.append(symbol)


class PythonSymbolExtractor:
    """
    Extracts Python symbols and function calls from files discovered by the AIS-RTS file scanner.
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]]):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata
        self.symbols: List[Dict[str, Any]] = []
        self.calls: List[Dict[str, Any]] = []

    def extract(self) -> List[Dict[str, Any]]:
        """Extract symbols from all Python files in the provided file metadata."""
        self.symbols = []
        self.calls = []

        for file_info in self.files_metadata:
            if file_info.get("extension") != ".py":
                continue

            relative_path = file_info.get("path")
            if not relative_path:
                continue

            file_path = self.project_root / relative_path
            if file_path.exists():
                self._process_file(file_path, file_info)

        return self.symbols

    def extract_calls(self) -> List[Dict[str, Any]]:
        """Extract function calls from all Python files (must call extract() first)."""
        return self.calls

    def _process_file(self, file_path: Path, file_info: Dict[str, Any]) -> None:
        """Parse a Python file and collect its symbols and calls."""
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=str(file_path))

            visitor = SymbolVisitor(
                file_path=file_path,
                file_id=file_info["file_id"],
                module_name=self._module_name_from_path(file_info.get("path", file_path.name)),
            )
            visitor.visit(tree)
            self.symbols.extend(visitor.symbols)
            self.calls.extend(visitor.calls)
        except SyntaxError as error:
            print(f"Syntax error parsing {file_path}: {error}")
        except Exception as error:
            print(f"Error parsing {file_path}: {error}")

    def _module_name_from_path(self, path_value: str) -> str:
        """Convert a relative Python path into a dotted module-like name."""
        path = Path(path_value)
        parts = list(path.with_suffix("").parts)

        if parts and parts[-1] == "__init__":
            parts = parts[:-1]

        return ".".join(parts) if parts else path.stem

    def save(self, output_dir: str) -> Path:
        """Save extracted symbols to symbols.json and return the output path."""
        out_path = Path(output_dir) / "symbols.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with out_path.open("w", encoding="utf-8") as file:
            json.dump(self.symbols, file, indent=2)

        return out_path

    def save_calls(self, output_dir: str) -> Path:
        """Save extracted calls to calls.json and return the output path."""
        out_path = Path(output_dir) / "calls.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with out_path.open("w", encoding="utf-8") as file:
            json.dump(self.calls, file, indent=2)

        return out_path


if __name__ == "__main__":
    files_path = Path("data/extracted/files.json")

    if not files_path.exists():
        print("Error: files.json not found. Run discovery first.")
    else:
        with files_path.open("r", encoding="utf-8") as file:
            files_data = json.load(file)

        extractor = PythonSymbolExtractor(".", files_data)
        print("Starting symbol extraction...")
        symbols = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(symbols)} symbols.")
        print(f"Results saved to {output_path}")
