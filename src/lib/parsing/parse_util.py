import argparse
import re
import typing
from fractions import Fraction


def is_identifier(val: str) -> bool:
    return all(re.match(r"^\w[\d\w]*$", v) for v in val.split("."))


def fail_format(arg: str, format: str) -> typing.NoReturn:
    raise argparse.ArgumentTypeError(f"Expected value of form '{format}'; got '{arg}'")


def parse_value[T](val: T, val_name: str, valid_options: typing.Container[T]) -> T:
    if val not in valid_options:
        raise argparse.ArgumentTypeError(f"Expected {val_name} to be one of {set(valid_options)}; got '{val}'")
    return val


def parse_identifier(val: str, val_name: str) -> str:
    if not is_identifier(val):
        raise argparse.ArgumentTypeError(f"Expected {val_name} to be an identifier; got '{val}'")
    return val


def parse_optional_identifier(val: str | None, val_name: str) -> str | None:
    if not val:
        return None
    if is_identifier(val):
        return val
    raise argparse.ArgumentTypeError(f"Expected {val_name} to be an identifier or ''; got '{val}'")


def check_order[T](lower: T | None, upper: T | None, lower_name: str, upper_name: str):
    if upper is not None and lower is not None and upper <= lower:
        raise argparse.ArgumentTypeError(f"Expected {lower_name}<{upper_name}; got {lower_name}={lower}, {upper_name}={upper}")


def check_len(args: list, expected_len: int):
    if len(args) != expected_len:
        raise argparse.ArgumentTypeError(f"Expected {expected_len} args; got {args} ({args})")


def parse_number[T](num_arg: str, num_name: str, num_parser: typing.Callable[[str], T]) -> T:
    try:
        return num_parser(num_arg)
    except:
        if num_parser is int:
            num_type_desc = "an integer"
        elif num_parser is float:
            num_type_desc = "a float"
        else:
            raise ValueError(num_parser)

        raise argparse.ArgumentTypeError(f"Expected {num_name} to be {num_type_desc}; got '{num_arg}'")


def parse_exponent(arg: str, name: str) -> Fraction:
    """An exact exponent: an integer, a decimal, or a fraction `p/q`."""
    try:
        return Fraction(arg)
    except ValueError, ZeroDivisionError:
        raise argparse.ArgumentTypeError(f"Expected {name} to be a number or fraction; got '{arg}'")


@typing.overload
def parse_optional_number[T](num_arg: str | None, num_name: str, num_parser: typing.Callable[[str], T]) -> T | None: ...
@typing.overload
def parse_optional_number[T](num_arg: str | None, num_name: str, num_parser: typing.Callable[[str], T], default: T) -> T: ...
def parse_optional_number[T](num_arg: str | None, num_name: str, num_parser: typing.Callable[[str], T], default: T | None = None) -> T | None:
    if not num_arg:
        return default

    return parse_number(num_arg, num_name, num_parser)


def parse_slice[T](
    range_arg: str,
    num_parser: typing.Callable[[str], T],
    lower_name: str = "lower",
    upper_name: str = "upper",
) -> slice:
    split_range_arg = range_arg.split(":")
    if len(split_range_arg) != 2:
        fail_format(range_arg, f"{lower_name}:{upper_name}")

    [lower_arg, upper_arg] = split_range_arg
    lower = parse_optional_number(lower_arg, lower_name, num_parser)
    upper = parse_optional_number(upper_arg, upper_name, num_parser)

    check_order(lower, upper, lower_name, upper_name)

    return slice(lower, upper)


SUBARG_DELIM = "#"


def parse_assignment(arg: str, arg_format: str, *, delim: str = "=") -> tuple[str, str]:
    split_arg = arg.split(delim, 1)

    if len(split_arg) != 2:
        fail_format(arg, arg_format)

    return tuple(split_arg)


def parse_optional_assignment(arg: str, arg_format: str, *, delim: str = "=") -> tuple[str, str | None]:
    if delim not in arg:
        return (arg, None)

    return parse_assignment(arg, arg_format, delim=delim)


SCOPE_OP = "::"


def parse_scoped(arg: str, arg_format: str) -> tuple[str | None, str]:
    """Split `prepath::rest` into `(prepath, rest)`; an unscoped `arg` gives `(None, arg)`. The prepath may be empty."""
    split_arg = arg.split(SCOPE_OP)
    if len(split_arg) > 2:
        fail_format(arg, arg_format)
    if len(split_arg) == 1:
        return None, arg
    [prepath, rest] = split_arg
    return prepath, rest


def parse_comma_separated_list(arg: str) -> list[str]:
    args = arg.split(",")
    args = [arg.strip() for arg in args]
    return args


TRUE_BOOL_STRS = ["true"]
FALSE_BOOL_STRS = ["false"]
BOOL_STRS = TRUE_BOOL_STRS + FALSE_BOOL_STRS
BOOL_FORMAT = "{true,false}"


def is_bool(arg: str) -> bool:
    return arg.lower() in BOOL_STRS


def parse_bool(arg: str) -> bool:
    arg = arg.lower()
    if arg in TRUE_BOOL_STRS:
        return True
    if arg in FALSE_BOOL_STRS:
        return False
    fail_format(arg, BOOL_FORMAT)
