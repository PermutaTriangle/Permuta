from typing import Iterable, List, Optional, Type

from permuta import Perm

from .abstract_strategy import EnumerationStrategy
from .core_strategies import core_strategies
from .finitely_many_simples import FinitelyManySimplesStrategy
from .insertion_encodable import InsertionEncodingStrategy
from .polynomial import PolynomialStrategy

fast_enumeration_strategies: List[Type[EnumerationStrategy]] = [
    InsertionEncodingStrategy,
    PolynomialStrategy,
]
fast_enumeration_strategies.extend(core_strategies)

long_enumeration_strategies: List[Type[EnumerationStrategy]] = [
    FinitelyManySimplesStrategy
]

all_enumeration_strategies: List[Type[EnumerationStrategy]] = (
    fast_enumeration_strategies + long_enumeration_strategies
)


def find_strategies(
    basis: Iterable[Perm],
    long_running: bool = True,
    *,
    long_runnning: Optional[bool] = None,
) -> List[EnumerationStrategy]:
    """Return the enumeration strategies that apply to the class with the basis.

    If long_running is False, only the strategies that can be tested quickly are
    tried. long_runnning, the misspelled name this parameter had before, is still
    taken, and overrides long_running when given.

    Examples:
        >>> basis = [Perm((1, 3, 0, 2)), Perm((2, 0, 3, 1))]
        >>> [type(strategy).__name__ for strategy in find_strategies(basis)]
        ['RdCdCoreStrategy', 'FinitelyManySimplesStrategy']
        >>> quick_strategies = find_strategies(basis, long_running=False)
        >>> [type(strategy).__name__ for strategy in quick_strategies]
        ['RdCdCoreStrategy']
    """
    if long_runnning is not None:
        long_running = long_runnning
    if long_running:
        strategies: List[Type[EnumerationStrategy]] = all_enumeration_strategies
    else:
        strategies = fast_enumeration_strategies
    working_strategies: List[EnumerationStrategy] = []
    # Read once, as each strategy reads it
    patterns = tuple(basis)
    for strategy in strategies:
        strategy_object = strategy(patterns)
        if strategy_object.applies():
            working_strategies.append(strategy_object)
    return working_strategies
