"""Typed, bounded IEC-style expression compilation for FBD authoring.

This module is deliberately separate from LogicEngine scan execution. It parses
a documented expression subset, resolves identifiers against stable FBD scope,
checks operand types, and evaluates only the resulting immutable AST.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Any, Mapping

from .fbd import FBDDocument, FBDExpressionBinding, FBDModelError, FBDVariable

_NUMERIC = frozenset({
    "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT",
    "BYTE", "WORD", "DWORD", "LWORD", "REAL", "LREAL",
})
_INTEGER = _NUMERIC - {"REAL", "LREAL"}
_TOKEN = re.compile(
    r"(?P<SPACE>\s+)|(?P<NUMBER>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)|"
    r"(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)|(?P<OP><=|>=|<>|:=|[()+*/%=<>-])"
)
_KEYWORDS = {"AND", "OR", "XOR", "NOT", "MOD", "TRUE", "FALSE"}
_MAX_EXPRESSION_LENGTH = 4096
_MAX_EXPRESSION_TOKENS = 512
_MAX_EXPRESSION_DEPTH = 64
_MAX_EVALUATION_NODES = 512
_INTEGER_BOUNDS = {
    "SINT": (-(2**7), 2**7 - 1), "INT": (-(2**15), 2**15 - 1),
    "DINT": (-(2**31), 2**31 - 1), "LINT": (-(2**63), 2**63 - 1),
    "USINT": (0, 2**8 - 1), "UINT": (0, 2**16 - 1),
    "UDINT": (0, 2**32 - 1), "ULINT": (0, 2**64 - 1),
    "BYTE": (0, 2**8 - 1), "WORD": (0, 2**16 - 1),
    "DWORD": (0, 2**32 - 1), "LWORD": (0, 2**64 - 1),
}
_PRECEDENCE = {
    "OR": 1, "XOR": 2, "AND": 3,
    "=": 4, "<>": 4, "<": 4, "<=": 4, ">": 4, ">=": 4,
    "+": 5, "-": 5, "*": 6, "/": 6, "MOD": 6,
}


@dataclass(frozen=True, slots=True)
class FBDExpressionNode:
    kind: str
    data_type: str
    value: Any = None
    variable_id: str | None = None
    children: tuple["FBDExpressionNode", ...] = ()
    start: int = 0
    end: int = 0


@dataclass(frozen=True, slots=True)
class FBDExpression:
    source: str
    root: FBDExpressionNode
    referenced_variables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlannedFBDExpression:
    """One compiled expression and its expression-driven variable dependencies."""

    binding: FBDExpressionBinding
    expression: FBDExpression
    dependencies: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    value: str
    start: int
    end: int


class _Parser:
    def __init__(self, source: str, document: FBDDocument, page_id: str, node_id: str):
        self.source = source
        self.document = document
        self.page_id = page_id
        self.node_id = node_id
        self.tokens = self._tokenize(source)
        self.index = 0
        self.references: list[str] = []
        self.depth = 0

    @staticmethod
    def _tokenize(source: str) -> tuple[_Token, ...]:
        if len(source) > _MAX_EXPRESSION_LENGTH:
            raise FBDModelError(
                f"FBD expression exceeds the {_MAX_EXPRESSION_LENGTH}-character limit."
            )
        tokens = []
        offset = 0
        while offset < len(source):
            match = _TOKEN.match(source, offset)
            if match is None:
                raise FBDModelError(
                    f"Unsupported expression character at offset {offset}."
                )
            kind = match.lastgroup
            value = match.group()
            if kind != "SPACE":
                if len(tokens) >= _MAX_EXPRESSION_TOKENS:
                    raise FBDModelError(
                        f"FBD expression exceeds the {_MAX_EXPRESSION_TOKENS}-token limit."
                    )
                tokens.append(_Token(kind or "", value, offset, match.end()))
            offset = match.end()
        tokens.append(_Token("EOF", "", len(source), len(source)))
        return tuple(tokens)

    @property
    def current(self) -> _Token:
        return self.tokens[self.index]

    def take(self) -> _Token:
        token = self.current
        self.index += 1
        return token

    def expect(self, value: str) -> _Token:
        if self.current.value != value:
            raise FBDModelError(
                f"Expected {value!r} at expression offset {self.current.start}."
            )
        return self.take()

    def parse(self) -> FBDExpression:
        if not self.source.strip():
            raise FBDModelError("FBD expression cannot be empty.")
        root = self.expression(0)
        if self.current.kind != "EOF":
            raise FBDModelError(
                f"Unexpected token {self.current.value!r} at expression offset "
                f"{self.current.start}."
            )
        return FBDExpression(
            self.source, root, tuple(dict.fromkeys(self.references))
        )

    def expression(self, minimum: int) -> FBDExpressionNode:
        self.depth += 1
        if self.depth > _MAX_EXPRESSION_DEPTH:
            self.depth -= 1
            raise FBDModelError(
                f"FBD expression nesting exceeds the {_MAX_EXPRESSION_DEPTH}-level limit."
            )
        try:
            return self._expression_body(minimum)
        finally:
            self.depth -= 1

    def _expression_body(self, minimum: int) -> FBDExpressionNode:
        token = self.take()
        if token.kind == "NUMBER":
            if any(char in token.value for char in ".eE"):
                value = float(token.value)
                if not math.isfinite(value):
                    raise FBDModelError("Numeric literal must be finite.")
                left = FBDExpressionNode("literal", "LREAL", value, start=token.start, end=token.end)
            else:
                left = FBDExpressionNode("literal", "LINT", int(token.value), start=token.start, end=token.end)
        elif token.kind == "IDENT" and token.value.upper() in {"TRUE", "FALSE"}:
            left = FBDExpressionNode("literal", "BOOL", token.value.upper() == "TRUE", start=token.start, end=token.end)
        elif token.kind == "IDENT" and token.value.upper() == "NOT":
            operand = self.expression(7)
            self._require(operand.data_type == "BOOL", "NOT requires a BOOL operand.")
            left = FBDExpressionNode("unary", "BOOL", "NOT", children=(operand,), start=token.start, end=operand.end)
        elif token.value in {"+", "-"}:
            operand = self.expression(7)
            self._require(operand.data_type in _NUMERIC, f"{token.value} requires a numeric operand.")
            left = FBDExpressionNode("unary", operand.data_type, token.value, children=(operand,), start=token.start, end=operand.end)
        elif token.value == "(":
            left = self.expression(0)
            closing = self.expect(")")
            left = FBDExpressionNode(left.kind, left.data_type, left.value, left.variable_id, left.children, token.start, closing.end) if left.kind == "literal" else FBDExpressionNode("group", left.data_type, children=(left,), start=token.start, end=closing.end)
        elif token.kind == "IDENT":
            try:
                variable = self.document.resolve_variable_reference(
                    token.value, page_id=self.page_id, node_id=self.node_id
                )
            except FBDModelError as exc:
                raise FBDModelError(
                    f"{exc} (expression offset {token.start})"
                ) from exc
            if variable.data_type not in _NUMERIC and variable.data_type != "BOOL":
                raise FBDModelError(
                    f"Variable {variable.name!r} has IEC type {variable.data_type}, "
                    "which is not supported by the FBD expression language."
                )
            self.references.append(variable.variable_id)
            left = FBDExpressionNode(
                "variable", variable.data_type, variable_id=variable.variable_id,
                start=token.start, end=token.end,
            )
        else:
            raise FBDModelError(
                f"Expected literal, variable or parenthesized expression at offset {token.start}."
            )

        while self.current.value.upper() in _PRECEDENCE:
            operator = self.current.value.upper()
            precedence = _PRECEDENCE[operator]
            if precedence < minimum:
                break
            self.take()
            right = self.expression(precedence + 1)
            result_type = self._binary_type(operator, left.data_type, right.data_type)
            left = FBDExpressionNode(
                "binary", result_type, operator, children=(left, right),
                start=left.start, end=right.end,
            )
        return left

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise FBDModelError(message)

    @classmethod
    def _binary_type(cls, op: str, left: str, right: str) -> str:
        if op in {"AND", "OR", "XOR"}:
            cls._require(left == right == "BOOL", f"{op} requires two BOOL operands.")
            return "BOOL"
        if op in {"=", "<>", "<", "<=", ">", ">="}:
            cls._require(
                (left == right and (left in _NUMERIC or op in {"=", "<>"}))
                or (left in _NUMERIC and right in _NUMERIC),
                "Comparison operands must have compatible IEC types; BOOL supports only = and <>.",
            )
            return "BOOL"
        cls._require(left in _NUMERIC and right in _NUMERIC, f"{op} requires numeric operands.")
        if op == "MOD":
            cls._require(left in _INTEGER and right in _INTEGER, "MOD requires integer operands.")
            return "LINT"
        if op == "/":
            return "LREAL"
        return "LREAL" if "REAL" in {left, right} or "LREAL" in {left, right} else "LINT"


def compile_fbd_expression(
    source: str, document: FBDDocument, *, page_id: str, node_id: str
) -> FBDExpression:
    """Parse and type-check the supported IEC expression subset.

    Grammar: numeric/BOOL literals, identifiers, parentheses, unary + - NOT,
    arithmetic + - * / MOD, comparisons, and Boolean AND/OR/XOR. No calls,
    assignments, member access, strings, implicit truthiness or Python eval.
    """
    if not isinstance(source, str):
        raise FBDModelError("FBD expression source must be a string.")
    if not isinstance(document, FBDDocument):
        raise FBDModelError("document must be an FBDDocument.")
    return _Parser(source, document, page_id, node_id).parse()


def compile_fbd_expression_plan(
    document: FBDDocument,
) -> tuple[PlannedFBDExpression, ...]:
    """Compile expression bindings and return a deterministic dependency order.

    Dependencies are expressed in stable target-variable IDs. A binding that
    reads another expression-driven variable is scheduled after that variable's
    binding. Cycles fail closed with an explicit variable-ID cycle path.
    """
    if not isinstance(document, FBDDocument):
        raise FBDModelError("document must be an FBDDocument.")
    bindings_by_target = {
        binding.target_variable_id: binding
        for binding in document.expression_bindings
    }
    compiled_by_target: dict[str, FBDExpression] = {}
    dependencies: dict[str, tuple[str, ...]] = {}
    for target_id, binding in bindings_by_target.items():
        expression = compile_fbd_expression(
            binding.source, document, page_id=binding.page_id, node_id=binding.node_id
        )
        compiled_by_target[target_id] = expression
        dependencies[target_id] = tuple(sorted(
            set(expression.referenced_variables).intersection(bindings_by_target)
        ))

    indegree = {target_id: len(items) for target_id, items in dependencies.items()}
    dependents: dict[str, set[str]] = {target_id: set() for target_id in bindings_by_target}
    for target_id, required in dependencies.items():
        for dependency_id in required:
            dependents[dependency_id].add(target_id)

    ready = sorted(target_id for target_id, degree in indegree.items() if degree == 0)
    ordered_targets: list[str] = []
    while ready:
        target_id = ready.pop(0)
        ordered_targets.append(target_id)
        for dependent_id in sorted(dependents[target_id]):
            indegree[dependent_id] -= 1
            if indegree[dependent_id] == 0:
                ready.append(dependent_id)
                ready.sort()

    if len(ordered_targets) != len(bindings_by_target):
        remaining = {target_id for target_id, degree in indegree.items() if degree > 0}
        visiting: list[str] = []
        visited: set[str] = set()
        cycle: tuple[str, ...] = ()

        def find_cycle(target_id: str) -> tuple[str, ...]:
            nonlocal cycle
            if target_id in visiting:
                start = visiting.index(target_id)
                return tuple((*visiting[start:], target_id))
            if target_id in visited:
                return ()
            visiting.append(target_id)
            for dependency_id in dependencies[target_id]:
                if dependency_id in remaining:
                    found = find_cycle(dependency_id)
                    if found:
                        return found
            visiting.pop()
            visited.add(target_id)
            return ()

        for target_id in sorted(remaining):
            cycle = find_cycle(target_id)
            if cycle:
                break
        path = " -> ".join(cycle or tuple(sorted(remaining)))
        raise FBDModelError(f"Cyclic FBD expression dependency: {path}.")

    return tuple(
        PlannedFBDExpression(
            binding=bindings_by_target[target_id],
            expression=compiled_by_target[target_id],
            dependencies=dependencies[target_id],
        )
        for target_id in ordered_targets
    )


def evaluate_fbd_expression(
    expression: FBDExpression, values: Mapping[str, Any]
) -> Any:
    """Evaluate a compiled expression against values keyed by stable variable ID."""
    if not isinstance(expression, FBDExpression):
        raise FBDModelError("expression must be a compiled FBDExpression.")
    if not isinstance(values, Mapping):
        raise FBDModelError("expression values must be a variable-ID mapping.")

    evaluation_nodes = 0

    def evaluate(node: FBDExpressionNode, depth: int = 0) -> Any:
        nonlocal evaluation_nodes
        evaluation_nodes += 1
        if evaluation_nodes > _MAX_EVALUATION_NODES:
            raise FBDModelError(
                f"FBD expression exceeds the {_MAX_EVALUATION_NODES}-node evaluation limit."
            )
        if depth > _MAX_EXPRESSION_DEPTH:
            raise FBDModelError(
                f"FBD expression evaluation exceeds the {_MAX_EXPRESSION_DEPTH}-level nesting limit."
            )
        if not isinstance(node, FBDExpressionNode):
            raise FBDModelError("FBD expression contains an invalid AST node.")
        if node.kind == "literal":
            if node.children or node.variable_id is not None:
                raise FBDModelError("FBD literal AST node has an invalid shape.")
            _validate_runtime_value(node.data_type, node.value)
            return node.value
        if node.kind == "variable":
            if node.children or not isinstance(node.variable_id, str) or not node.variable_id:
                raise FBDModelError("FBD variable AST node has an invalid shape.")
            if node.variable_id not in values:
                raise FBDModelError(f"Missing expression value for variable {node.variable_id!r}.")
            value = values[node.variable_id]
            _validate_runtime_value(node.data_type, value)
            return value
        if node.kind == "group":
            if len(node.children) != 1 or node.value is not None or node.variable_id is not None:
                raise FBDModelError("FBD group AST node has an invalid shape.")
            return evaluate(node.children[0], depth + 1)
        if node.kind == "unary":
            if (
                len(node.children) != 1
                or node.value not in {"+", "-", "NOT"}
                or node.variable_id is not None
            ):
                raise FBDModelError("FBD unary AST node has an invalid shape.")
            value = evaluate(node.children[0], depth + 1)
            if node.value == "NOT":
                if node.data_type != "BOOL" or not isinstance(value, bool):
                    raise FBDModelError("NOT requires a BOOL AST operand.")
                return not value
            if node.data_type not in _NUMERIC or isinstance(value, bool) or not isinstance(value, (int, float)):
                raise FBDModelError("Unary arithmetic requires a numeric AST operand.")
            return value if node.value == "+" else -value
        if node.kind != "binary" or len(node.children) != 2:
            raise FBDModelError("FBD expression contains an unsupported AST node shape.")
        left, right = (evaluate(child, depth + 1) for child in node.children)
        operations = {
            "+": lambda: left + right, "-": lambda: left - right,
            "*": lambda: left * right, "/": lambda: left / right,
            "MOD": lambda: left % right, "AND": lambda: left and right,
            "OR": lambda: left or right, "XOR": lambda: bool(left) ^ bool(right),
            "=": lambda: left == right, "<>": lambda: left != right,
            "<": lambda: left < right, "<=": lambda: left <= right,
            ">": lambda: left > right, ">=": lambda: left >= right,
        }
        if node.value not in operations:
            raise FBDModelError(f"Unsupported FBD expression operator {node.value!r}.")
        if node.value in {"/", "MOD"} and right == 0:
            raise FBDModelError(f"{node.value} division by zero in FBD expression.")
        try:
            result = operations[node.value]()
        except (ArithmeticError, TypeError, ValueError) as exc:
            raise FBDModelError(f"FBD expression evaluation failed for {node.value}.") from exc
        if isinstance(result, float) and not math.isfinite(result):
            raise FBDModelError("FBD expression produced a non-finite numeric result.")
        return result

    result = evaluate(expression.root)
    _validate_runtime_value(expression.root.data_type, result)
    return result


def _validate_runtime_value(data_type: str, value: Any) -> None:
    if data_type == "BOOL":
        valid = isinstance(value, bool)
    elif data_type in _INTEGER:
        valid = isinstance(value, int) and not isinstance(value, bool)
        if valid and data_type in _INTEGER_BOUNDS:
            lower, upper = _INTEGER_BOUNDS[data_type]
            valid = lower <= value <= upper
    elif data_type in {"REAL", "LREAL"}:
        valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))
    else:
        valid = False
    if not valid:
        raise FBDModelError(f"Runtime expression value is invalid for IEC type {data_type}.")


__all__ = [
    "FBDExpressionNode", "FBDExpression", "PlannedFBDExpression",
    "compile_fbd_expression", "compile_fbd_expression_plan",
    "evaluate_fbd_expression",
]
