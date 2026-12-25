from itertools import combinations

from permuta import Av, Perm
from permuta.enumeration_strategies import find_strategies
from permuta.enumeration_strategies.finitely_many_simples import (
    FinitelyManySimplesStrategy,
)
from permuta.enumeration_strategies.insertion_encodable import InsertionEncodingStrategy
from permuta.enumeration_strategies.polynomial import PolynomialStrategy


def test_polynomial_strategy_against_the_fibonacci_numbers():
    # A class is polynomial exactly when, for some n, it has fewer permutations of
    # length n than the nth Fibonacci number. When every basis pattern has length 3,
    # this happens by length 8 or not at all.
    fibonacci = [1, 1, 2, 3, 5, 8, 13, 21, 34]
    for size in range(1, 7):
        for basis in combinations(Perm.of_length(3), size):
            counts = Av(basis).enumeration(8)
            is_below = any(count < fib for count, fib in zip(counts, fibonacci))
            assert PolynomialStrategy(basis).applies() == is_below


def test_find_strategies_for_a_polynomial_class():
    basis = [Perm((0, 2, 1)), Perm((3, 2, 1, 0))]
    fast = [InsertionEncodingStrategy, PolynomialStrategy]
    assert [type(s) for s in find_strategies(basis, False)] == fast
    assert [type(s) for s in find_strategies(basis)] == [
        *fast,
        FinitelyManySimplesStrategy,
    ]
