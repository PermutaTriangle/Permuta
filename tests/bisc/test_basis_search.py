"""Tests of the search for a smallest basis: the patterns the tree finds in a
permutation, against Perm.contains; the cheapest choice from lists, against every
choice; a basis, against all those there are, or that run_clean_up finds; the
patterns left out before the search, as a longer permutation of the set contains
them; and which permutations contain a pattern, against Perm.contains, with the
sanity checks made from that."""

import contextlib
import importlib
import io
import random
from itertools import chain, combinations

import pytest

from permuta.bisc import (
    PropertyBitmaps,
    auto_bisc,
    basis_search,
    bisc,
    create_bisc_input,
)
from permuta.bisc.basis_search import (
    _cheapest_choice,
    _cost,
    _entries_needed,
    _lists,
    _lower_bound,
    _members,
    _minimal,
    _PatternTree,
    _reduced,
    containment,
    first_avoider,
    patterns_in_none,
    smallest_basis,
)
from permuta.bisc.bisc_subfunctions import (
    patterns_suffice_for_bad,
    patterns_suffice_for_good,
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

# The attribute bisc of the package permuta.bisc is the function
bisc_module = importlib.import_module("permuta.bisc.bisc")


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


def disjoint_lists(patterns, bad_perms):
    """How many of the permutations to keep out have, two and two, no pattern in
    common, among some found one by one. No basis has fewer patterns."""
    disjoint = []
    for pattern_set in _minimal(_lists(_PatternTree.of(patterns.values()), bad_perms)):
        if not any(pattern_set & other for other in disjoint):
            disjoint.append(pattern_set)
    return len(disjoint)


def test_a_basis_of_38_patterns_and_one_of_58_of_the_patterns_left():
    """The permutations with one pinnacle, an entry above both of its neighbors,
    and that a 4: more patterns than run_clean_up can try the bases of. Those of
    length 8 contain 32 of the patterns, and a basis of the others has more."""

    def one_pinnacle_a_4(perm):
        return [
            value
            for before, value, after in zip(perm, perm[1:], perm[2:])
            if before < value > after
        ] == [3]

    good, bad = create_bisc_input(7, one_pinnacle_a_4)
    bad_perms = list(chain.from_iterable(bad.values()))
    SG = run(bisc, good, 5, 7)
    basis, patterns = smallest_basis(SG, bad_perms)
    assert (len(patterns), len(basis)) == (122, 38)
    assert run(patterns_suffice_for_bad, to_sg_format(basis, patterns), 7, bad)[0]
    assert disjoint_lists(patterns, bad_perms) == 38

    patterns_left = patterns_in_none(SG, filter(one_pinnacle_a_4, Perm.of_length(8)))
    basis, patterns = smallest_basis(patterns_left, bad_perms)
    assert (len(patterns), len(basis)) == (90, 58)
    assert disjoint_lists(patterns, bad_perms) == 58


def test_the_patterns_in_none_and_the_first_avoider_of_random_permutations():
    rng = random.Random(5)
    for _ in range(300):
        patterns = [
            random_mesh_pattern(rng, rng.randint(0, 3))
            for _ in range(rng.randint(0, 8))
        ]
        perms = [
            Perm(rng.sample(range(length), length))
            for length in rng.choices(range(6), k=rng.randint(0, 6))
        ]
        SG = {}
        in_none = {}
        for patt, shading in patterns:
            SG.setdefault(len(patt), {}).setdefault(patt, []).append(shading)
            if not any(perm.contains(MeshPatt(patt, shading)) for perm in perms):
                in_none.setdefault(len(patt), {}).setdefault(patt, []).append(shading)
        assert patterns_in_none(SG, perms) == in_none
        avoiders = [
            perm
            for perm in perms
            if perm.avoids(*(MeshPatt(*patt) for patt in patterns))
        ]
        assert first_avoider(SG, perms) == (avoiders[0] if avoiders else None)


def test_containment_of_permutations_in_order_and_in_none():
    """In lexicographic order, most of what a permutation shows is kept from the one
    before it. In a random order, with some of them given twice, little is."""
    rng = random.Random(6)
    in_order = list(chain.from_iterable(Perm.of_length(length) for length in range(6)))
    for _ in range(150):
        SG = {}
        for length in rng.choices((0, 1, 2, 3, 3, 4, 5), k=rng.randint(1, 4)):
            patt, shading = random_mesh_pattern(rng, length)
            SG.setdefault(length, {}).setdefault(patt, []).append(shading)
        patterns = [
            MeshPatt(patt, shading)
            for shadings_of in SG.values()
            for patt, shadings in shadings_of.items()
            for shading in shadings
        ]
        contains = {perm: not perm.avoids(*patterns) for perm in in_order}
        for perms in (in_order, rng.choices(in_order, k=200)):
            assert list(containment(SG, perms)) == [
                (perm, contains[perm]) for perm in perms
            ]


def test_the_permutations_that_begin_with_an_occurrence_are_searched_once(monkeypatch):
    """The descents in the permutations of length 6, in lexicographic order: one
    search for each way to begin that ends with the first descent, and one for the
    identity. Each goes on from the entries shared with the last one searched."""
    searched = []
    entries_needed = basis_search._entries_needed

    def recorded(perm, starts):
        searched.append((perm, len(starts) - 1))
        return entries_needed(perm, starts)

    monkeypatch.setattr(basis_search, "_entries_needed", recorded)
    SG = {2: {Perm((1, 0)): [set()]}}
    contains = dict(containment(SG, Perm.of_length(6)))
    assert len(contains) == 720
    identity = Perm(range(6))
    assert [perm for perm in contains if not contains[perm]] == [identity]
    beginnings = {
        perm[: next(end for end in range(2, 7) if perm[end - 2] > perm[end - 1])]
        for perm in contains
        if perm != identity
    }
    assert len(searched) == len(beginnings) + 1 == 130
    for (before, _), (perm, entries_known) in zip(searched, searched[1:]):
        assert entries_known == next(k for k in range(6) if perm[k] != before[k])


@pytest.mark.parametrize(
    "perm, indices_of_starts",
    [
        (Perm((0, 2, 1)), [[()], [(0,)], [(0, 1)], []]),
        (Perm((2, 1, 0)), [[()], [(0,)], []]),
        (Perm((0, 1)), [[()]]),
    ],
)
def test_a_search_goes_on_with_the_starts_that_can_still_end(perm, indices_of_starts):
    """An entry can begin 012 only when two more come after it, and the search ends
    where no start has enough entries to come."""
    starts = [[(_PatternTree.of([(Perm((0, 1, 2)), set())]), (), ())]]
    assert _entries_needed(perm, starts) is None
    assert [
        [indices for _, indices, _ in found] for found in starts
    ] == indices_of_starts


def test_a_box_listed_twice_is_shaded_once():
    """An entry with nothing around it: only the permutation of length 1 has one."""
    every_box = [(0, 0), (0, 0), (0, 1), (1, 0), (1, 1)]
    SG = {1: {Perm((0,)): [every_box]}}
    assert first_avoider(SG, [Perm((0,)), Perm((0, 1))]) == Perm((0, 1))


@pytest.mark.parametrize(
    "check, answer",
    [
        (patterns_suffice_for_bad, (False, [Perm((0, 1, 2))])),
        (patterns_suffice_for_good, (True, [])),
    ],
)
def test_a_box_given_as_a_list_is_shaded(check, answer):
    """JSON gives boxes back as lists. With every box shaded, 01 occurs in the
    permutation 01 alone, and so not in 012."""
    every_box = [[x, y] for x in range(3) for y in range(3)]
    SG = {2: {Perm((0, 1)): [every_box]}}
    perms_by_length = {0: [], 1: [], 2: [], 3: [Perm((0, 1, 2))]}
    assert run(check, SG, 3, perms_by_length) == answer


@pytest.mark.parametrize("options", [{}, {"stop_on_failure": True}])
@pytest.mark.parametrize(
    "check, kind, verb, SG, perms, failing",
    [
        (
            patterns_suffice_for_bad,
            "bad",
            "avoid",
            {3: {Perm((0, 1, 2)): [{(0, 2), (0, 3)}]}},
            [perm for perm in Perm.of_length(4) if perm.contains(Perm((0, 1, 2)))],
            [Perm((2, 0, 1, 3)), Perm((3, 0, 1, 2))],
        ),
        (
            patterns_suffice_for_good,
            "good",
            "contain",
            {2: {Perm((1, 0)): [{(0, 0), (0, 1), (0, 2)}]}},
            [Perm.unrank(index, 4) for index in (0, 5, 6, 23)],
            [Perm((1, 0, 2, 3)), Perm((3, 2, 1, 0))],
        ),
    ],
)
def test_a_sanity_check_names_the_permutations_that_fail(
    check, kind, verb, SG, perms, failing, options
):
    """All of those of the length, or the first when the check is to stop there."""
    perms_by_length = {0: [], 1: [], 2: [], 3: [], 4: perms}
    assert run(check, SG, 3, perms_by_length) == (True, [])
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        passes, named_perms = check(SG, 4, perms_by_length, **options)
    assert not passes
    if options:
        assert named_perms == failing[:1]
        failure = f"The permutation {failing[0]} {verb}s the patterns"
    else:
        assert named_perms == failing
        failure = f"There are permutations of length 4 that {verb} the patterns"
    assert output.getvalue().splitlines() == [
        f"Starting sanity check with {kind} perms",
        *(f"Now checking permutations of length {length}" for length in range(5)),
        f"!!!! {failure} !!!!",
    ]


@pytest.mark.parametrize(
    "check, kind",
    [(patterns_suffice_for_bad, "bad"), (patterns_suffice_for_good, "good")],
)
def test_a_sanity_check_fails_at_a_length_it_is_not_given(check, kind, capsys):
    """Nothing is known of the length, so the patterns are not said to suffice."""
    perms_by_length = {0: [], 1: [], 3: []}
    assert check({}, 1, perms_by_length) == (True, [])
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"Sanity check passes for the {kind} perms"
    )
    assert check({}, 3, perms_by_length) == (False, [])
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"There are no {kind} perms of length 2 to check"
    )


