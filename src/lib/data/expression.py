"""The expression grammar shared by `--derive` and `--fit`, and evaluators for it.

An evaluator is a lark `Transformer` that turns a parsed expression into a value.
`ExpressionEvaluator` does the arithmetic; subclasses decide what a name means. `UnitEvaluator` evaluates the
expression's unit instead."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

import numpy as np
from lark import Lark, Tree
from lark.exceptions import VisitError
from lark.visitors import Transformer

from lib.unit import DIMENSIONLESS, UNKNOWN, Unit

_GRAMMAR = r"""
?start : assignment

assignment   : new_variable "=" expression
new_variable : CNAME

?expression : _expression_3

_expression_0 : "(" expression ")"
              | function_call
              | variable
              | scoped_variable
              | number
              | imaginary
_expression_1 : _expression_0
              | exponentiation
_expression_2 : _expression_1
              | multiplication
              | division
_expression_3 : _expression_2
              | addition
              | subtraction

exponentiation : _expression_1 "^" _expression_0
multiplication : _expression_2 "*" _expression_1
division       : _expression_2 "/" _expression_1
addition       : _expression_3 "+" _expression_2
subtraction    : _expression_3 "-" _expression_2

function_call   : CNAME "(" expression ")"
variable        : CNAME
scoped_variable : prepath "::" CNAME
number          : SIGNED_NUMBER
imaginary       : IMAGINARY

# a number immediately followed by `i`, e.g. `1i` or `-2.5e3i`; a bare `i` is a variable
IMAGINARY : SIGNED_NUMBER "i"

prepath : PREFIX
# DIR    : /[^\/]+/ TODO figure out a way to make dirs work; as is, the arbitrary chars are incompatible with math symbols, especially /
PREFIX : /[.\w\d]+/

%import common.SIGNED_NUMBER
%import common.CNAME
%import common.WS
%ignore WS
"""

EXPRESSION_PARSER = Lark(_GRAMMAR)

EXPRESSION_FUNCTIONS: dict[str, Callable] = {"log": np.log, "exp": np.exp}


def split_assignment(tree: Tree) -> tuple[str, Tree]:
    """Split a parsed `new_key=expression` into the new key and the expression's tree."""
    [new_variable, expression] = tree.children
    [tok] = new_variable.children
    return str(tok), expression


def variable_names(tree: Tree) -> set[str]:
    """The unscoped variable names used anywhere in `tree`."""
    return {str(subtree.children[0]) for subtree in tree.find_data("variable")}


def evaluate(evaluator: Transformer, tree: Tree) -> Any:
    try:
        return evaluator.transform(tree)
    except VisitError as e:
        # lark wraps errors raised in the callbacks (e.g. an unknown variable); surface the original
        raise e.orig_exc from e


# Must stay a plain `Transformer`, not `Transformer_InPlace`: parsed trees are reused,
# and the in-place variant overwrites them with the first evaluation's values.
class ExpressionEvaluator(Transformer):
    """Evaluates arithmetic; subclasses implement `variable` and `scoped_variable`."""

    def __init__(self):
        super().__init__(visit_tokens=True)

    def number(self, toks: list):
        [tok] = toks
        return float(tok)

    def imaginary(self, toks: list):
        [tok] = toks
        return complex(str(tok)[:-1] + "j")

    def new_variable(self, toks: list):
        [tok] = toks
        return str(tok)

    def function_call(self, toks: list):
        [name, arg] = toks
        name = str(name)
        if name not in EXPRESSION_FUNCTIONS:
            raise ValueError(f"unknown function '{name}'")
        return EXPRESSION_FUNCTIONS[name](arg)

    def prepath(self, toks: list):
        return "/".join(str(tok) for tok in toks)

    def addition(self, toks: list):
        [lhs, rhs] = toks
        return lhs + rhs

    def subtraction(self, toks: list):
        [lhs, rhs] = toks
        return lhs - rhs

    def multiplication(self, toks: list):
        [lhs, rhs] = toks
        return lhs * rhs

    def division(self, toks: list):
        [lhs, rhs] = toks
        return lhs / rhs

    def exponentiation(self, toks: list):
        [lhs, rhs] = toks
        return lhs**rhs


