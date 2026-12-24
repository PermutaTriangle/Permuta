"""Tests of bisc's, auto_bisc's and run_clean_up's lives_at, for a set that
lives only at some lengths: at the other lengths a permutation is neither in
the set nor out of it. The property is never asked there and the labels there
are never read; the permutations grow to the set's next length when a basis
fails, and by one length when longer patterns are learned; each basis is
checked up to 8 at least, and at one of the set's lengths past the permutations
it is found with, which the property labels as the checks reach it, or else
auto_bisc stops; the patterns learned again for checks at a new length are
checked there only if no basis of them holds; the clean-up's bases start empty
when the set does not live at its shortest patterns' length; and on two sets,
lives_at true at every length answers and prints as no lives_at does. Without
lives_at, the growth, the checks and the clean-up's start are as before."""

import contextlib
import importlib
import io
import re
from itertools import islice
from math import factorial

import pytest

from permuta.bisc.basis_search import first_avoider, patterns_in_none
from permuta.bisc.bisc import PropertyBitmaps, auto_bisc, bisc
from permuta.bisc.bisc_subfunctions import run_clean_up
from permuta.bisc.perm_properties import smooth
from permuta.patterns.meshpatt import MeshPatt
from permuta.patterns.perm import Perm

bisc_module = importlib.import_module("permuta.bisc.bisc")

BASIS_21 = {2: {Perm((1, 0)): [set()]}}


def even(length):
    return length > 0 and length % 2 == 0


def three_n(length):
    return length > 0 and length % 3 == 0


def three_six_or_past_8(length):
    return length in (3, 6) or length > 8


def asking(lives_at, prop):
    """The property, which records each length it is asked at and fails the
    test at a length where the set does not live."""
    asked = set()

    def recorded(perm):
        assert lives_at(len(perm)), "asked at length {}".format(len(perm))
        asked.add(len(perm))
        return prop(perm)

    return recorded, asked


def identities_at(lives_at):
    def is_identity_of_a_lived_length(perm):
        return lives_at(len(perm)) and perm.is_increasing()

    return is_identity_of_a_lived_length


