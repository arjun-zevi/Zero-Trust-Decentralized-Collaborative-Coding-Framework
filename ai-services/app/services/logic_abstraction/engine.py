"""Logic abstraction utilities built on Python AST."""

from __future__ import annotations

import ast
import builtins
import keyword
from dataclasses import dataclass


def _is_eligible_identifier(name: str) -> bool:
    if not name.isidentifier():
        return False
    if keyword.iskeyword(name):
        return False
    if name in dir(builtins):
        return False
    if name.startswith("__") and name.endswith("__"):
        return False
    return True


class _IdentifierCollector(ast.NodeVisitor):
    def __init__(self) -> None:
        self.function_names: list[str] = []
        self.variable_names: list[str] = []
        self._seen_functions: set[str] = set()
        self._seen_variables: set[str] = set()

    def _track_function(self, name: str) -> None:
        if _is_eligible_identifier(name) and name not in self._seen_functions:
            self._seen_functions.add(name)
            self.function_names.append(name)

    def _track_variable(self, name: str) -> None:
        if _is_eligible_identifier(name) and name not in self._seen_variables:
            self._seen_variables.add(name)
            self.variable_names.append(name)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._track_function(node.name)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._track_function(node.name)
        self.generic_visit(node)

    def visit_arg(self, node: ast.arg) -> None:
        self._track_variable(node.arg)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Param)):
            self._track_variable(node.id)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if isinstance(node.name, str):
            self._track_variable(node.name)
        self.generic_visit(node)


class _IdentifierAbstractor(ast.NodeTransformer):
    def __init__(self, function_map: dict[str, str], variable_map: dict[str, str]) -> None:
        self.function_map = function_map
        self.variable_map = variable_map

    def _replace(self, name: str) -> str:
        return self.function_map.get(name, self.variable_map.get(name, name))

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        node.name = self.function_map.get(node.name, node.name)
        return self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:
        node.name = self.function_map.get(node.name, node.name)
        return self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> ast.AST:
        node.id = self._replace(node.id)
        return self.generic_visit(node)

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = self.variable_map.get(node.arg, node.arg)
        return self.generic_visit(node)

    def visit_Global(self, node: ast.Global) -> ast.AST:
        node.names = [self.variable_map.get(name, name) for name in node.names]
        return self.generic_visit(node)

    def visit_Nonlocal(self, node: ast.Nonlocal) -> ast.AST:
        node.names = [self.variable_map.get(name, name) for name in node.names]
        return self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> ast.AST:
        if isinstance(node.name, str):
            node.name = self.variable_map.get(node.name, node.name)
        return self.generic_visit(node)


@dataclass
class AbstractionResult:
    abstracted_code: str
    functions: list[str]
    variables: list[str]
    mapping: dict[str, dict[str, str]]


def abstract_python_code(source_code: str) -> AbstractionResult:
    """
    Abstract Python identifiers with generic names.

    Returns:
      - abstracted code
      - detected function names
      - detected variable names
      - mapping dictionary for reconstruction
    """
    tree = ast.parse(source_code)

    collector = _IdentifierCollector()
    collector.visit(tree)

    function_map_original_to_abstract = {
        name: f"f{index + 1}" for index, name in enumerate(collector.function_names)
    }
    variable_map_original_to_abstract = {
        name: f"v{index + 1}" for index, name in enumerate(collector.variable_names)
    }

    abstractor = _IdentifierAbstractor(
        function_map=function_map_original_to_abstract,
        variable_map=variable_map_original_to_abstract,
    )
    transformed_tree = abstractor.visit(tree)
    ast.fix_missing_locations(transformed_tree)

    abstracted_code = ast.unparse(transformed_tree)

    function_map_abstract_to_original = {
        abstract: original for original, abstract in function_map_original_to_abstract.items()
    }
    variable_map_abstract_to_original = {
        abstract: original for original, abstract in variable_map_original_to_abstract.items()
    }

    mapping = {
        "functions": function_map_abstract_to_original,
        "variables": variable_map_abstract_to_original,
        "original_to_abstract": {
            "functions": function_map_original_to_abstract,
            "variables": variable_map_original_to_abstract,
        },
    }

    return AbstractionResult(
        abstracted_code=abstracted_code,
        functions=collector.function_names,
        variables=collector.variable_names,
        mapping=mapping,
    )


def reconstruct_python_code(abstracted_code: str, mapping: dict[str, dict[str, str]]) -> str:
    """Reconstruct abstracted code using abstract->original mapping."""
    function_reverse_map = mapping.get("functions", {})
    variable_reverse_map = mapping.get("variables", {})

    class _Reconstructor(ast.NodeTransformer):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
            node.name = function_reverse_map.get(node.name, node.name)
            return self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:
            node.name = function_reverse_map.get(node.name, node.name)
            return self.generic_visit(node)

        def visit_Name(self, node: ast.Name) -> ast.AST:
            node.id = function_reverse_map.get(node.id, variable_reverse_map.get(node.id, node.id))
            return self.generic_visit(node)

        def visit_arg(self, node: ast.arg) -> ast.AST:
            node.arg = variable_reverse_map.get(node.arg, node.arg)
            return self.generic_visit(node)

    tree = ast.parse(abstracted_code)
    restored_tree = _Reconstructor().visit(tree)
    ast.fix_missing_locations(restored_tree)
    return ast.unparse(restored_tree)