class BoundEvaluator(ExpressionEvaluator):
    """Resolves names from a fixed mapping."""

    def __init__(self, values: Mapping[str, Any]):
        self.values = values
        super().__init__()

    def variable(self, toks: list):
        name = str(toks[0])
        if name not in self.values:
            raise ValueError(f"unknown name '{name}' in expression")
        return self.values[name]

    def scoped_variable(self, toks: list):
        raise ValueError("prepath::key names aren't allowed here")


@dataclass(frozen=True)
class UnitTerm:
    """A subexpression's unit. `literal` marks one built only from number literals, which takes the unit of what it's
    added to; `value` is its exact value, where known, so it can be an exponent."""

    unit: Unit
    literal: bool = False
    value: Fraction | None = None


class UnitEvaluator(Transformer):
    """Evaluates an expression's unit, from the units of the names in it. Mismatched sums are unknown: literals often
    stand in for dimensioned constants (e.g. a charge of -1), so a mismatch is usually not an error."""

    def __init__(self, units: Mapping[str, Unit], scoped_units: Mapping[tuple[str, str], Unit]):
        self.units = units
        self.scoped_units = scoped_units
        super().__init__(visit_tokens=True)

    def number(self, toks: list):
        [tok] = toks
        return UnitTerm(DIMENSIONLESS, literal=True, value=Fraction(str(tok)))

    def imaginary(self, toks: list):
        return UnitTerm(DIMENSIONLESS, literal=True)

    def variable(self, toks: list):
        return UnitTerm(self.units.get(str(toks[0]), UNKNOWN))

    def prepath(self, toks: list):
        return "/".join(str(tok) for tok in toks)

    def scoped_variable(self, toks: list):
        [prepath, key] = [str(tok) for tok in toks]
        return UnitTerm(self.scoped_units.get((prepath, key), UNKNOWN))

    def function_call(self, toks: list):
        [_, arg] = toks
        # like --log and --exp, keep the unit
        return UnitTerm(arg.unit, literal=arg.literal)

    def addition(self, toks: list):
        return self._sum(*toks, lambda lhs, rhs: lhs + rhs)

    def subtraction(self, toks: list):
        return self._sum(*toks, lambda lhs, rhs: lhs - rhs)

    def _sum(self, lhs: UnitTerm, rhs: UnitTerm, op: Callable[[Fraction, Fraction], Fraction]) -> UnitTerm:
        if lhs.literal and rhs.literal:
            return UnitTerm(DIMENSIONLESS, literal=True, value=_exact(op, lhs.value, rhs.value))
        if lhs.literal or rhs.literal:
            return UnitTerm(rhs.unit if lhs.literal else lhs.unit)
        return UnitTerm(lhs.unit if lhs.unit == rhs.unit else UNKNOWN)

    def multiplication(self, toks: list):
        [lhs, rhs] = toks
        return UnitTerm(lhs.unit * rhs.unit, lhs.literal and rhs.literal, _exact(lambda a, b: a * b, lhs.value, rhs.value))

    def division(self, toks: list):
        [lhs, rhs] = toks
        return UnitTerm(lhs.unit / rhs.unit, lhs.literal and rhs.literal, _exact(lambda a, b: a / b, lhs.value, rhs.value))

    def exponentiation(self, toks: list):
        [lhs, rhs] = toks
        if rhs.literal and rhs.value is not None:
            return UnitTerm(lhs.unit**rhs.value, lhs.literal, _exact(lambda a, b: a**b if b.denominator == 1 else None, lhs.value, rhs.value))
        return UnitTerm(DIMENSIONLESS if lhs.unit.is_dimensionless else UNKNOWN)


def _exact(op: Callable[[Fraction, Fraction], Fraction | None], lhs: Fraction | None, rhs: Fraction | None) -> Fraction | None:
    if lhs is None or rhs is None:
        return None
    try:
        return op(lhs, rhs)
    except ZeroDivisionError:
        return None