def bitmap_of(length, prop):
    label_bits = 0
    for index, perm in enumerate(Perm.of_length(length)):
        if prop(perm):
            label_bits |= 1 << index
    return label_bits.to_bytes((factorial(length) + 7) // 8, "little")


def run(function, *args, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = function(*args, **kwargs)
    return result, output.getvalue()


def describes_at_the_sets_lengths(basis, members, lives_at, longest):
    """Whether a permutation of each of the set's lengths up to longest avoids
    the basis exactly when it is in the set."""
    patterns = [
        MeshPatt(perm, shading)
        for by_perm in basis.values()
        for perm, shadings in by_perm.items()
        for shading in shadings
    ]
    return all(
        perm.avoids(*patterns) == members(perm)
        for length in range(longest + 1)
        if lives_at(length)
        for perm in Perm.of_length(length)
    )


@pytest.mark.parametrize("lives_at", [even, three_n])
def test_auto_bisc_describes_the_identities_at_the_sets_lengths(lives_at):
    prop, asked = asking(lives_at, identities_at(lives_at))
    answer, _ = run(auto_bisc, prop, lives_at=lives_at)
    assert answer == BASIS_21
    assert asked == {length for length in range(9) if lives_at(length)}


def test_without_lives_at_the_identities_of_even_length_are_not_described():
    """As given at every length, the set needs a pattern that keeps out the
    identities of odd length alone, which no mesh pattern of these lengths
    does: the clean-up finds no basis among them."""
    bad = PropertyBitmaps(identities_at(even))
    for length in range(5):
        bad.add_length(length)
    patterns = bisc(identities_at(even), 2, 4, lives_at=even)
    assert run(run_clean_up, patterns, bad.bad, 4)[0][0] == []


def test_the_clean_up_starts_empty_where_the_set_does_not_live():
    """The patterns of the identities of even length hold the empty
    permutation's fully shaded pattern, learned at length 0, where the set
    does not live: it keeps out the empty permutation alone, and no basis
    takes it."""
    patterns = bisc(identities_at(even), 2, 4, lives_at=even)
    assert patterns[0] == {Perm(()): [{(0, 0)}]}
    labels = PropertyBitmaps(identities_at(even))
    for length in (2, 4):
        labels.add_length(length)
    (bases, numbers), printed = run(
        run_clean_up, patterns, labels.bad, 4, limit_monitors=1, lives_at=even
    )
    assert [[numbers[number] for number in basis] for basis in bases] == [
        [(Perm((1, 0)), set())]
    ]
    assert printed == "\nThe bases found have lengths\n[1]\n"


def test_run_clean_up_does_not_read_the_bad_permutations_at_other_lengths():
    """B calls every permutation of an odd length bad; the set does not live
    there, so they are not read, and the basis is 21 alone."""
    members = identities_at(even)
    labels = PropertyBitmaps(members)
    all_bad = PropertyBitmaps(lambda perm: False)
    for length in range(6):
        labels.add_length(length)
        all_bad.add_length(length)
    mixed = {
        length: (all_bad if length % 2 else labels).bad[length] for length in range(6)
    }
    SG = bisc(members, 2, 4, lives_at=even)
    (bases, numbers), _ = run(
        run_clean_up, SG, mixed, 4, 2, limit_monitors=1, lives_at=even
    )
    assert [[numbers[number] for number in basis] for basis in bases] == [
        [(Perm((1, 0)), set())]
    ]


def test_a_basis_may_have_one_pattern_where_the_shortest_length_is_not_lived():
    """The identities of every length but 2: the shortest patterns learned are
    of length 2, 01 and 10, where the set does not live, so neither keeps out
    a bad permutation of its own, and the basis is one of them, 21."""

    def but_2(length):
        return length != 2

    answer, _ = run(auto_bisc, identities_at(but_2), lives_at=but_2)
    assert answer == BASIS_21
    assert sorted(bisc(identities_at(but_2), 2, 4, lives_at=but_2)[2]) == [
        Perm((0, 1)),
        Perm((1, 0)),
    ]


def test_a_set_with_none_of_its_lengths_in_the_sample_through_4():
    """The set lives at 5 to 8: the sample through 4 holds none of its lengths,
    the shortest patterns are of length 0, where it does not live, and the first
    basis, empty, is found bad."""

    def five_to_eight(length):
        return 5 <= length <= 8

    prop, asked = asking(five_to_eight, identities_at(five_to_eight))
    answer, _ = run(auto_bisc, prop, lives_at=five_to_eight)
    assert answer == BASIS_21
    assert asked == {5, 6, 7, 8}


@pytest.mark.parametrize(
    "prop", [Perm.stack_sortable, smooth], ids=["Av(231)", "smooth"]
)
def test_lives_at_true_at_every_length_answers_and_prints_as_before(prop):
    assert run(auto_bisc, prop, lives_at=lambda length: True) == run(auto_bisc, prop)


def test_the_labels_at_the_other_lengths_are_never_read():
    """Bitmaps that call every permutation of an odd length good, which the set
    does not live at, give the answer of the right ones, and stay as given;
    the property, asked only at even lengths, labels the rest."""
    identities = identities_at(even)
    every_odd_one_good = {
        length: bitmap_of(length, lambda perm: True) for length in range(1, 9, 2)
    }
    labels = PropertyBitmaps(identities, bitmaps=every_odd_one_good)
    answer, _ = run(auto_bisc, labels, lives_at=even)
    assert answer == BASIS_21
    assert sorted(labels.bitmaps) == list(range(1, 9))
    for length, bitmap in every_odd_one_good.items():
        assert labels.bitmaps[length] == bitmap


def test_labels_at_every_length_with_no_property_and_junk_at_the_other_lengths():
    members = identities_at(even)

    def everything(perm):
        return True

    bitmaps = {
        length: bitmap_of(length, members if even(length) else everything)
        for length in range(1, 9)
    }
    labels = PropertyBitmaps(bitmaps=bitmaps)
    answer, _ = run(auto_bisc, labels, lives_at=even)
    assert answer == BASIS_21
    assert sorted(labels.bitmaps) == list(range(1, 9))
    assert bisc(labels, 2, 6, lives_at=even) == bisc(members, 2, 6, lives_at=even)


def test_a_property_bitmaps_needs_labels_at_the_sets_lengths_alone():
    """Bitmaps of the lengths 3 and 6 alone, with no property, are all
    auto_bisc and bisc read of the identities of the lengths 3n."""
    identities = identities_at(three_n)
    labels = PropertyBitmaps(
        bitmaps={length: bitmap_of(length, identities) for length in (3, 6)}
    )
    answer, _ = run(auto_bisc, labels, lives_at=three_n)
    assert answer == BASIS_21
    assert sorted(labels.bitmaps) == [3, 6]
    assert bisc(labels, 2, 6, lives_at=three_n) == bisc(
        asking(three_n, identities)[0], 2, 6, lives_at=three_n
    )


def test_bisc_with_m_past_n_asks_the_property_at_the_sets_lengths_up_to_n():
    prop, asked = asking(even, identities_at(even))
    answer = bisc(prop, 6, 4, lives_at=even)
    assert asked == {2, 4}
    assert answer == bisc(identities_at(even), 6, 4, lives_at=even)


def test_the_view_of_the_sets_lengths_is_a_mapping_of_the_labeled_lengths():
    labels = PropertyBitmaps(identities_at(even))
    for length in (2, 4):
        labels.add_length(length)
    views = bisc_module._at_lived_lengths(labels.bad, even)
    assert sorted(views) == [2, 4]
    assert len(views) == 2
    assert 2 in views and 4 in views
    assert 0 in views and 3 in views and 7 in views
    assert 6 not in views
    assert -1 not in views and 2.5 not in views and "x" not in views
    assert views[3] == () and len(views[4]) == 23
    assert 6 not in views.keys()
    with pytest.raises(KeyError):
        views[6]


def tracing_bisc(monkeypatch, rounds=None):
    """The (m, n) of each call of bisc in auto_bisc, which must be given
    lives_at, as a function standing in for bisc sees. The call after that many
    rounds, if given, raises Checked."""
    learned = []

    def traced_bisc(A, m, n=None, report=False, *, lives_at=None):
        assert lives_at is not None
        learned.append((m, n))
        if len(learned) - 1 == rounds:
            raise Checked
        return bisc(A, m, n, report, lives_at=lives_at)

    monkeypatch.setattr(bisc_module, "bisc", traced_bisc)
    return learned


def failing_once(monkeypatch, name, call, record=None, let_in=()):
    """Make auto_bisc's check of that name fail at its call-th call alone
    (never, for 0), with the permutations given as let in, and record each call's
    L as (name, L) in record."""
    check = getattr(bisc_module, name)
    calls = []

    def failing(SG, L, *args, **kwargs):
        calls.append(None)
        if record is not None:
            record.append((name, L))
        if len(calls) == call:
            return False, list(let_in)
        return check(SG, L, *args, **kwargs)

    monkeypatch.setattr(bisc_module, name, failing)


def leaving_all_out_once(monkeypatch):
    """Make auto_bisc leave out every pattern it learned, the first time it
    looks for those that longer permutations of the set contain. Return a list
    with an entry for each time it looks, once for a length."""
    calls = []

    def leaving_out(patterns, perms):
        calls.append(None)
        return {} if len(calls) == 1 else patterns_in_none(patterns, perms)

    monkeypatch.setattr(bisc_module, "patterns_in_none", leaving_out)
    return calls


def labeling_up_to_8(monkeypatch):
    """Make auto_bisc ask the property for the lengths up to 8 alone, as it takes
    long past that. There the first permutation is labeled good and the others
    bad, as for the identities. Return a list of the lengths labeled."""
    labeled = []
    add_length = PropertyBitmaps.add_length

    def labeling(self, length):
        labeled.append(length)
        if length <= 8:
            add_length(self, length)
        else:
            self._keep(length, bisc_module._new_indices(length, [0]), good_count=1)

    monkeypatch.setattr(PropertyBitmaps, "add_length", labeling)
    return labeled


BAD = "patterns_suffice_for_bad"


class Checked(Exception):
    """Raised in place of a step of auto_bisc's, to end the run there."""


def test_learning_longer_patterns_grows_the_permutations_by_one(monkeypatch):
    """Av(132) at the even lengths: the patterns of length 2, learned from the
    permutations up to length 4, do not keep out every bad permutation, and
    the patterns of length 3 are learned from those up to length 5, as for a
    set of every length, though the set does not live there."""

    def avoids_132(perm):
        return perm.avoids(Perm((0, 2, 1)))

    learned = tracing_bisc(monkeypatch)
    prop, asked = asking(even, avoids_132)
    answer, printed = run(auto_bisc, prop, lives_at=even)
    assert answer == {3: {Perm((0, 2, 1)): [set()]}}
    assert describes_at_the_sets_lengths(answer, avoids_132, even, 8)
    assert learned == [(2, 4), (3, 5)]
    assert re.findall(r"up to length (\d+)", printed) == ["8", "8"]
    assert asked == {2, 4, 6, 8}


def test_a_failing_basis_grows_the_permutations_to_the_sets_next_length(monkeypatch):
    """The identities of even length, with the first basis made to fail: the
    permutations it was found with grow from length 4 to the set's next length,
    6, where length 5 would add nothing."""
    learned = tracing_bisc(monkeypatch)
    failing_once(monkeypatch, BAD, 2)
    answer, printed = run(auto_bisc, identities_at(even), lives_at=even)
    assert answer == BASIS_21
    assert "A bad basis was chosen.\nIncreasing perm length to 6" in printed
    assert learned == [(2, 4)]


def test_too_few_patterns_left_grow_the_permutations_to_the_sets_next_length(
    monkeypatch,
):
    """The identities of even length, with every pattern left out at first: the
    permutations they are learned from grow from length 4 to 6. That is seen at
    length 5, and the lengths 6 to 8 are not looked at. The checks stay at length
    8, and the patterns learned again are checked up to there at once."""
    learned = tracing_bisc(monkeypatch)
    looks = leaving_all_out_once(monkeypatch)
    record = []
    failing_once(monkeypatch, BAD, 0, record)
    answer, printed = run(auto_bisc, identities_at(even), lives_at=even)
    assert answer == BASIS_21
    assert "Need to learn from longer perms" in printed
    assert learned == [(2, 4), (2, 6)]
    assert record == [(BAD, 8)] * 3
    assert len(looks) == len([5]) + len([7, 8])


def test_without_lives_at_the_patterns_are_checked_at_a_new_length_at_once(
    monkeypatch,
):
    """The increasing permutations, with every pattern left out in each round: the
    permutations they are learned from grow from length 4 to 8, where the checks
    reach 9. The answers of the checks are given."""
    learned, checks = [], []

    def traced_bisc(A, m, n):
        learned.append((m, n))
        return bisc(A, m, n)

    def ending_at_9(SG, L, B, stop_on_failure=False):
        checks.append(L)
        if L == 9:
            raise Checked
        return True, []

    labeling_up_to_8(monkeypatch)
    monkeypatch.setattr(bisc_module, "bisc", traced_bisc)
    monkeypatch.setattr(bisc_module, BAD, ending_at_9)
    monkeypatch.setattr(bisc_module, "patterns_in_none", lambda SG, perms: {})
    with pytest.raises(Checked):
        run(auto_bisc, Perm.is_increasing)
    assert learned == [(2, 4), (2, 5), (2, 6), (2, 7), (2, 8)]
    assert checks == [8, 8, 8, 8, 9]


def test_after_a_bad_basis_the_patterns_left_must_suffice_for_the_next(monkeypatch):
    """The increasing permutations, with 01234567 given as one that the first basis
    lets in. The patterns left are checked on it, and on all of those up to length
    5 that the next basis has to keep out. They do not keep out 01234567, so they
    are learned again, and no basis is chosen among them."""
    learned, checked = [], []

    def traced_bisc(A, m, n):
        learned.append((m, n))
        return bisc(A, m, n)

    def recorded(patterns, perms):
        checked.append(list(perms))
        return first_avoider(patterns, checked[-1])

    monkeypatch.setattr(bisc_module, "bisc", traced_bisc)
    monkeypatch.setattr(bisc_module, "first_avoider", recorded)
    failing_once(monkeypatch, BAD, 2, let_in=[Perm(range(8))])
    answer, printed = run(auto_bisc, Perm.is_increasing)
    assert answer == BASIS_21
    assert "!!!! The permutation 01234567 avoids the patterns left !!!!" in printed
    assert learned == [(2, 4), (2, 5)]
    not_increasing = [
        perm
        for length in range(6)
        for perm in Perm.of_length(length)
        if not perm.is_increasing()
    ]
    assert checked == [[Perm(range(8)), *not_increasing]]


def test_the_checks_never_fall_after_a_bad_basis(monkeypatch):
    """The increasing permutations with lives_at true at every length, with the
    first basis made to fail: n grows by one, to 5, whose next length, 6, lies
    below the checks' 8, and they stay at 8."""
    record = []
    failing_once(monkeypatch, BAD, 2, record)
    answer, printed = run(auto_bisc, Perm.is_increasing, lives_at=lambda length: True)
    assert "Increasing perm length to 5" in printed
    assert record == [(BAD, 8)] * 3
    assert answer == BASIS_21


def test_the_checks_after_a_bad_basis_reach_the_sets_next_length_past_n(
    monkeypatch,
):
    """The identities of the lengths 3n, with the first basis made to fail: n
    goes from 4 to 6, so the basis found with the permutations through 6 is
    checked through 9, the set's next length past 6. The patterns it is found
    among, learned again, are checked through 6 alone, as it holds."""
    record = []
    failing_once(monkeypatch, BAD, 2, record)
    answer, printed = run(auto_bisc, identities_at(three_n), lives_at=three_n)
    assert "A bad basis was chosen." in printed
    assert "Increasing perm length to 6" in printed
    assert record == [(BAD, 8), (BAD, 8), (BAD, 6), (BAD, 9)]
    assert answer == BASIS_21


@pytest.mark.parametrize(
    "missed, suffice, next_round",
    [
        (None, None, (2, 9)),
        (Perm(range(9)), True, (2, 9)),
        (Perm(range(9)), False, (3, 7)),
    ],
    ids=["those left suffice", "all of them suffice", "all of them do not suffice"],
)
def test_the_patterns_are_checked_past_the_permutations_if_those_left_fail_there(
    monkeypatch, missed, suffice, next_round
):
    """The identities of the lengths 3, 6 and from 9 on, with the first two bases
    made to fail. The patterns learned again after the first are checked up to 6,
    and up to 9 only when those left, whose basis failed there, miss a
    permutation of length 9. If all of them suffice, the permutations grow to the
    set's next length, 9, and if not, longer patterns are learned. The answers of
    the checks are given."""

    checks = []
    answers = iter([True, False, True, False, suffice])
    avoiders = iter([None, missed])

    def answered_check(SG, L, B, stop_on_failure=False):
        checks.append(("a basis" if SG == BASIS_21 else "the patterns", L))
        return next(answers), []

    labeling_up_to_8(monkeypatch)
    learned = tracing_bisc(monkeypatch, rounds=2)
    monkeypatch.setattr(bisc_module, BAD, answered_check)
    monkeypatch.setattr(bisc_module, "patterns_in_none", lambda SG, perms: SG)
    monkeypatch.setattr(bisc_module, "first_avoider", lambda SG, perms: next(avoiders))
    with pytest.raises(Checked):
        run(auto_bisc, identities_at(three_six_or_past_8), lives_at=three_six_or_past_8)
    assert checks == [
        ("the patterns", 8),
        ("a basis", 8),
        ("the patterns", 6),
        ("a basis", 9),
    ] + ([] if missed is None else [("the patterns", 9)])
    assert learned == [(2, 4), (2, 6), next_round]


@pytest.mark.parametrize("suffice, next_round", [(True, (2, 9)), (False, (3, 7))])
def test_all_the_patterns_learned_are_checked_where_those_left_fail(
    monkeypatch, suffice, next_round
):
    """The same identities, with the first basis made to fail, and none of the
    patterns learned again left. Those learned, and not those left, are then checked
    up to 9: whether they suffice there decides if longer permutations or longer
    patterns come next. The answers of the checks are given."""
    checked = []
    answers = iter([True, False, True, suffice])

    def answered_check(SG, L, B, stop_on_failure=False):
        checked.append((SG, L))
        return next(answers), []

    labeling_up_to_8(monkeypatch)
    learned = tracing_bisc(monkeypatch, rounds=2)
    monkeypatch.setattr(bisc_module, BAD, answered_check)
    monkeypatch.setattr(
        bisc_module,
        "patterns_in_none",
        lambda SG, perms: SG if len(learned) == 1 else {},
    )
    with pytest.raises(Checked):
        run(auto_bisc, identities_at(three_six_or_past_8), lives_at=three_six_or_past_8)
    learned_again, checked_to = checked[2]
    assert learned_again and checked_to == 6
    assert checked[3:] == [(learned_again, 9)]
    assert learned == [(2, 4), (2, 6), next_round]


@pytest.mark.parametrize("more, looked_for", [(0, "all"), (1, "those of the basis")])
def test_a_length_with_more_than_5040_good_permutations_is_crowded(
    monkeypatch, more, looked_for
):
    """The identities of the lengths 3 and 6, with the first basis made to fail, so
    that the checks reach 9. There the first 7! permutations are given as good, or
    one more. All the patterns left are looked for among the 7!, and only those of
    the basis among more. The answers are given: no pattern is found, and the next
    basis holds."""
    bitmaps = {length: bitmap_of(length, Perm.is_increasing) for length in (3, 6)}
    good = bytes([255] * (factorial(7) // 8) + [more])
    bitmaps[9] = good.ljust(factorial(9) // 8, bytes(1))
    looks = []
    answers = iter([True, False, True, True])

    def look_for_all(SG, perms):
        looks.extend(("all", len(perm)) for perm in islice(perms, 1))
        return SG

    def look_for_the_basis(SG, L, A, stop_on_failure=False):
        looks.append(("those of the basis", L))
        return True, []

    monkeypatch.setattr(bisc_module, BAD, lambda *_, **__: (next(answers), []))
    monkeypatch.setattr(bisc_module, "patterns_in_none", look_for_all)
    monkeypatch.setattr(bisc_module, "patterns_suffice_for_good", look_for_the_basis)
    answer, _ = run(auto_bisc, PropertyBitmaps(bitmaps=bitmaps), lives_at=three_n)
    assert answer == BASIS_21
    assert looks == [("all", 6), (looked_for, 9)]


def test_a_bad_basis_needing_bitmaps_the_property_bitmaps_lacks_ends_the_search():
    """The lengths 3n, with the avoiders of 012 at 3 and 6 and nothing at 9,
    given as the bitmaps of 3 and 6 alone, with no property. The first basis
    fails the check of the bad permutations, n grows to 6, and the checks must
    reach 9, which has no labels and no property to label it: auto_bisc says
    so and returns None, as it does at a round's end."""

    def member(perm):
        return len(perm) in (3, 6) and perm.avoids(Perm((0, 1, 2)))

    labels = PropertyBitmaps(
        bitmaps={length: bitmap_of(length, member) for length in (3, 6)}
    )
    answer, printed = run(auto_bisc, labels, lives_at=three_n)
    assert answer is None
    assert "A bad basis was chosen.\nIncreasing perm length to 6\n" in printed
    assert printed.endswith("You need to add bitmaps of longer permutations\n")
    assert sorted(labels.bitmaps) == [3, 6]


def test_patterns_that_miss_a_permutation_of_a_new_length_are_learned_again(
    monkeypatch,
):
    """The avoiders of 210 at the lengths 3 and 6, and no permutation at 9 or
    10, given as bitmaps with no property. The patterns learned from the length
    3 suffice at 6, but the first basis fails there, so the checks must reach 9.
    The patterns learned again, from the length 6, have a basis that fails at 9,
    and so do they all: 012345678 contains none of them. So longer ones are
    learned, until the checks need the length 11."""

    def member(perm):
        return perm.avoids(Perm((2, 1, 0)))

    bitmaps = {length: bitmap_of(length, member) for length in (3, 6)}
    bitmaps.update({length: bytes(factorial(length) // 8) for length in (9, 10)})
    learned = tracing_bisc(monkeypatch)
    answer, printed = run(
        auto_bisc,
        PropertyBitmaps(bitmaps=bitmaps),
        lives_at=lambda length: length in (3, 6) or length >= 9,
    )
    assert learned == [(2, 4), (3, 5), (3, 6), (4, 7), (5, 8), (6, 9)]
    assert printed.count("A bad basis was chosen.") == 2
    checked = re.findall(r"checking the learned patterns up to length (\d+)", printed)
    assert checked == ["8", "8", "6", "9", "9", "9", "10"]
    assert "!!!! The permutation 012345678 avoids the patterns !!!!" in printed
    assert answer is None
    assert printed.endswith("You need to add bitmaps of longer permutations\n")


def test_the_checks_reach_one_of_the_sets_lengths_past_the_permutations(
    monkeypatch,
):
    """The identities of the lengths 3, 9, 15 and on: with none of the set's
    lengths from 5 to 8, the first check of what is learned from the
    permutations up to length 4 reaches 9, not 8, and the property labels the
    lengths 3 and 9 alone for it."""

    def lengths_6n_plus_3(length):
        return length % 6 == 3

    checked_to = []

    def first_check(SG, L, B, stop_on_failure=False):
        checked_to.append(L)
        raise Checked

    monkeypatch.setattr(bisc_module, "patterns_suffice_for_bad", first_check)
    prop, asked = asking(lengths_6n_plus_3, identities_at(lengths_6n_plus_3))
    with pytest.raises(Checked):
        run(auto_bisc, prop, lives_at=lengths_6n_plus_3)
    assert checked_to == [9]
    assert asked == {3, 9}


@pytest.mark.parametrize(
    "too_few_left, checks",
    [
        (False, [(BAD, 8), (BAD, 8), (BAD, 6), (BAD, 10)]),
        (True, [(BAD, 8), (BAD, 6), (BAD, 10)]),
    ],
    ids=["A bad basis was chosen", "Too few patterns left"],
)
def test_the_sets_next_length_the_checks_reach_is_labeled(
    monkeypatch, too_few_left, checks
):
    """The identities of the lengths 3, 6 and from 10 on, with the first basis
    made to fail, or every pattern left out at first: the permutations grow from
    length 4 to 6, and the checks from 8 to 10, the set's next length past 6. The
    length 10, and not 9, is labeled before the first check up to 10, that of the
    next basis, which ends the run: the patterns it is found among are checked up
    to 6."""

    def lives_at(length):
        return length in (3, 6) or length >= 10

    check = bisc_module.patterns_suffice_for_bad

    def ending_at_10(SG, L, B, stop_on_failure=False):
        if L == 10:
            raise Checked
        return check(SG, L, B, stop_on_failure)

    labeled = labeling_up_to_8(monkeypatch)
    monkeypatch.setattr(bisc_module, BAD, ending_at_10)
    record = []
    failing_once(monkeypatch, BAD, 0 if too_few_left else 2, record)
    if too_few_left:
        leaving_all_out_once(monkeypatch)
    prop, asked = asking(lives_at, identities_at(lives_at))
    with pytest.raises(Checked):
        run(auto_bisc, prop, lives_at=lives_at)
    assert record == checks
    assert labeled == [3, 6, 10]
    assert asked == {3, 6}


def test_the_new_lengths_are_labeled_and_printed_at_the_sets_lengths_alone():
    """Lengths 2 to 6 for a set of the even lengths, with length 2 labeled
    already: 4 and 6 are labeled, each with its line, and 3 and 5 are not."""
    labels = PropertyBitmaps(Perm.is_increasing)
    for length in range(3):
        labels.add_length(length)
    labeled, printed = run(
        bisc_module._label_missing_lengths, labels, range(2, 7), even
    )
    assert labeled
    assert printed.splitlines() == [
        "Adding perms of length 4",
        "Adding perms of length 6",
    ]
    assert sorted(labels.bitmaps) == [0, 1, 2, 4, 6]


def test_without_lives_at_every_basis_keeps_out_the_shortest_patterns():
    """Every permutation but 21: the bad 21 is kept out by its own pattern alone,
    the fully shaded 21, and no permutation of length 3 is bad, so every basis
    starts with that pattern, as before, not empty."""

    def all_but_21(perm):
        return perm != Perm((1, 0))

    labels = PropertyBitmaps(all_but_21)
    for length in range(4):
        labels.add_length(length)
    SG = bisc(all_but_21, 2, 3)
    (bases, numbers), _ = run(run_clean_up, SG, labels.bad, 3)
    assert [[numbers[number][0] for number in basis] for basis in bases] == [
        [Perm((1, 0))]
    ]


def avoids_123_and_321(perm):
    return perm.avoids(Perm((0, 1, 2)), Perm((2, 1, 0)))


def test_without_lives_at_the_basis_keeps_out_each_of_the_shortest_patterns():
    """Av(123, 321): each of its two shortest patterns is a bad permutation that
    only its own patterns keep out, so the basis has both."""
    answer, printed = run(auto_bisc, avoids_123_and_321)
    assert answer == {3: {Perm((0, 1, 2)): [set()], Perm((2, 1, 0)): [set()]}}
    assert "!!! Found a basis with 2 patts of length at most 3" in printed


def test_without_lives_at_a_failing_basis_grows_n_by_one(monkeypatch):
    failing_once(monkeypatch, BAD, 2)
    answer, printed = run(auto_bisc, Perm.is_increasing)
    assert "Increasing perm length to 5" in printed
    assert answer == BASIS_21


def test_without_lives_at_too_few_patterns_left_grow_n_by_one(monkeypatch):
    leaving_all_out_once(monkeypatch)
    answer, printed = run(auto_bisc, Perm.is_increasing)
    assert "Need to learn from longer perms" in printed
    assert "Learning patterns of length 2 using perms of length 5" in printed
    assert answer == BASIS_21


def test_without_lives_at_the_checks_stay_at_8_where_n_reaches_7():
    """Av(12345) is learned at m = 5 from the permutations through 7, and L stays
    8, as before."""

    def avoids_12345(perm):
        return perm.avoids(Perm((0, 1, 2, 3, 4)))

    answer, printed = run(auto_bisc, avoids_12345)
    assert "up to length 9" not in printed
    assert answer == {5: {Perm((0, 1, 2, 3, 4)): [set()]}}


def test_without_lives_at_the_checks_stay_for_the_round_after_bad_bases(monkeypatch):
    """The increasing permutations, with four bases in a row made to fail: n
    grows by one each time, to 8, and the checks stay at 8 for the round, as
    before, though the last basis is found with the permutations through 8."""
    check = bisc_module.patterns_suffice_for_bad
    checked_to = []

    def failing_four_times(SG, L, B, stop_on_failure=False):
        checked_to.append(L)
        if 2 <= len(checked_to) <= 5:
            return False, []
        return check(SG, L, B, stop_on_failure)

    monkeypatch.setattr(bisc_module, BAD, failing_four_times)
    answer, printed = run(auto_bisc, Perm.is_increasing)
    assert "Increasing perm length to 8" in printed
    assert checked_to == [8] * 6
    assert "Adding perms" not in printed
    assert answer == BASIS_21


def test_a_function_standing_in_for_bisc_need_not_take_lives_at(monkeypatch):
    """Without lives_at, auto_bisc calls bisc as before, so a function standing
    in for it, as one that traces it may, keeps working with its old signature."""
    old_bisc = bisc_module.bisc

    def bisc_with_its_old_signature(A, m, n=None, report=False):
        return old_bisc(A, m, n, report)

    monkeypatch.setattr(bisc_module, "bisc", bisc_with_its_old_signature)
    assert run(auto_bisc, Perm.stack_sortable)[0] == {3: {Perm((1, 2, 0)): [set()]}}


NOT_A_FUNCTION = r"^lives_at must be None or a function of the length, not {}$"
NOT_A_PROPERTY = r"^lives_at needs the set as a property or a PropertyBitmaps, not {}$"


def test_lives_at_must_be_a_function_with_a_property_or_a_property_bitmaps():
    with pytest.raises(TypeError, match=NOT_A_FUNCTION.format("list")):
        auto_bisc(Perm.is_increasing, lives_at=[2, 4])
    with pytest.raises(TypeError, match=NOT_A_FUNCTION.format("int")):
        bisc(Perm.is_increasing, 2, 4, lives_at=4)
    identities = [Perm(range(length)) for length in range(9)]
    for prop, type_name in (
        (identities, "list"),
        (({2: [Perm((0, 1))]}, {2: [Perm((1, 0))]}), "tuple"),
        ("smooth", "str"),
    ):
        with pytest.raises(ValueError, match=NOT_A_PROPERTY.format(type_name)):
            auto_bisc(prop, lives_at=even)
    for A, type_name in (
        (identities, "list"),
        ({length: [Perm(range(length))] for length in range(5)}, "dict"),
    ):
        with pytest.raises(ValueError, match=NOT_A_PROPERTY.format(type_name)):
            bisc(A, 2, 4, lives_at=even)


def test_the_next_length_is_the_very_next_one_when_the_set_lives_there():
    assert bisc_module._next_length(4, lambda length: length == 5) == 5
    assert bisc_module._next_length(4, lambda length: True) == 5
    assert bisc_module._next_length(4, None) == 5


def test_the_sets_next_length_is_looked_for_within_64_lengths():
    """A set with no length past the first permutations auto_bisc learns from,
    4: its next length is looked for from 5 to 68."""
    with pytest.raises(
        ValueError, match=r"^lives_at holds at none of the 64 lengths from 5 to 68$"
    ):
        auto_bisc(Perm.is_increasing, lives_at=lambda length: 0 < length <= 4)
    assert bisc_module._next_length(4, lambda length: length == 68) == 68
    with pytest.raises(ValueError, match=r"from 5 to 68$"):
        bisc_module._next_length(4, lambda length: length == 69)


def test_after_a_bad_basis_the_sets_next_length_is_looked_for_within_64_lengths(
    monkeypatch,
):
    """The identities of the lengths 3 and 6 alone, with the first basis made
    to fail: n grows to 6, and the set has no length from 7 to 70 to check the
    next basis at, so a ValueError says so."""

    def three_or_six(length):
        return length in (3, 6)

    failing_once(monkeypatch, BAD, 2)
    with pytest.raises(
        ValueError, match=r"^lives_at holds at none of the 64 lengths from 7 to 70$"
    ):
        run(auto_bisc, identities_at(three_or_six), lives_at=three_or_six)
