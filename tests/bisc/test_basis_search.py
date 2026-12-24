"""Tests of the search for a smallest basis: the patterns the tree finds in a
permutation, against Perm.contains; the cheapest choice from lists, against every
choice; and a basis, against all those there are, or that run_clean_up finds."""

import contextlib
import io
import random
from itertools import chain, combinations

import pytest

from permuta.bisc import auto_bisc, bisc, create_bisc_input
from permuta.bisc.basis_search import (
    _cheapest_choice,
    _cost,
    _lists,
    _lower_bound,
    _members,
    _minimal,
    _PatternTree,
    _reduced,
    smallest_basis,
)
from permuta.bisc.bisc_subfunctions import (
    patterns_suffice_for_bad,
    run_clean_up,
    to_sg_format,
)
from permuta.bisc.perm_properties import (
    baxter,
    dihedral,
    forest_like,
    hard_mesh,
    simsun,
    smooth,
    yt_perm_avoids_22,
)
from permuta.patterns.meshpatt import MeshPatt
from permuta.patterns.perm import Perm


def run(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def cost(basis):
    """What a basis of (pattern, shading) pairs is chosen by."""
    return (
        len(basis),
        sum(len(patt) for patt, _ in basis),
        sum(len(shading) for _, shading in basis),
    )


def named(numbers, patterns):
    return {(patt, frozenset(shading)) for patt, shading in map(patterns.get, numbers)}


def random_mesh_pattern(rng, length):
    boxes = [(x, y) for x in range(length + 1) for y in range(length + 1)]
    return (
        Perm(rng.sample(range(length), length)),
        set(rng.sample(boxes, rng.randint(0, len(boxes)))),
    )


def test_the_tree_finds_the_patterns_a_permutation_contains():
    rng = random.Random(1)
    patterns = [random_mesh_pattern(rng, length % 5) for length in range(40)] + [
        (Perm(()), set()),
        (Perm((1, 0, 2)), set()),
        (Perm((1, 0, 2)), {(1, 1)}),
        (Perm((1, 0, 2)), {(1, 1), (3, 0)}),
        (Perm((1, 0, 2, 3)), {(0, 4), (2, 2)}),
    ]
    tree = _PatternTree()
    for number, (patt, shading) in enumerate(patterns):
        tree.add(patt, shading, 1 << number)
    enough = 0b1011 << 20
    for perm in chain.from_iterable(Perm.of_length(length) for length in range(7)):
        contained = {
            number
            for number, (patt, shading) in enumerate(patterns)
            if perm.contains(MeshPatt(patt, shading))
        }
        assert set(_members(tree.patterns_in(perm))) == contained
        # Ended early, the search finds one of those that are enough, if any
        found = tree.patterns_in(perm, enough)
        assert set(_members(found)) <= contained
        assert bool(found & enough) == bool(contained & set(_members(enough)))


def every_choice(lists, pattern_count):
    for size in range(pattern_count + 1):
        for numbers in combinations(range(pattern_count), size):
            choice = sum(1 << number for number in numbers)
            if all(choice & patterns for patterns in lists):
                yield choice


def random_lists_and_costs(rng):
    pattern_count = rng.randint(1, 9)
    lists = [
        rng.randrange(1, 1 << pattern_count) & rng.randrange(1, 1 << pattern_count)
        for _ in range(rng.randint(0, 14))
    ]
    costs = sorted(rng.randint(1, 6) for _ in range(pattern_count))
    return [patterns for patterns in lists if patterns], costs


def test_the_cheapest_choice_is_the_cheapest_of_every_choice():
    rng = random.Random(2)
    for _ in range(400):
        lists, costs = random_lists_and_costs(rng)
        least = min(_cost(choice, costs) for choice in every_choice(lists, len(costs)))
        chosen = _cheapest_choice(lists, costs)
        assert all(chosen & patterns for patterns in lists)
        assert _cost(chosen, costs) == least
        assert _cheapest_choice(lists, costs, limit=least) is None
        chosen = _cheapest_choice(lists, costs, limit=least + 1)
        assert _cost(chosen, costs) == least


def test_no_choice_is_under_the_limit_though_the_bound_is():
    """Six lists of five patterns, whose cheapest choice costs 5. With the limit
    5 the lower bound is under it, so the patterns of a list are tried, and none
    of them leads to a choice that costs less."""
    lists = [0b01001, 0b01110, 0b10011, 0b10101, 0b10110, 0b11000]
    costs = [1, 1, 1, 3, 3]
    assert min(_cost(choice, costs) for choice in every_choice(lists, 5)) == 5
    left, forced = _reduced(lists, costs)
    assert _cost(forced, costs) + _lower_bound(left, costs)[0] < 5
    assert _cheapest_choice(lists, costs, limit=5) is None
    assert _cost(_cheapest_choice(lists, costs, limit=6), costs) == 5


def test_the_reduced_lists_keep_a_cheapest_choice_and_the_bound_is_below_it():
    rng = random.Random(3)
    for _ in range(400):
        lists, costs = random_lists_and_costs(rng)
        choices = list(every_choice(lists, len(costs)))
        least = min(_cost(choice, costs) for choice in choices)
        left, forced = _reduced(lists, costs)
        assert least == _cost(forced, costs) + min(
            _cost(choice, costs) for choice in every_choice(left, len(costs))
        )
        bound, unspent = _lower_bound(lists, costs)
        assert bound <= least
        for choice in choices:
            for number in _members(choice):
                assert _cost(choice, costs) >= bound + unspent.get(number, 0)


def test_the_lists_are_those_of_the_permutations_that_nothing_forced_keeps_out():
    tree = _PatternTree()
    for number, patt in enumerate([(0, 1), (1, 0), (2, 1, 0)]):
        tree.add(Perm(patt), set(), 1 << number)
    perms = [Perm((1, 0, 2)), Perm((2, 1, 0)), Perm((0, 1)), Perm((1, 2, 0))]
    assert _lists(tree, perms) == {0b011, 0b110, 0b001}


P, Q, R = Perm((0, 1)), Perm((0, 1, 2)), Perm((0, 1, 2, 3))


@pytest.mark.parametrize(
    "SG, bad_perms, basis",
    [
        # Fewer patterns, though longer: each of the short ones keeps out one
        (
            {
                1: {Perm((0,)): [{(0, 0), (1, 1)}, {(0, 1), (1, 0)}]},
                4: {R: [set()]},
            },
            [R, Perm((1, 2, 3, 4, 0))],
            [(R, set())],
        ),
        # Shorter patterns, though shaded more
        ({2: {P: [{(1, 1)}]}, 3: {Q: [set()]}}, [Q], [(P, {(1, 1)})]),
        # Fewer boxes shaded
        ({2: {P: [{(0, 0), (1, 1)}, {(1, 1)}]}}, [P], [(P, {(1, 1)})]),
        # Fewer boxes shaded in all: each permutation contains two of the four
        # patterns, and the bases of two patterns have 6, 3 and 1 boxes shaded
        (
            {
                2: {
                    P: [{(1, 2), (2, 1), (2, 2)}, set()],
                    Perm((1, 0)): [{(0, 1), (0, 2), (2, 0)}, {(0, 0)}],
                }
            },
            [R, Perm((0, 1, 3, 2)), Perm((2, 1, 0))],
            [(P, set()), (Perm((1, 0)), {(0, 0)})],
        ),
        # Nothing to keep out
        ({2: {P: [set()]}}, [], []),
        ({}, [], []),
    ],
)
def test_the_basis_has_the_fewest_the_shortest_the_least_shaded(SG, bad_perms, basis):
    numbers, patterns = smallest_basis(SG, bad_perms)
    assert [patterns[number] for number in numbers] == basis


def test_the_smallest_basis_is_the_best_of_every_basis():
    """Random patterns, and permutations that contain one of them at least."""
    rng = random.Random(4)
    perms = [perm for length in range(1, 6) for perm in Perm.of_length(length)]
    for _ in range(60):
        SG = {}
        for _ in range(8):
            patt, shading = random_mesh_pattern(rng, rng.randint(1, 3))
            shadings = SG.setdefault(len(patt), {}).setdefault(patt, [])
            if shading not in shadings:
                shadings.append(shading)
        found_in = {
            (patt, frozenset(shading)): {
                perm for perm in perms if perm.contains(MeshPatt(patt, shading))
            }
            for by_patt in SG.values()
            for patt, shadings in by_patt.items()
            for shading in shadings
        }
        bad_perms = rng.sample(sorted(set().union(*found_in.values())), 12)
        bases = [
            basis
            for size in range(len(found_in) + 1)
            for basis in combinations(found_in, size)
            if set(bad_perms) <= set().union(*(found_in[pattern] for pattern in basis))
        ]
        basis = named(*smallest_basis(SG, bad_perms))
        assert basis in map(set, bases)
        assert cost(basis) == min(map(cost, bases))


def test_the_numbers_are_sorted_and_name_every_pattern():
    SG = {3: {Q: [set()]}, 2: {Perm((1, 0)): [{(2, 2)}, {(0, 1)}], P: [set()]}}
    basis, patterns = smallest_basis(SG, [Q, Perm((1, 0))])
    assert basis == [(2, 0, 0), (2, 1, 0)]
    assert patterns == {
        (2, 0, 0): (P, set()),
        (2, 1, 0): (Perm((1, 0)), {(0, 1)}),
        (2, 1, 1): (Perm((1, 0)), {(2, 2)}),
        (3, 0, 0): (Q, set()),
    }


def test_a_bad_permutation_with_none_of_the_patterns_is_an_error():
    with pytest.raises(ValueError, match="^10 contains none of the patterns$"):
        smallest_basis({2: {P: [set()]}}, [P, Perm((1, 0))])


@pytest.mark.parametrize(
    "prop, m, n",
    [
        (Perm.west_2_stack_sortable, 5, 7),
        (Perm.quick_sortable, 4, 6),
        (smooth, 5, 7),
        (forest_like, 4, 7),
        (baxter, 4, 7),
        (simsun, 4, 6),
        (dihedral, 4, 6),
        (hard_mesh, 3, 6),
        (yt_perm_avoids_22, 4, 6),
    ],
)
def test_the_basis_is_the_best_of_those_run_clean_up_finds(prop, m, n):
    """run_clean_up finds every basis of at most limit_monitors patterns with
    none to spare: none is smaller, and the smallest is among those of its size."""
    good, bad = create_bisc_input(n, prop)
    SG = run(bisc, good, m, n)
    basis = named(*smallest_basis(SG, chain.from_iterable(bad.values())))
    found, patterns = run(run_clean_up, SG, bad, limit_monitors=len(basis))
    bases = [named(numbers, patterns) for numbers in found]
    assert basis in bases
    assert cost(basis) == min(map(cost, bases))


def test_a_basis_of_38_patterns():
    """The permutations with one pinnacle, an entry above both of its neighbors,
    and that a 4: more patterns than run_clean_up can try the bases of."""

    def one_pinnacle_a_4(perm):
        return [
            value
            for before, value, after in zip(perm, perm[1:], perm[2:])
            if before < value > after
        ] == [3]

    good, bad = create_bisc_input(7, one_pinnacle_a_4)
    SG = run(bisc, good, 5, 7)
    basis, patterns = smallest_basis(SG, chain.from_iterable(bad.values()))
    assert (len(patterns), len(basis)) == (122, 38)
    assert run(patterns_suffice_for_bad, to_sg_format(basis, patterns), 7, bad)[0]
    # No basis is smaller: 38 of the permutations to keep out have no pattern in
    # common, two and two
    tree = _PatternTree()
    for number, (patt, shading) in enumerate(patterns.values()):
        tree.add(patt, shading, 1 << number)
    disjoint = []
    for pattern_set in _minimal(_lists(tree, chain.from_iterable(bad.values()))):
        if not any(pattern_set & other for other in disjoint):
            disjoint.append(pattern_set)
    assert len(disjoint) == 38


def test_auto_bisc_keeps_out_the_shortest_bad_permutations():
    """The permutations of length 3 and up. Each of the four shorter ones is kept
    out by itself with every box shaded, which no other permutation contains, so
    the basis is chosen with the bad permutations from length 0 on."""

    def every_box(length):
        return {(x, y) for x in range(length + 1) for y in range(length + 1)}

    assert run(auto_bisc, lambda perm: len(perm) > 2) == {
        0: {Perm(()): [every_box(0)]},
        1: {Perm((0,)): [every_box(1)]},
        2: {Perm((0, 1)): [every_box(2)], Perm((1, 0)): [every_box(2)]},
    }
