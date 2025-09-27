import ast
from pathlib import Path

def python_ast_hints(text: str) -> dict:
    hints = {"asserts": [], "docstrings": []}
    try:
        tree = ast.parse(text)
    except Exception:
        return hints

    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            try:
                src = ast.unparse(node.test) if hasattr(ast, "unparse") else ""
            except Exception:
                src = ""
            hints["asserts"].append({"lineno": getattr(node, "lineno", None), "expr": src})
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            ds = ast.get_docstring(node)
            if ds:
                name = getattr(node, "name", "module")
                hints["docstrings"].append({"owner": name, "text": ds})
    return hints

