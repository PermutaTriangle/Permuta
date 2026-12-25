import argparse
import signal
import sys
import types
from typing import Any, Optional

from permuta import Av, Basis
from permuta.enumeration_strategies import find_strategies
from permuta.permutils import InsertionEncodablePerms, PolyPerms, lex_min


def sigint_handler(sig: int, _frame: Optional[types.FrameType]) -> Any:
    """For terminating infinite task."""
    if sig == signal.SIGINT:
        print("\nExiting.")
        sys.exit(0)


def enumerate_class(args: argparse.Namespace) -> None:
    """Enumerate a perm class indefinitely, one length at a time."""
    signal.signal(signal.SIGINT, sigint_handler)
    perm_class = Av.from_string(args.basis)
    print(f"Enumerating {perm_class}. Press Ctrl+C to exit.")
    n = 0
    while True:
        print(perm_class.count(n), end=", ", flush=True)
        n += 1


def has_regular_insertion_encoding(args: argparse.Namespace) -> None:
    """Check if a perm class has a regular insertion encoding."""
    basis = Basis.from_string(args.basis)
    perm_class = Av(basis)
    if InsertionEncodablePerms.is_insertion_encodable_maximum(basis):
        print(f"The class {perm_class} has a regular topmost insertion encoding")
    if InsertionEncodablePerms.is_insertion_encodable_rightmost(basis):
        print(f"The class {perm_class} has a regular rightmost insertion encoding")
    if not InsertionEncodablePerms.is_insertion_encodable(basis):
        print(f"{perm_class} does not have a regular insertion encoding")


def get_lex_min(args: argparse.Namespace) -> None:
    """Prints the 0-based lexicographically minimal representation of the basis."""
    basis = Basis.from_string(args.basis)
    print("_".join(str(perm) for perm in lex_min(basis)))


def has_poly_growth(args: argparse.Namespace) -> None:
    """Prints whether perm class from basis has polynomial growth."""
    basis = Basis.from_string(args.basis)
    poly = PolyPerms.is_polynomial(basis)
    print(f"Av({basis}) is {'' if poly else 'not '}polynomial")


def has_finitely_many_simples(args: argparse.Namespace) -> None:
    """Check if a perm class has finitely many simples."""
    basis = Basis.from_string(args.basis)
    perm_class = Av(basis)
    if perm_class.has_finitely_many_simples():
        print(f"The class {perm_class} has finitely many simples.")
    else:
        print(f"The class {perm_class} has infinitely many simples")


def show_enumeration_strategies(args: argparse.Namespace) -> None:
    """Print a reference for each enumeration strategy that applies to a perm class.

    With `--fast`, the strategies that can take long to check are left out.

    Examples:
        >>> args = get_parser().parse_args(["strategies", "4312_2134"])
        >>> show_enumeration_strategies(args)
        Enumeration strategies for the class Av(1023,3201):
        - The insertion encoding of permutations: Corollary 10
    """
    basis = Basis.from_string(args.basis)
    perm_class = Av(basis)
    strategies = find_strategies(basis, not args.fast)
    if strategies:
        print(f"Enumeration strategies for the class {perm_class}:")
        for strategy in strategies:
            print(f"- {strategy.reference()}")
    else:
        print(f"No enumeration strategy found for the class {perm_class}")


def get_parser() -> argparse.ArgumentParser:
    """Construct and return parser."""
    basis_str: str = (
        "The basis as a string where the permutations are separated by any token, "
        "(e.g. '231_4321', '0132:43210')"
    )

    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="A set of tools to work with permutations"
    )
    subparsers = parser.add_subparsers(title="subcommands")

    # The count command
    count_parser: argparse.ArgumentParser = subparsers.add_parser(
        "count",
        description="A tool to quickly get the enumeration of permutation classes",
    )
    count_parser.set_defaults(func=enumerate_class)
    count_parser.add_argument("basis", help=basis_str)

    # The insenc command
    insenc_parser: argparse.ArgumentParser = subparsers.add_parser(
        "insenc",
        description="A tool to check if a permutation class has a regular insertion"
        " encoding.",
    )
    insenc_parser.set_defaults(func=has_regular_insertion_encoding)
    insenc_parser.add_argument("basis", help=basis_str)

    # The lexmin command
    lexmin_parser: argparse.ArgumentParser = subparsers.add_parser(
        "lexmin",
        description="A tool that returns the 0-based lexicographically minimal "
        "representation of the basis.",
    )
    lexmin_parser.set_defaults(func=get_lex_min)
    lexmin_parser.add_argument("basis", help=basis_str)

    # The poly command
    poly_parser: argparse.ArgumentParser = subparsers.add_parser(
        "poly",
        description="A tool to check if permutation class has polynomial growth.",
    )
    poly_parser.set_defaults(func=has_poly_growth)
    poly_parser.add_argument("basis", help=basis_str)

    # The simples command
    simple_parser: argparse.ArgumentParser = subparsers.add_parser(
        "simple",
        description="A tool to check if a permutation class has finitely many simples.",
    )
    simple_parser.set_defaults(func=has_finitely_many_simples)
    simple_parser.add_argument("basis", help=basis_str)

    # The strategies command
    strategies_parser: argparse.ArgumentParser = subparsers.add_parser(
        "strategies",
        description="A tool to list the enumeration strategies that apply to a "
        "permutation class.",
    )
    strategies_parser.set_defaults(func=show_enumeration_strategies)
    strategies_parser.add_argument("basis", help=basis_str)
    strategies_parser.add_argument(
        "--fast",
        action="store_true",
        help="leave out the strategies that can take long to check",
    )

    return parser


def main() -> None:
    """Entry point."""
    parser = get_parser()
    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.error("Invalid command")
    args.func(args)


if __name__ == "__main__":
    main()
