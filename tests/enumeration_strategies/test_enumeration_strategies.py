import pytest

from permuta import Perm
from permuta.enumeration_strategies import all_enumeration_strategies, find_strategies
from permuta.enumeration_strategies.core_strategies import (
    RdCdCoreStrategy,
    RuCuCoreStrategy,
)
from permuta.enumeration_strategies.finitely_many_simples import (
    FinitelyManySimplesStrategy,
)
from permuta.enumeration_strategies.insertion_encodable import InsertionEncodingStrategy
from permuta.enumeration_strategies.polynomial import PolynomialStrategy
from permuta.perm_sets.basis import Basis

ru = Perm((1, 2, 0, 3))
cu = Perm((2, 0, 1, 3))
rd = Perm((1, 3, 0, 2))
cd = Perm((2, 0, 3, 1))


def test_init_strategy():
    b1 = [Perm((0, 1, 2))]
    b2 = Basis(*[Perm((0, 1, 2, 3)), Perm((2, 0, 1))])
    for Strat in all_enumeration_strategies:
        Strat(b1).applies()
        Strat(b2).applies()


def test_insertion_encoding():
    strat = InsertionEncodingStrategy([Perm((0, 1, 2)), Perm((2, 0, 1))])
    assert strat.applies()
    strat = InsertionEncodingStrategy([Perm((0, 2, 1, 3))])
    assert not strat.applies()


def test_finite_simples():
    strat = FinitelyManySimplesStrategy([Perm((0, 1, 2))])
    assert not strat.applies()
    strat = FinitelyManySimplesStrategy([Perm((1, 3, 0, 2))])
    assert not strat.applies()
    strat = FinitelyManySimplesStrategy([Perm((2, 0, 3, 1))])
    assert not strat.applies()
    strat = FinitelyManySimplesStrategy([Perm((0, 2, 1, 3))])
    assert not strat.applies()
    strat = FinitelyManySimplesStrategy([Perm((0, 2, 1))])
    assert strat.applies()
    strat = FinitelyManySimplesStrategy([Perm((1, 3, 0, 2)), Perm((2, 0, 3, 1))])
    assert strat.applies()


def test_find_strategies_reads_a_one_shot_basis_once():
    """Each strategy is tried on all of a basis given as an iterator."""
    basis = [rd, cd]
    from_list = [type(strategy) for strategy in find_strategies(basis)]
    from_iterator = [type(strategy) for strategy in find_strategies(iter(basis))]
    assert from_list == [RdCdCoreStrategy, FinitelyManySimplesStrategy]
    assert from_iterator == from_list


def test_RuCu():
    assert not RuCuCoreStrategy([ru, cu, Perm((1, 4, 0, 2, 3))]).applies()
    assert not RuCuCoreStrategy([ru, Perm((0, 1, 2, 3))]).applies()
    assert RuCuCoreStrategy([ru, cu]).applies()
    assert RuCuCoreStrategy([ru, cu, Perm((0, 1, 2, 3, 4))]).applies()


def test_RdCd():
    assert not RdCdCoreStrategy([rd, cd, Perm((0, 1, 2, 3, 4))]).applies()
    assert not RdCdCoreStrategy([rd, Perm((0, 3, 2, 1))]).applies()
    assert RdCdCoreStrategy([rd, cd]).applies()
    assert RdCdCoreStrategy([rd, cd, Perm((0, 4, 1, 2, 3))]).applies()


def test_find_strategies_still_takes_long_runnning():
    # the parameter's misspelled old name, kept so that older code still works
    basis = [rd, cd]
    assert len(find_strategies(basis, long_runnning=False)) == 1
    assert len(find_strategies(basis, long_runnning=True)) == 2
    assert len(find_strategies(basis, long_running=True, long_runnning=False)) == 1
    assert len(find_strategies(basis, False)) == 1


def test_the_old_name_overrides_the_new_both_ways():
    # long_runnning wins over long_running when given, True over False too
    basis = [rd, cd]
    assert len(find_strategies(basis, long_running=False, long_runnning=True)) == 2
    assert len(find_strategies(basis, False, long_runnning=True)) == 2
    assert len(find_strategies(basis, True, long_runnning=False)) == 1
    with pytest.raises(TypeError):
        find_strategies(basis, True, False)  # the old name is keyword-only


def test_find_strategies():
    b1 = [Perm((0, 1, 2, 3, 4))]
    b2 = Basis(*[Perm((0, 1, 2, 3)), Perm((2, 0, 1))])
    b3 = [Perm((1, 3, 0, 2)), Perm((2, 0, 3, 1))]
    assert len(find_strategies(b1, long_running=True)) == 0
    assert len(find_strategies(b1, long_running=False)) == 0
    assert len(find_strategies(b2)) > 0
    assert len(find_strategies(b3, long_running=False)) == 1
    assert len(find_strategies(b3, long_running=True)) == 2
    assert any(isinstance(s, InsertionEncodingStrategy) for s in find_strategies(b2))
    assert any(isinstance(s, RuCuCoreStrategy) for s in find_strategies([ru, cu]))


def test_find_strategies_for_av_1():
    # Av(1) is finite, and the corollaries of the core strategies do not cover it
    strategies = find_strategies([Perm((0,))])
    assert [type(s) for s in strategies] == [
        InsertionEncodingStrategy,
        PolynomialStrategy,
        FinitelyManySimplesStrategy,
    ]
