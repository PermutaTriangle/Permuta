"""Tests of bisc's, auto_bisc's and run_clean_up's lives_at, for a set that
lives only at some lengths: at the other lengths a permutation is neither in
the set nor out of it. The property is never asked there and the labels there
are never read; the permutations grow to the set's next length when a basis
fails, and by one length when longer patterns are learned, and the checks reach
one of the set's lengths past them; the clean-up's bases start empty when the
set does not live at its shortest patterns' length; and lives_at true at every
length answers and prints as no lives_at does."""

import contextlib
import importlib
import io
import re
from math import factorial

import pytest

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
    return label_bits.to_bytes((len(list(Perm.of_length(length))) + 7) // 8, "little")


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
    does: the clean-up finds no basis, and auto_bisc learns longer patterns."""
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


def test_a_basis_may_have_one_pattern_where_the_shortest_length_is_not_lived():
    """The identities of every length but 2: the shortest patterns learned are
    of length 2, 01 and 10, where the set does not live, so neither keeps out
    a bad permutation of its own, and the first basis tried, of one pattern,
    is 21."""

    def but_2(length):
        return length != 2

    answer, printed = run(auto_bisc, identities_at(but_2), lives_at=but_2)
    assert answer == BASIS_21
    assert sorted(bisc(identities_at(but_2), 2, 4, lives_at=but_2)[2]) == [
        Perm((0, 1)),
        Perm((1, 0)),
    ]
    tried = [line for line in printed.splitlines() if line.startswith("Trying")]
    assert tried == ["Trying to find a basis with at most 1 patterns"]
    assert "You need to allow larger bases" not in printed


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


def tracing_bisc(monkeypatch):
    """The (m, n) of each call of bisc in auto_bisc, which must be given
    lives_at, as a function standing in for bisc sees."""
    learned = []

    def traced_bisc(A, m, n=None, report=False, *, lives_at=None):
        assert lives_at is not None
        learned.append((m, n))
        return bisc(A, m, n, report, lives_at=lives_at)

    monkeypatch.setattr(bisc_module, "bisc", traced_bisc)
    return learned


def failing_once(monkeypatch, name, call):
    """Make auto_bisc's check of that name fail at the call-th call alone."""
    check = getattr(bisc_module, name)
    calls = []

    def failing(*args, **kwargs):
        calls.append(None)
        if len(calls) == call:
            return False, []
        return check(*args, **kwargs)

    monkeypatch.setattr(bisc_module, name, failing)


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


@pytest.mark.parametrize(
    "failing, call, printed_line",
    [
        ("patterns_suffice_for_bad", 2, "A bad basis was chosen."),
        ("patterns_suffice_for_good", 1, "This is a bad basis."),
    ],
)
def test_a_failing_basis_grows_the_permutations_to_the_sets_next_length(
    monkeypatch, failing, call, printed_line
):
    """The identities of even length, with the first basis made to fail: the
    permutations it was found with, or learned from, grow from length 4 to the
    set's next length, 6, where length 5 would add nothing."""
    learned = tracing_bisc(monkeypatch)
    failing_once(monkeypatch, failing, call)
    answer, printed = run(auto_bisc, identities_at(even), lives_at=even)
    assert answer == BASIS_21
    assert printed_line in printed
    if failing == "patterns_suffice_for_bad":
        assert "Increasing perm length to 6" in printed
        assert learned == [(2, 4)]
    else:
        assert learned == [(2, 4), (2, 6)]


class Checked(Exception):
    """Raised in place of auto_bisc's first check, to end the run there."""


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


def test_the_checks_grow_past_a_length_the_set_skips_without_labeling_it(
    monkeypatch,
):
    """The identities of the lengths 3, 6 and from 10 on, given with the
    labels of length 10, and with the first basis made to fail: the
    permutations grow from length 4 to 6, and the checks from 8 to 10, the
    set's next length past 6. Length 9 is not labeled, and the run ends at the
    check up to 10."""

    def lives_at(length):
        return length in (3, 6) or length >= 10

    checked_to = []
    check = bisc_module.patterns_suffice_for_bad

    def checking(SG, L, B, stop_on_failure=False):
        checked_to.append(L)
        if L == 10:
            raise Checked
        return check(SG, L, B, stop_on_failure)

    failing_once(monkeypatch, "patterns_suffice_for_good", 1)
    monkeypatch.setattr(bisc_module, "patterns_suffice_for_bad", checking)
    prop, asked = asking(lives_at, identities_at(lives_at))
    identity_of_length_10 = b"\x01" + bytes((factorial(10) + 7) // 8 - 1)
    labels = PropertyBitmaps(prop, bitmaps={10: identity_of_length_10})
    with pytest.raises(Checked):
        run(auto_bisc, labels, lives_at=lives_at)
    assert checked_to == [8, 8, 10]
    assert asked == {3, 6}
    assert sorted(labels.bitmaps) == [3, 6, 10]


def test_a_function_standing_in_for_bisc_need_not_take_lives_at(monkeypatch):
    """Without lives_at, auto_bisc calls bisc and run_clean_up as before, so a
    function standing in for either, as one that traces it may, keeps working
    with their old signatures."""
    old_bisc = bisc_module.bisc
    old_run_clean_up = bisc_module.run_clean_up

    def bisc_with_its_old_signature(A, m, n=None, report=False):
        return old_bisc(A, m, n, report)

    def run_clean_up_with_its_old_signature(SG, B, bm=None, M=None, limit_monitors=0):
        return old_run_clean_up(SG, B, bm, M, limit_monitors)

    monkeypatch.setattr(bisc_module, "bisc", bisc_with_its_old_signature)
    monkeypatch.setattr(
        bisc_module, "run_clean_up", run_clean_up_with_its_old_signature
    )
    assert run(auto_bisc, Perm.stack_sortable)[0] == {3: {Perm((1, 2, 0)): [set()]}}


def test_lives_at_must_be_a_function_with_a_property_or_a_property_bitmaps():
    with pytest.raises(TypeError, match="function of the length"):
        auto_bisc(Perm.is_increasing, lives_at=[2, 4])
    with pytest.raises(TypeError, match="function of the length"):
        bisc(Perm.is_increasing, 2, 4, lives_at=4)
    identities = [Perm(range(length)) for length in range(9)]
    for prop in (identities, ({2: [Perm((0, 1))]}, {2: [Perm((1, 0))]}), "smooth"):
        with pytest.raises(ValueError, match="a property or a PropertyBitmaps"):
            auto_bisc(prop, lives_at=even)
    for A in (identities, {length: [Perm(range(length))] for length in range(5)}):
        with pytest.raises(ValueError, match="a property or a PropertyBitmaps"):
            bisc(A, 2, 4, lives_at=even)


def test_the_sets_next_length_is_looked_for_within_64_lengths():
    """A set with no length past the first permutations auto_bisc learns from,
    4: its next length is looked for from 5 to 68."""
    with pytest.raises(ValueError, match=r"^lives_at holds at no length from 5 to 68$"):
        auto_bisc(Perm.is_increasing, lives_at=lambda length: 0 < length <= 4)
    assert bisc_module._next_length(4, lambda length: length == 68) == 68
    with pytest.raises(ValueError, match=r"from 5 to 68$"):
        bisc_module._next_length(4, lambda length: length == 69)
