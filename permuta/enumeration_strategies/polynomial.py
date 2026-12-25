from permuta.enumeration_strategies.abstract_strategy import EnumerationStrategy
from permuta.permutils.polynomial import PolyPerms


class PolynomialStrategy(EnumerationStrategy):
    """Enumeration strategy for the classes with polynomial enumeration.

    From some length on, the number of permutations of length n in such a class is given
    by a polynomial in n.

    Examples:
        >>> from permuta import Perm
        >>> PolynomialStrategy([Perm((0, 2, 1)), Perm((3, 2, 1, 0))]).applies()
        True
        >>> PolynomialStrategy([Perm((0, 2, 1))]).applies()
        False
    """

    def applies(self) -> bool:
        return PolyPerms.is_polynomial(self.basis)

    @classmethod
    def reference(cls) -> str:
        return (
            "On the effective and automatic enumeration of polynomial permutation "
            "classes: Theorem 1.3"
        )