def steps_of_auto_bisc(prop):
    """auto_bisc's basis, and the lines it prints on what it learns and leaves out."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        basis = auto_bisc(prop)
    starts = ("Learning", "Patterns left out", "!!!! The", "Need to", "A bad basis")
    return basis, [
        line for line in output.getvalue().splitlines() if line.startswith(starts)
    ]


SHADED_132 = MeshPatt(
    Perm((0, 2, 1)), [(0, 2), (0, 3), (1, 2), (1, 3), (2, 0), (2, 2), (3, 2)]
)


def avoids_shaded_132(perm):
    return perm.avoids(SHADED_132)


LEARNING_FROM_LENGTH_5 = [
    "Learning patterns of length 2 using perms of length 4",
    "Need to learn longer patterns",
    "Learning patterns of length 3 using perms of length 5",
]


def test_auto_bisc_leaves_out_a_pattern_that_a_longer_member_contains():
    """Four patterns are learned from the permutations up to length 5, each a
    shaded 132, and two of them keep out every permutation they must. The one with
    fewer shaded boxes would be the basis, but it is in the member 153204."""
    basis, steps = steps_of_auto_bisc(avoids_shaded_132)
    assert steps == LEARNING_FROM_LENGTH_5 + [
        "Patterns left out, as longer good perms contain them: 1 of 4",
    ]
    ((patt, (found,)),) = basis[3].items()
    assert not Perm((1, 5, 3, 2, 0, 4)).contains(MeshPatt(patt, found))
    for perm in chain.from_iterable(Perm.of_length(length) for length in range(8)):
        assert perm.contains(MeshPatt(patt, found)) == perm.contains(SHADED_132)


def test_auto_bisc_learns_again_when_the_patterns_left_do_not_suffice():
    """Of the two patterns learned from the permutations up to length 5, the one
    that keeps out 0123 is in the member 021435."""
    basis, steps = steps_of_auto_bisc(hard_mesh)
    assert steps == LEARNING_FROM_LENGTH_5 + [
        "Patterns left out, as longer good perms contain them: 1 of 2",
        "!!!! The permutation 0123 avoids the patterns left !!!!",
        "Need to learn from longer perms",
        "Learning patterns of length 3 using perms of length 6",
        "Patterns left out, as longer good perms contain them: 3 of 5",
    ]
    assert basis.keys() == {3}
    assert {frozenset(shading) for shading in basis[3][Q]} == {
        frozenset([(0, 0), (1, 1), (2, 2), (3, 3)]),
        frozenset([(0, 3), (1, 2), (2, 1), (3, 0)]),
    }


SHADED_210 = MeshPatt(Perm((2, 1, 0)), [(0, 0), (0, 2), (1, 0), (1, 1), (3, 1), (3, 3)])


def test_the_patterns_left_must_keep_out_the_longest_perms_learned_from():
    """The avoiders of a shaded 210. Of the four patterns learned from the
    permutations up to length 5, a longer member contains one. The other three keep
    out each of those up to length 4 that they must, and miss 14203, of length 5."""
    basis, steps = steps_of_auto_bisc(lambda perm: perm.avoids(SHADED_210))
    assert steps == LEARNING_FROM_LENGTH_5 + [
        "Patterns left out, as longer good perms contain them: 1 of 4",
        "!!!! The permutation 14203 avoids the patterns left !!!!",
        "Need to learn from longer perms",
        "Learning patterns of length 3 using perms of length 6",
        "Patterns left out, as longer good perms contain them: 0 of 4",
    ]
    assert basis == {3: {SHADED_210.pattern: [set(SHADED_210.shading)]}}


def test_auto_bisc_learns_again_when_a_basis_fails_and_no_other_can_do():
    """The avoiders of two shaded 201s, where 250134 is the first permutation that
    contains the second and not the first. Of the patterns learned from those up
    to length 5, one is left. It keeps out all of these that it must, and not
    250134."""
    shaded_201s = (
        MeshPatt(Perm((2, 0, 1)), [(0, 0), (1, 3), (2, 1), (3, 2)]),
        MeshPatt(Perm((2, 0, 1)), [(0, 0), (0, 1), (1, 0), (1, 1), (2, 3), (3, 3)]),
    )
    basis, steps = steps_of_auto_bisc(lambda perm: perm.avoids(*shaded_201s))
    assert steps == LEARNING_FROM_LENGTH_5 + [
        "Patterns left out, as longer good perms contain them: 3 of 4",
        "!!!! The permutation 250134 avoids the patterns !!!!",
        "A bad basis was chosen.",
        "!!!! The permutation 250134 avoids the patterns left !!!!",
        "Need to learn from longer perms",
        "Learning patterns of length 3 using perms of length 6",
        "Patterns left out, as longer good perms contain them: 2 of 7",
    ]
    found = [MeshPatt(patt, box) for patt, boxes in basis[3].items() for box in boxes]
    assert len(found) == 2
    for perm in chain.from_iterable(Perm.of_length(length) for length in range(8)):
        assert perm.avoids(*found) == perm.avoids(*shaded_201s)


# The first basis found for the avoiders of these lets in 253410
SHADED_102_AND_210 = [
    MeshPatt(Perm((1, 0, 2)), [(1, 0), (1, 3), (2, 3)]),
    MeshPatt(
        Perm((2, 1, 0)),
        [(0, 3), (1, 1), (1, 2), (2, 0), (2, 2), (2, 3), (3, 0), (3, 1)],
    ),
]


@pytest.mark.parametrize(
    "shaded, steps",
    [
        # The others suffice
        (
            [SHADED_132],
            [
                "Patterns left out, as longer good perms contain them: 0 of 4",
                "!!!! The permutation 153204 contains the patterns !!!!",
                "A bad basis was chosen.",
                "Patterns left out, as longer good perms contain them: 1 of 4",
            ],
        ),
        # The others do not
        (
            [SHADED_210],
            [
                "Patterns left out, as longer good perms contain them: 0 of 4",
                "!!!! The permutation 251304 contains the patterns !!!!",
                "A bad basis was chosen.",
                "Patterns left out, as longer good perms contain them: 1 of 4",
                "!!!! The permutation 14203 avoids the patterns left !!!!",
                "Need to learn from longer perms",
                "Learning patterns of length 3 using perms of length 6",
                "Patterns left out, as longer good perms contain them: 0 of 4",
            ],
        ),
        # The basis fails in the other way, and the next one holds. A longer member
        # contains one of the other patterns, which is never looked for
        (
            SHADED_102_AND_210,
            [
                "Patterns left out, as longer good perms contain them: 0 of 4",
                "!!!! The permutation 253410 avoids the patterns !!!!",
                "A bad basis was chosen.",
            ],
        ),
    ],
)
def test_the_basis_is_the_same_if_every_longer_length_is_crowded(
    monkeypatch, shaded, steps
):
    """All the patterns are then looked for in the longer members only once one of
    these contains a pattern of a basis."""
    labels = PropertyBitmaps(lambda perm: perm.avoids(*shaded))
    basis, _ = steps_of_auto_bisc(labels)
    monkeypatch.setattr(bisc_module, "_CROWDED", 0)
    assert steps_of_auto_bisc(labels) == (basis, LEARNING_FROM_LENGTH_5 + steps)


@pytest.mark.parametrize("found", [False, True])
def test_at_a_crowded_length_the_patterns_of_a_basis_are_looked_for_first(
    monkeypatch, found
):
    """Of the four patterns of a shaded 132, the members of length 6 contain one, and
    those of length 7 are searched for the other three. Length 8 is crowded. All three
    are looked for there only if a member is said to contain one of the basis, and the
    next basis is then not looked for there."""
    looked_for = []

    def recorded(patterns, perms):
        looked_for.append((sum(map(len, patterns[3].values())), len(next(iter(perms)))))
        return patterns_in_none(patterns, perms)

    def answered_check(SG, L, A, stop_on_failure=False):
        looked_for.append(("the basis", L))
        return not found, []

    labels = PropertyBitmaps(avoids_shaded_132)
    basis, _ = steps_of_auto_bisc(labels)
    monkeypatch.setattr(bisc_module, "patterns_in_none", recorded)
    monkeypatch.setattr(bisc_module, "patterns_suffice_for_good", answered_check)
    assert steps_of_auto_bisc(labels)[0] == basis
    in_the_end = [(3, 8)] if found else []
    assert looked_for == [(4, 6), (3, 7), ("the basis", 8)] + in_the_end


def test_at_a_crowded_length_a_basis_must_first_keep_out_the_bad_permutations(
    monkeypatch,
):
    """The patterns learned keep them all out, and the first basis lets one in. So its
    patterns are not looked for in the members of length 8. Those of the second are,
    as it lets in none."""
    checks = []

    def recorded(name, whose, check):
        def recording(SG, L, perms, stop_on_failure=False):
            answer = check(SG, L, perms, stop_on_failure)
            checks.append((whose, answer[0]))
            return answer

        monkeypatch.setattr(bisc_module, name, recording)

    recorded("patterns_suffice_for_bad", "the bad", patterns_suffice_for_bad)
    recorded("patterns_suffice_for_good", "the good", patterns_suffice_for_good)
    monkeypatch.setattr(bisc_module, "_CROWDED", 0)
    run(auto_bisc, lambda perm: perm.avoids(*SHADED_102_AND_210))
    assert checks == [
        ("the bad", True),
        ("the bad", False),
        ("the bad", True),
        ("the good", True),
    ]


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
