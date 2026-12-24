import bisect
import functools
import itertools
import json
import os
import re
import types
from array import array
from collections.abc import Collection, Mapping, Sequence
from math import factorial
from typing import (
    Any,
    Callable,
    Dict,
    Final,
    Iterable,
    Iterator,
    List,
    Optional,
    Tuple,
    TypeGuard,
    Union,
)

from permuta.bisc.basis_search import (
    _mesh_patterns,
    first_avoider,
    patterns_in_none,
    smallest_basis,
)
from permuta.bisc.bisc_subfunctions import (
    _lives,
    _LivesAt,
    _Patterns,
    forb,
    mine,
    patterns_suffice_for_bad,
    patterns_suffice_for_good,
    show_me,
    show_me_basis,
    to_sg_format,
)
from permuta.patterns.perm import Perm


def bisc(
    A: Union[
        List[Perm],
        Callable[[Perm], bool],
        Mapping[int, Collection[Perm]],
        "PropertyBitmaps",
    ],
    m: int,
    n: Optional[int] = None,
    report: bool = False,
    *,
    lives_at: Optional[_LivesAt] = None,
) -> _Patterns:
    """Return the forbidden patterns of length up to m of a set of permutations.

    They are learned from the set's permutations up to length n. A is the set:
    a list of its permutations, a property (a function), a Mapping from each
    length to the set's permutations of that length, or a PropertyBitmaps. Each
    is turned into a PropertyBitmaps, whose good permutations of each length up
    to max(m, n) the patterns are read from.
    - A list's permutations are the good ones, and a length with none listed
      is empty. Without n, n is the list's longest length.
    - A property labels the lengths up to n, and a length past n, when m > n,
      is read as empty. Without n, n is 7, and bisc says so.
    - A Mapping is read for each length up to max(m, n), and one it lacks is
      its KeyError. Without n, n is its longest length.
    - A PropertyBitmaps keeps the labels it has, and labels with its property
      each length up to max(m, n) that has none, keeping those too; with no
      property, a ValueError names the first such length. So when m > n, its
      lengths past n hold the property's labels, where a bare property's are
      read as empty, and the two can answer differently. Without n, n is its
      longest labeled length, however short, and 7 if it has no labels but a
      property.
    report prints the progress of the search.

    lives_at is for a set that lives only at some lengths: a function of the
    length, true at the set's lengths, with A a property or a PropertyBitmaps.
    At the other lengths a permutation is neither in the set nor out of it:
    the property is not asked there, their labels are not read, and a
    PropertyBitmaps needs none there. None, the default, is every length. A
    lives_at that is not a function is a TypeError, and one with A a list or a
    Mapping a ValueError.

    The patterns are returned as a dictionary from length to {pattern:
    [shadings]}, where each shading is a set of boxes, and an empty one makes
    the pattern classical.

    Examples:
        >>> bisc(Perm.stack_sortable, 3, 5)
        {3: {Perm((1, 2, 0)): [set()]}}
        >>> asked = set()
        >>> def is_identity_of_even_length(perm):
        ...     asked.add(len(perm))
        ...     return len(perm) % 2 == 0 and perm.is_increasing()
        >>> def even(length):
        ...     return length > 0 and length % 2 == 0
        >>> bisc(is_identity_of_even_length, 2, 4, lives_at=even)[2]
        {Perm((1, 0)): [set()]}
        >>> sorted(asked)
        [2, 4]
    """
    _check_lives_at(A, lives_at)
    if isinstance(A, list):
        if n is None:
            n = max(len(perm) for perm in A)
        property_bitmaps = _from_perms_by_length(_perms_by_length(A, max(m, n)))

    elif isinstance(A, types.FunctionType):
        if n is None:
            print("I will use permutations up to length 7")
            n = 7
        property_bitmaps = PropertyBitmaps(A)
        property_bitmaps._label_missing(range(n + 1), lives_at=lives_at)
        # mine() reads the lengths up to m too, and a length past n is read as
        # empty: none of its permutations is good
        for length in range(n + 1, m + 1):
            property_bitmaps._keep(length, _new_indices(length), 0)

    elif isinstance(A, Mapping):
        if n is None:
            n = max(A.keys())
        property_bitmaps = _from_perms_by_length(
            {length: A[length] for length in range(max(m, n) + 1)}
        )

    elif isinstance(A, PropertyBitmaps):
        property_bitmaps = A
        if n is None:
            if A.bitmaps:
                n = max(A.bitmaps)
            elif A.prop is not None:
                print("I will use permutations up to length 7")
                n = 7
            else:
                raise ValueError("The PropertyBitmaps has no bitmaps and no property")
        longest_length = max(m, n)
        missing_length = A._label_missing(range(longest_length + 1), lives_at=lives_at)
        if missing_length is not None:
            raise ValueError(
                "bisc needs bitmaps up to length {}, and the PropertyBitmaps "
                "has none of length {} and no property".format(
                    longest_length, missing_length
                )
            )

    else:
        print(
            """BiSC can accept inputs:
        1. A list of permutations
        2. A property of permutations
        3. A dictionary of lengths pointing to permutations
        4. A PropertyBitmaps"""
        )
        assert False

    ci, goodpatts = mine(
        _at_lived_lengths(property_bitmaps.good, lives_at), m, n, report=report
    )
    SG: _Patterns = forb(ci, goodpatts, m, report=report)

    return SG


def auto_bisc(
    prop: Union[
        Callable[[Perm], bool],
        List[Perm],
        Tuple[Dict[int, List[Perm]], Dict[int, List[Perm]]],
        str,
        "PropertyBitmaps",
    ],
    *,
    lives_at: Optional[_LivesAt] = None,
) -> Optional[_Patterns]:
    """Return a basis of forbidden patterns that describes a set of permutations.

    auto_bisc grows the length of the patterns, and of the permutations they
    are learned from, until the patterns found describe the set on every
    permutation up to length L: at least 8, and past the permutations learned
    from. It returns None when the input is too short to check a basis.

    prop is the set: a property of permutations (a function), a list of
    permutations, a tuple of two dictionaries (length -> the permutations in
    the set, and those not in it), the name of a set in
    permuta/resources/bisc, or a PropertyBitmaps. Each is turned into a
    PropertyBitmaps at the start, whose views give the good and the bad
    permutations of each length.
    - A property labels the lengths up to 8 at the start, and each longer one
      when auto_bisc first needs it.
    - A list's permutations are the good ones, and the others are bad.
    - For a tuple of dictionaries, or a stored set, the good and the bad
      permutations of each length up to the shorter dictionary's longest must
      not overlap, and must together be all of that length's permutations, or
      a ValueError is raised. A length one of them lacks is empty in it, and a
      permutation given twice on one side counts once.
    - A PropertyBitmaps labels the lengths it lacks with its property, and
      they are added to it, so that a later run reuses them. Without a
      property, auto_bisc stops when it needs a length it lacks, as it does
      for a tuple of dictionaries.

    lives_at is for a set that lives only at some lengths: a function of the
    length, true at the set's lengths, with prop a property or a
    PropertyBitmaps. At the other lengths a permutation is neither in the set
    nor out of it: the property is not asked there, their labels are not read,
    and a basis need not keep out any of their permutations. When the
    permutations a basis is found with, or learned from, must grow, it is to the
    set's next length, since a length between adds nothing; when longer
    patterns are learned, they grow by one length, as for a set of every
    length. Each basis is checked up to L, which reaches the set's next length
    past the permutations it is found with; that length must lie within 64
    lengths of them, or a ValueError says so. None, the default, is every
    length. A lives_at that is not a function is a TypeError, and one with
    prop of another kind a ValueError.

    The patterns learned that a good permutation of length up to L contains are
    left out. When the others do not keep out every bad permutation up to L,
    patterns are learned again, from longer permutations, or longer patterns when
    all those learned do not keep them out either. Else the basis has as few of
    them as can keep out the bad permutations. Of such bases it has the shortest
    patterns, by the sum of their lengths, and then the fewest shaded boxes. It is
    returned in the form bisc returns its patterns.

    Examples:
        >>> import contextlib
        >>> import io
        >>> with contextlib.redirect_stdout(io.StringIO()):
        ...     basis = auto_bisc(Perm.is_increasing)
        >>> basis
        {2: {Perm((1, 0)): [set()]}}
        >>> def is_identity_of_length_3n(perm):
        ...     return len(perm) % 3 == 0 and perm.is_increasing()
        >>> with contextlib.redirect_stdout(io.StringIO()):
        ...     basis = auto_bisc(
        ...         is_identity_of_length_3n,
        ...         lives_at=lambda length: length > 0 and length % 3 == 0,
        ...     )
        >>> basis
        {2: {Perm((1, 0)): [set()]}}
    """
    _check_lives_at(prop, lives_at)
    L = 8  # Want to sanity check on at least S8, and one above n
    n = 4
    m = 2
    # The sanity checks reach one of the set's lengths above n
    L = max(L, _next_length(n, lives_at))

    if isinstance(prop, list):
        # If a list is passed in then its permutations are the good ones, and
        # the others up to its longest length are the bad ones
        listed_lengths = {len(perm) for perm in prop}
        if L not in listed_lengths:
            print("You should have permutations up to length at least 8")
            return None
        longest_length = max(listed_lengths)
        # Printed as when the bad permutations were made into lists, so that
        # what auto_bisc prints does not change; now they are read from the
        # labels of the good ones
        for i in range(L, longest_length + 1):
            print("Populating the dictionary of bad perms of length ", i)
        property_bitmaps = _from_perms_by_length(_perms_by_length(prop, longest_length))

    elif isinstance(prop, types.FunctionType):
        # If a property is passed in then it labels the lengths up to S8 now,
        # and the longer ones as they are needed
        property_bitmaps = PropertyBitmaps(prop)
        property_bitmaps._label_missing(range(L + 1), lives_at=lives_at)

    elif isinstance(prop, PropertyBitmaps):
        # The lengths the PropertyBitmaps lacks are labeled with its
        # property, if it has one
        property_bitmaps = prop
        if property_bitmaps._label_missing(range(L + 1), lives_at=lives_at) is not None:
            print("You should have bitmaps up to length at least 8")
            return None

    elif (
        isinstance(prop, tuple)
        and isinstance(prop[0], dict)
        and isinstance(prop[1], dict)
    ):
        # If you already have the dictionaries you can pass them in as a tuple
        if L not in prop[0].keys():
            print("You should have permutations up to length at least 8")
            return None
        property_bitmaps = _from_good_and_bad(prop[0], prop[1])
        if L - 1 not in property_bitmaps.bitmaps:
            # The bad permutations stop short of the lengths up to L - 1, which
            # auto_bisc learns from before its sanity checks reach L
            print("You need to add longer permutations to the dictionaries")
            return None

    elif isinstance(prop, str):
        # If you pass in a string we assume it is pointing to a file in permsets
        print("Attempting to read perms from permsets")
        stored_set = _read_stored_set(prop, L)
        if stored_set is None:
            print("The required files do not exist")
            return None
        property_bitmaps = _from_good_and_bad(*stored_set)

    else:
        print(
            """BiSC can accept inputs:
        1. A list of permutations
        2. A property of permutations
        3. A tuple of two dictionaries of lengths pointing to permutations
        4. A string
        5. A PropertyBitmaps"""
        )
        assert False

    # length -> the good (A) and the bad (B) permutations of that length
    A = _at_lived_lengths(property_bitmaps.good, lives_at)
    B = _at_lived_lengths(property_bitmaps.bad, lives_at)
    # bisc is given lives_at only when there is one, so that a function standing
    # in for it, as one that traces it may, need not take it otherwise
    lives_at_keyword: Dict[str, Any] = (
        {} if lives_at is None else {"lives_at": lives_at}
    )

    # The length that the learned patterns are checked up to, set for each round
    checked_to = L
    while True:
        print("Learning patterns of length {} using perms of length {}".format(m, n))
        SG = bisc(property_bitmaps, m, n, **lives_at_keyword)
        show_me(SG, more=True)

        suffice = SG != {} and _learned_patterns_suffice(SG, checked_to, B)

        if suffice:
            print(
                "These patterns seem to suffice, I will now try to find a small basis"
            )

            # They are learned from the good permutations up to length n. A longer
            # one may contain some of them, and a basis can have none of those, so
            # they are left out. To look for all of them takes long at a crowded
            # length, one with many good permutations. So a basis is chosen first, and
            # only its patterns are looked for there. When none of them is found, it is
            # also a smallest basis of the patterns that a look for all would leave
            longer_perms = [A[length] for length in range(n + 1, L + 1)]
            crowded = [perms for perms in longer_perms if len(perms) > _CROWDED]
            patterns_left, avoider = _leave_out(
                SG, [perms for perms in longer_perms if len(perms) <= _CROWDED], n, B
            )

            while avoider is None:
                print("Looking for a smallest basis")
                print("using perms of length {}".format(n))
                basis, dict_numbs_to_patts = smallest_basis(
                    patterns_left, _perms_up_to(n, B)
                )
                show_me_basis(basis, dict_numbs_to_patts)

                sg: _Patterns = to_sg_format(basis, dict_numbs_to_patts)

                val, avoiding_perms = patterns_suffice_for_bad(
                    sg, L, B, stop_on_failure=True
                )

                if not val:
                    print("A bad basis was chosen.")
                    # The next one is found with longer permutations. The patterns
                    # left must keep them out, and the one that this basis let in
                    next_n = _next_length(n, lives_at)
                    avoider = first_avoider(
                        patterns_left,
                        itertools.chain(avoiding_perms, _perms_up_to(next_n, B)),
                    )
                    if avoider is not None:
                        break
                    n = next_n
                    print("Increasing perm length to {}".format(n))
                    if lives_at is not None and L < _next_length(n, lives_at):
                        # The next basis is checked at one of the set's
                        # lengths past the permutations it is found with. L
                        # reaches it at the round's end, and as the patterns
                        # may not suffice there, they are learned again.
                        # Without lives_at L stays for the round, as before
                        break
                    continue

                if crowded:
                    val, _ = patterns_suffice_for_good(sg, L, A, stop_on_failure=True)
                    if not val:
                        print("A bad basis was chosen.")
                        patterns_left, avoider = _leave_out(
                            patterns_left, crowded, n, B
                        )
                        crowded = []
                        continue

                print(
                    "!!! Found a basis with {} patts of length at most {}".format(
                        len(basis), m
                    )
                )
                print("!!! for the input using perms of length {}".format(n))
                print("Basis: ", sg)
                return sg

            if avoider is not None:
                print(
                    "!!!! The permutation {} avoids the patterns left !!!!".format(
                        avoider
                    )
                )
                if checked_to < L:
                    # If all the patterns learned do not suffice, longer ones must do
                    suffice = _learned_patterns_suffice(SG, L, B)
                if suffice:
                    print("Need to learn from longer perms")
                    n = _next_length(n, lives_at)

        if not suffice:
            print("Need to learn longer patterns")
            # The permutations keep pace with the patterns, as for a set of
            # every length, at one of the set's lengths or not
            n += 1
            m += 1

        oldL = L
        past_n = _next_length(n, lives_at)
        if L < past_n:
            L = past_n
            if isinstance(prop, list) and L > max(A.keys()):
                print("You need to input a longer list of permutations")
                return None

            elif isinstance(prop, (types.FunctionType, PropertyBitmaps)):
                # The property labels the new lengths, and each is printed
                if not _label_missing_lengths(
                    property_bitmaps, range(oldL + 1, L + 1), lives_at
                ):
                    return None

            elif isinstance(prop, tuple) and L > max(A.keys()):
                print("You need to add longer permutations to the dictionaries")
                return None

            elif isinstance(prop, str) and L > max(A.keys()):
                # If you pass in a string we assume it is pointing to a file in permsets
                print("Attempting to read perms from permsets")
                stored_set = _read_stored_set(prop, L)
                if stored_set is None:
                    print("The required files do not exist")
                    return None
                property_bitmaps = _from_good_and_bad(*stored_set)
                A, B = property_bitmaps.good, property_bitmaps.bad

        # With lives_at, when patterns of the same length are learned again and the
        # checks reach a new length, the patterns are checked up to n, which the
        # search for the next basis needs, and up to L only if no basis of them
        # holds there: to check them all takes much longer than to check a basis
        check_waits = lives_at is not None and suffice and oldL < L
        checked_to = n if check_waits else L


def _bitmap_size(length: int) -> int:
    """The number of bytes in the bitmap of a length: a bit for each of its
    permutations."""
    return (factorial(length) + 7) // 8


def _set_label(bitmap: bytearray, index: int) -> None:
    """Set the label of the permutation at index: bit index % 8 of byte
    index // 8."""
    bitmap[index // 8] |= 1 << (index % 8)


def _label(bitmap: Union[bytes, bytearray], index: int) -> int:
    """The label (0 or 1) of the permutation at index."""
    return (bitmap[index // 8] >> (index % 8)) & 1


# A view unranks the permutations it wants, rather than generating all of the
# length's, when at most one in this many is wanted. Unranking one costs about 5
# (CPython 3.11) to 13 (PyPy 3.11) times as much as generating and testing one,
# measured at lengths 8 to 12, and 16 is above both
_UNRANK_WHEN_ONE_IN = 16


def _wanted_indices(
    bitmap: Union[bytes, bytearray], length: int, wanted_bit: int
) -> Iterator[int]:
    """The indices, in increasing order, of the permutations of a length whose
    label is wanted_bit. A byte with no such label is skipped whole."""
    skipped_byte = 0xFF if wanted_bit == 0 else 0
    permutation_count = factorial(length)
    for byte_index, byte in enumerate(bitmap):
        if byte != skipped_byte:
            for index in range(
                8 * byte_index, min(8 * byte_index + 8, permutation_count)
            ):
                if _label(bitmap, index) == wanted_bit:
                    yield index


# The sorted indices of a length's good permutations are kept in an array of
# this type code, unsigned integers of 8 bytes, while every index of the length
# fits in one: to length 20, since 21! is above 2**64. Past that they are kept in
# a list. Final, so that mypy takes it as the literal "Q", and the array as one
# of ints
_INDEX_TYPECODE: Final = "Q"
_INDEX_BITS = 8 * array(_INDEX_TYPECODE).itemsize
_Indices = Union["array[int]", List[int]]

# A length's labels, as a PropertyBitmaps keeps them: its bitmap, or the sorted
# indices of its good permutations
_Labels = Union[bytes, _Indices]

# A length keeps the sorted indices of its good permutations, _INDEX_BITS bits
# each, rather than its bitmap, a bit for each of its permutations, when fewer
# than one in this many of them are good: the indices are then the smaller
_SPARSE_WHEN_ONE_IN = _INDEX_BITS


def _new_indices(length: int, indices: Iterable[int] = ()) -> _Indices:
    """The sorted indices of a length's good permutations, given in increasing
    order: an array while every index of the length fits in its items, and a
    list past that."""
    if factorial(length) <= 1 << _INDEX_BITS:
        return array(_INDEX_TYPECODE, indices)
    return list(indices)


def _largest_sparse_good_count(length: int) -> int:
    """The most good permutations a length can have and keep their indices:
    fewer than one in _SPARSE_WHEN_ONE_IN of its n! permutations, so
    good_count * _SPARSE_WHEN_ONE_IN < n!, which for ints is good_count <= (n!
    - 1) // _SPARSE_WHEN_ONE_IN. n! // _SPARSE_WHEN_ONE_IN would also let
    through exactly one in _SPARSE_WHEN_ONE_IN when it divides n!, as 64
    divides n! from n = 8 on."""
    return (factorial(length) - 1) // _SPARSE_WHEN_ONE_IN


def _is_sparse(good_count: int, length: int) -> bool:
    """Whether a length with good_count good permutations keeps their indices
    rather than its bitmap."""
    return good_count <= _largest_sparse_good_count(length)


def _kept_as_bitmap(labels: _Labels) -> TypeGuard[bytes]:
    """Whether a length's labels are kept as its bitmap, rather than as the
    indices of its good permutations, in an array or a list: every reader of
    the labels tells the forms apart here. The bitmap is always bytes."""
    return isinstance(labels, bytes)


def _label_in(labels: _Labels, index: int) -> int:
    """The label (0 or 1) of the permutation at index, from a length's labels
    in either form."""
    if _kept_as_bitmap(labels):
        return _label(labels, index)
    position = bisect.bisect_left(labels, index)
    return int(position < len(labels) and labels[position] == index)


def _bitmap_from_indices(length: int, indices: Iterable[int]) -> bytearray:
    """The bitmap of a length with the bits at the given indices set."""
    bitmap = bytearray(_bitmap_size(length))
    for index in indices:
        _set_label(bitmap, index)
    return bitmap


# Bitmaps are read this many bytes at a time, each chunk as one int, to count
# their bits or the bits two of them share, so that no int is made of a whole
# bitmap
_CHUNK_BYTES = 1 << 16


def _chunks(bitmap: Union[bytes, bytearray]) -> Iterator[int]:
    """A bitmap's bytes, _CHUNK_BYTES at a time, each chunk as an int."""
    view = memoryview(bitmap)
    for start in range(0, len(view), _CHUNK_BYTES):
        yield int.from_bytes(view[start : start + _CHUNK_BYTES], "little")


def _count_bits(bitmap: Union[bytes, bytearray]) -> int:
    """The number of bits set in a bitmap: its good permutations."""
    return sum(chunk.bit_count() for chunk in _chunks(bitmap))


def _labels_from_bitmap(
    length: int, bitmap: Union[bytes, bytearray]
) -> Tuple[_Labels, int]:
    """A length's labels from its bitmap, in the form chosen by its number of
    good permutations, and that number. A bitmap kept is bytes: a bytearray
    is copied, so that changing it does not change the labels."""
    good_count = _count_bits(bitmap)
    if _is_sparse(good_count, length):
        return _new_indices(length, _wanted_indices(bitmap, length, 1)), good_count
    return bytes(bitmap), good_count


class PropertyBitmaps:
    """Which permutations of each length satisfy a property, kept compactly.

    The ones that do are good, and the others bad. `bisc` and `auto_bisc`
    build one from any of their inputs; you can also build one yourself and
    pass it in to reuse the labels between runs.

    Each length is kept as a bitmap, where bit i is the label of
    `Perm.unrank(i, length)`, or, when very few permutations are good, as the
    sorted indices of the good ones.

    Build it from a property, from bitmaps, or both. Lengths missing from the
    bitmaps are labeled with the property when needed, or `add_length` labels
    them directly. A bitmap given is bytes, a bytearray or a memoryview, with a
    bit for each permutation of its length, rounded up to whole bytes, and no
    bit set past them; otherwise a TypeError or a ValueError says what is wrong.

    The attributes `good` and `bad` map each length to its good or bad
    permutations, in lexicographic order. `good_counts` maps each length to its
    number of good permutations, and `bitmaps` to its bitmap.

    `bitmaps` builds the bitmap of a length kept as indices each time it is
    asked for it, so `items()`, `values()` and `dict(bitmaps)`, or `bitmaps`
    given to another `PropertyBitmaps`, build every such length's bitmap:
    10.9 GB for length 14. Asking whether a length is there, iterating over
    the lengths and `len()` build none.

    Examples:
        >>> pb = PropertyBitmaps(Perm.is_increasing)
        >>> pb.add_length(3)
        >>> pb.good_counts[3]
        1
        >>> list(pb.good[3])
        [Perm((0, 1, 2))]
        >>> len(pb.bad[3])
        5
        >>> pb.add_length(8)
        >>> pb.good_counts[8], len(pb.bitmaps[8])
        (1, 5040)
    """

    def __init__(
        self,
        prop: Optional[Callable[[Perm], bool]] = None,
        bitmaps: Optional[Mapping[int, Union[bytes, bytearray, memoryview]]] = None,
    ) -> None:
        self.prop = prop
        # length -> its labels, in the form chosen by its number of good
        # permutations (_is_sparse). The storage is the module's: bitmaps and
        # the views read _labels, and the constructor, add_length, bisc and the
        # functions that make a PropertyBitmaps keep a length's labels in it
        # through _keep
        self._labels: Dict[int, _Labels] = {}
        self.good_counts: Dict[int, int] = {}
        if bitmaps is not None:
            for length, bitmap in bitmaps.items():
                if not isinstance(bitmap, (bytes, bytearray, memoryview)):
                    raise TypeError(
                        "A bitmap must be bytes, a bytearray or a memoryview, "
                        "not {}".format(type(bitmap).__name__)
                    )
                if isinstance(bitmap, memoryview):
                    # Its bytes, whatever the view's format and shape
                    bitmap = bytes(bitmap)
                if len(bitmap) != _bitmap_size(length):
                    raise ValueError(
                        "A bitmap of length {} has {} bytes, and must have {}".format(
                            length, len(bitmap), _bitmap_size(length)
                        )
                    )
                # The size check leaves spare bits in the last byte only at
                # lengths 0 to 3 (7, 7, 6 and 2 of them), since n! is a
                # multiple of 8 from n = 4 on. A spare bit set would be counted
                # as a good permutation: len() of the good view would disagree
                # with its iteration, and len() of the bad view could go
                # negative.
                spare_bit_count = 8 * len(bitmap) - factorial(length)
                if spare_bit_count and bitmap[-1] >> (8 - spare_bit_count):
                    raise ValueError(
                        "A bitmap of length {} has bits set past its {} "
                        "permutations".format(length, factorial(length))
                    )
                self._keep(length, *_labels_from_bitmap(length, bitmap))
        self.bitmaps: Mapping[int, bytes] = _Bitmaps(self)
        self.good = _LengthViews(self, wanted_bit=1)
        self.bad = _LengthViews(self, wanted_bit=0)

    def _keep(self, length: int, labels: _Labels, good_count: int) -> None:
        """Keep a length's labels and its number of good permutations.

        The callers choose the labels' form by _is_sparse and make the count
        right. Every reader of the labels tells a bitmap, which is bytes, from
        indices, in an array or a list, by their type, so the form is asserted.

        Examples:
            >>> property_bitmaps = PropertyBitmaps()
            >>> property_bitmaps._keep(2, b"\\x01", 1)
            >>> list(property_bitmaps.good[2])
            [Perm((0, 1))]
        """
        assert isinstance(labels, (bytes, array, list)), type(labels).__name__
        self._labels[length] = labels
        self.good_counts[length] = good_count

    def _label_missing(
        self,
        lengths: Iterable[int],
        report: bool = False,
        lives_at: Optional[_LivesAt] = None,
    ) -> Optional[int]:
        """Label with the property each of the given lengths that has no labels.

        The lengths are taken in order, and with lives_at, a function of the
        length, those where it is false are skipped. With no property, it stops
        at the first that has no labels and returns it; otherwise it returns
        None once each has labels. report prints each length as it is labeled.

        Examples:
            >>> property_bitmaps = PropertyBitmaps(Perm.is_increasing)
            >>> property_bitmaps._label_missing(range(3))
            >>> sorted(property_bitmaps.bitmaps)
            [0, 1, 2]
            >>> PropertyBitmaps(bitmaps={0: b"\\x01"})._label_missing(range(3))
            1
            >>> PropertyBitmaps(bitmaps={0: b"\\x01"})._label_missing(
            ...     range(3), lives_at=lambda length: length != 1
            ... )
            2
        """
        for length in lengths:
            if length not in self._labels and _lives(lives_at, length):
                if self.prop is None:
                    return length
                if report:
                    print("Adding perms of length {}".format(length))
                self.add_length(length)
        return None

    def add_length(self, length: int) -> None:
        """Label the permutations of a length with the property, and keep the
        length's labels, replacing any it has. The indices of the good
        permutations are kept while they are few; once there are more than a
        length keeps as indices, they are set in the length's bitmap, and the
        rest of the length is labeled in it. It needs a property."""
        if self.prop is None:
            raise ValueError(
                "The PropertyBitmaps has no property to label length {} "
                "with".format(length)
            )
        largest_sparse_good_count = _largest_sparse_good_count(length)
        good_indices = _new_indices(length)
        # One iterator for both loops: the second goes on where the first
        # stopped
        indexed_perms = enumerate(Perm.of_length(length))
        for index, perm in indexed_perms:
            if self.prop(perm):
                good_indices.append(index)
                if len(good_indices) > largest_sparse_good_count:
                    break
        else:
            # No break: the good permutations stayed few
            self._keep(length, good_indices, len(good_indices))
            return
        # Too many for indices: they are set in the bitmap, and the second loop
        # goes on in it from the next permutation, with a bit to set for each
        # good one and nothing more
        bitmap = _bitmap_from_indices(length, good_indices)
        good_count = len(good_indices)
        # The indices now take about as much as the bitmap. Dropping them keeps
        # the peak at two bitmaps, with the bytes made of it at the end
        del good_indices
        for index, perm in indexed_perms:
            if self.prop(perm):
                _set_label(bitmap, index)
                good_count += 1
        self._keep(length, bytes(bitmap), good_count)

    def __copy__(self) -> "PropertyBitmaps":
        """Return a copy of self whose dictionaries of lengths are its own.

        copy.copy calls this. Adding a length to either, or labeling one again,
        leaves the other as it was, and the views of the copy, good, bad and
        bitmaps, read the copy. The copy is a PropertyBitmaps, whatever the
        class of self.

        Examples:
            >>> import copy
            >>> increasing = PropertyBitmaps(Perm.is_increasing)
            >>> increasing.add_length(3)
            >>> copied = copy.copy(increasing)
            >>> copied.add_length(4)
            >>> sorted(increasing.good_counts), sorted(copied.good_counts)
            ([3], [3, 4])
            >>> 4 in copied.good, 4 in increasing.good
            (True, False)
        """
        copied = PropertyBitmaps(self.prop)
        # A length's labels are replaced when it is labeled again, never
        # changed, so the copy shares them: only the dictionaries are its own
        copied._labels = dict(self._labels)
        copied.good_counts = dict(self.good_counts)
        return copied


class _LengthKeys:
    """The keys of a PropertyBitmaps' Mappings, bitmaps and the views: the
    lengths it has labels for."""

    def __init__(self, property_bitmaps: PropertyBitmaps) -> None:
        self.property_bitmaps = property_bitmaps

    def __iter__(self) -> Iterator[int]:
        return iter(self.property_bitmaps._labels)

    def __len__(self) -> int:
        return len(self.property_bitmaps._labels)


class _Bitmaps(_LengthKeys, Mapping[int, bytes]):
    """length -> its bitmap, read-only: the bitmap kept, or, for a length kept
    as the indices of its good permutations, one built from them when
    asked."""

    def __getitem__(self, length: int) -> bytes:
        labels = self.property_bitmaps._labels[length]
        if _kept_as_bitmap(labels):
            return labels
        return bytes(_bitmap_from_indices(length, labels))

    def __contains__(self, length: object) -> bool:
        # Mapping's would build the bitmap of a length kept as indices, to
        # answer whether the length is there
        return length in self.property_bitmaps._labels


class _LengthViews(_LengthKeys, Mapping[int, "_PermsOfLength"]):
    """length -> the good (or bad) permutations of that length, read-only: a
    Mapping whose keys are the lengths with labels, through which bisc and
    auto_bisc read the permutations. wanted_bit is the label of the
    permutations it gives: 1 for the good ones, 0 for the bad ones."""

    def __init__(self, property_bitmaps: PropertyBitmaps, wanted_bit: int) -> None:
        super().__init__(property_bitmaps)
        self.wanted_bit = wanted_bit

    def __getitem__(self, length: int) -> "_PermsOfLength":
        if length not in self.property_bitmaps._labels:
            raise KeyError(length)
        return _PermsOfLength(self.property_bitmaps, length, wanted_bit=self.wanted_bit)


class _PermsOfLength(Collection[Perm]):
    """The good (or bad) permutations of one length, read from its labels: a
    Collection. Iterating yields those whose label is the one wanted, in
    lexicographic order. For a length kept as the indices of its good
    permutations, the good ones are unranked from them, and the bad ones are
    the others, generated in order. From a bitmap, when few are wanted they
    are unranked, and otherwise the length's permutations are generated and
    each bit is tested. len() is the count kept with the labels, and a
    permutation is in it when its label is the one wanted."""

    def __init__(
        self, property_bitmaps: PropertyBitmaps, length: int, wanted_bit: int
    ) -> None:
        self.property_bitmaps = property_bitmaps
        self.length = length
        self.wanted_bit = wanted_bit

    def __contains__(self, perm: object) -> bool:
        # A permutation of this length: a Perm, or any other sequence of the
        # numbers 0 to length - 1, each once
        if not (
            isinstance(perm, Sequence)
            and len(perm) == self.length
            and all(isinstance(value, int) for value in perm)
            and set(perm) == set(range(self.length))
        ):
            return False
        labels = self.property_bitmaps._labels[self.length]
        index = Perm(perm).rank() - _shorter_count(self.length)
        return _label_in(labels, index) == self.wanted_bit

    def __iter__(self) -> Iterator[Perm]:
        labels = self.property_bitmaps._labels[self.length]
        wanted_count = self._wanted_count()
        if wanted_count == 0:
            # Nothing to yield, and no need to read the labels
            return iter(())
        if _kept_as_bitmap(labels):
            if wanted_count * _UNRANK_WHEN_ONE_IN <= factorial(self.length):
                return _unranked_perms(
                    _wanted_indices(labels, self.length, self.wanted_bit),
                    self.length,
                )
            return _perms_with_label(labels, self.length, self.wanted_bit)
        if self.wanted_bit:
            return _unranked_perms(labels, self.length)
        return _perms_skipping(labels, self.length)

    def __len__(self) -> int:
        # len() raises OverflowError past sys.maxsize, as for the bad
        # permutations of a length past 20
        return self._wanted_count()

    def __bool__(self) -> bool:
        return self._wanted_count() > 0

    def _wanted_count(self) -> int:
        """The number of permutations with the label wanted, of any size."""
        good_count = self.property_bitmaps.good_counts[self.length]
        return good_count if self.wanted_bit else factorial(self.length) - good_count


# Each way of iterating over a length is a generator of its own, with one small
# loop. With the three loops in one generator, PyPy 3.11 often took about a third
# longer over auto_bisc("smooth")


def _unranked_perms(indices: Iterable[int], length: int) -> Iterator[Perm]:
    """The permutations of a length at the given indices, unranked."""
    for index in indices:
        yield Perm.unrank(index, length)


def _perms_skipping(good_indices: Iterable[int], length: int) -> Iterator[Perm]:
    """The permutations of a length not at the given indices, which are in
    increasing order: the length is generated, and the good indices skipped in
    step."""
    good_index_iterator = iter(good_indices)
    next_good_index = next(good_index_iterator, None)
    for index, perm in enumerate(Perm.of_length(length)):
        if index == next_good_index:
            next_good_index = next(good_index_iterator, None)
        else:
            yield perm


def _perms_with_label(bitmap: bytes, length: int, wanted_bit: int) -> Iterator[Perm]:
    """The permutations of a length whose label in the bitmap is wanted_bit:
    the length is generated, and each bit tested."""
    for index, perm in enumerate(Perm.of_length(length)):
        if _label(bitmap, index) == wanted_bit:
            yield perm


# A set that lives only at some lengths (lives_at): how far past a length its
# next length is looked for
_LIVES_AT_HORIZON: Final = 64


def _check_lives_at(prop: object, lives_at: object) -> None:
    """Check bisc's or auto_bisc's lives_at against its input: None, or a
    function of the length with the set as a property or a PropertyBitmaps,
    which label a length only when it is read. Else a TypeError, or a
    ValueError for another input, naming the type given."""
    if lives_at is None:
        return
    if not callable(lives_at):
        raise TypeError(
            "lives_at must be None or a function of the length, not {}".format(
                type(lives_at).__name__
            )
        )
    if not isinstance(prop, (types.FunctionType, PropertyBitmaps)):
        raise ValueError(
            "lives_at needs the set as a property or a PropertyBitmaps, "
            "not {}".format(type(prop).__name__)
        )


def _learned_patterns_suffice(
    SG: _Patterns, longest: int, B: Mapping[int, Collection[Perm]]
) -> bool:
    """Whether the patterns learned keep out each bad permutation up to a length.

    auto_bisc prints the check, which ends at the first permutation that
    contains none of the patterns."""
    print("Sanity checking the learned patterns up to length {}".format(longest))
    suffice: bool
    suffice, _ = patterns_suffice_for_bad(SG, longest, B, stop_on_failure=True)
    return suffice


def _next_length(length: int, lives_at: Optional[_LivesAt]) -> int:
    """The set's next length after a length, which auto_bisc grows its
    permutations to when a basis fails, and its checks reach: length + 1 for a
    set of every length, and with lives_at the first of the 64 lengths after
    it where lives_at holds, or a ValueError naming them."""
    if lives_at is None:
        return length + 1
    for next_length in range(length + 1, length + _LIVES_AT_HORIZON + 1):
        if lives_at(next_length):
            return next_length
    raise ValueError(
        "lives_at holds at none of the {} lengths from {} to {}".format(
            _LIVES_AT_HORIZON, length + 1, length + _LIVES_AT_HORIZON
        )
    )


def _label_missing_lengths(
    property_bitmaps: "PropertyBitmaps",
    lengths: Iterable[int],
    lives_at: Optional[_LivesAt],
) -> bool:
    """Label with the property, printing each, the lengths that auto_bisc's
    checks newly reach and that have no labels, at the set's lengths alone.
    With no property it prints that bitmaps are needed and returns False at the
    first such length; else True, once each has labels."""
    missing_length = property_bitmaps._label_missing(
        lengths, report=True, lives_at=lives_at
    )
    if missing_length is not None:
        print("You need to add bitmaps of longer permutations")
        return False
    return True


def _perms_up_to(
    longest: int, perms_by_length: Mapping[int, Collection[Perm]]
) -> Iterator[Perm]:
    """The good or the bad permutations of each length up to longest."""
    return itertools.chain.from_iterable(
        perms_by_length[length] for length in range(longest + 1)
    )


# A length with more good permutations than this is crowded: auto_bisc looks there
# for the patterns of a basis first, and for all of them only when it finds one. No
# length up to 7 has more
_CROWDED = factorial(7)


def _leave_out(
    patterns: _Patterns,
    good_perms: Iterable[Iterable[Perm]],
    n: int,
    B: Mapping[int, Collection[Perm]],
) -> Tuple[_Patterns, Optional[Perm]]:
    """Leave out the patterns that a good permutation contains, printing how many.

    Return those left, and the first bad permutation up to length n that contains
    none of them, if any. A basis is found with those up to n, so then no basis of
    the patterns left will do, and the search ends. The good permutations are given
    a length at a time."""
    patterns_left, avoider = patterns, None
    count = count_left = len(_mesh_patterns(patterns))
    for perms in good_perms:
        count_before = count_left
        patterns_left = patterns_in_none(patterns_left, perms)
        count_left = len(_mesh_patterns(patterns_left))
        if count_left < count_before:
            avoider = first_avoider(patterns_left, _perms_up_to(n, B))
            if avoider is not None:
                break
    print(
        "Patterns left out, as longer good perms contain them: {} of {}".format(
            count - count_left, count
        )
    )
    return patterns_left, avoider


def _at_lived_lengths(
    views: Mapping[int, Collection[Perm]],
    lives_at: Optional[_LivesAt],
) -> Mapping[int, Collection[Perm]]:
    """The good or the bad permutations of each length, as bisc and auto_bisc
    read them: the views themselves, or with lives_at, none at the lengths
    where the set does not live."""
    if lives_at is None:
        return views
    return _AtLivedLengths(views, lives_at)


class _AtLivedLengths(Mapping[int, Collection[Perm]]):
    """length -> the good (or bad) permutations of that length, read-only, for
    a set that lives only at the lengths where lives_at holds: the views' at
    those lengths, and none at the others, where a permutation is neither in
    the set nor out of it. Every length of the others is in it, with labels or
    without, and its labels are never read; its keys are the views'."""

    def __init__(
        self,
        views: Mapping[int, Collection[Perm]],
        lives_at: _LivesAt,
    ) -> None:
        self.views = views
        self.lives_at = lives_at

    def __getitem__(self, length: int) -> Collection[Perm]:
        if not self.lives_at(length):
            return ()
        return self.views[length]

    def __contains__(self, length: object) -> bool:
        if length in self.views:
            return True
        return isinstance(length, int) and length >= 0 and not self.lives_at(length)

    def __iter__(self) -> Iterator[int]:
        return iter(self.views)

    def __len__(self) -> int:
        return len(self.views)


@functools.lru_cache(maxsize=None)
def _shorter_count(length: int) -> int:
    """The number of permutations shorter than length: a permutation's bit is
    its rank() less this."""
    return sum(factorial(shorter_length) for shorter_length in range(length))


def _indices_of(length: int, perms: Iterable[Perm]) -> Iterator[int]:
    """The indices (bits) of permutations given as ones of a length.

    Each is read once, into a Perm unless it is one, so that any sequence will
    do. One of another length raises a ValueError, and so does one that is not
    a permutation of the ints 0 to length - 1: one written from 1, whose rank()
    is another permutation's or outside the length's, or one of floats,
    Fractions, Decimals or NumPy's integers, whose rank() is not an int, or
    overflows.

    Examples:
        >>> list(_indices_of(2, [Perm((1, 0)), (0, 1)]))
        [1, 0]
        >>> list(_indices_of(3, [(0.0, 1.0, 2.0)]))
        Traceback (most recent call last):
        ...
        ValueError: (0.0, 1.0, 2.0) is not a permutation of 0 to 2
    """
    shorter_count = _shorter_count(length)
    permutation_values = set(range(length))
    for given in perms:
        # The length first, by the sequence's own len(): a tuple's is quicker
        # than a Perm's, whose __len__ is written in Python
        if len(given) != length:
            raise ValueError(
                "The permutation {!r} of length {} is given as one of length "
                "{}".format(given, len(given), length)
            )
        perm = given if isinstance(given, Perm) else Perm(given)
        index = None
        if set(perm) == permutation_values:
            try:
                index = perm.rank() - shorter_count
            except OverflowError:
                # An int does not overflow; a float can, from length 172, and so
                # can NumPy's integers past their width, in rank() or in the
                # subtraction
                pass
        # rank() computes with the values, so one that is not an int makes the
        # index another type: a check of it does for a check of each value
        if not isinstance(index, int):
            raise ValueError(
                "{!r} is not a permutation of 0 to {}".format(given, length - 1)
            )
        yield index


def _labels_of(length: int, perms: Collection[Perm]) -> Tuple[_Labels, int]:
    """The labels of a length whose good permutations are the ones given, in
    the form chosen by their number, and that number. A permutation given
    twice counts once."""
    if _is_sparse(len(perms), length):
        good_indices = _new_indices(length, sorted(set(_indices_of(length, perms))))
        return good_indices, len(good_indices)
    # Permutations given more than once can make them look many: the count of
    # the bitmap's bits chooses the form
    bitmap = _bitmap_from_indices(length, _indices_of(length, perms))
    return _labels_from_bitmap(length, bitmap)


def _overlap_count(labels: _Labels, other_labels: _Labels) -> int:
    """The number of permutations good in both of two labels of one length."""
    if not _kept_as_bitmap(labels):
        return sum(_label_in(other_labels, index) for index in labels)
    if not _kept_as_bitmap(other_labels):
        return sum(_label_in(labels, index) for index in other_labels)
    return sum(
        (chunk & other_chunk).bit_count()
        for chunk, other_chunk in zip(_chunks(labels), _chunks(other_labels))
    )


def _perms_by_length(
    perms: Iterable[Perm], longest_length: int
) -> Dict[int, List[Perm]]:
    """The permutations given, by length, for each length up to longest_length.

    A longer permutation is left out, and a length with none given is empty.

    Examples:
        >>> _perms_by_length([Perm((0, 1, 2)), Perm((1, 0)), Perm((0,))], 2)
        {0: [], 1: [Perm((0,))], 2: [Perm((1, 0))]}
    """
    perms_by_length: Dict[int, List[Perm]] = {
        length: [] for length in range(longest_length + 1)
    }
    for perm in perms:
        if len(perm) <= longest_length:
            perms_by_length[len(perm)].append(perm)
    return perms_by_length


def _from_perms_by_length(
    perms_by_length: Mapping[int, Collection[Perm]],
) -> PropertyBitmaps:
    """A PropertyBitmaps, with no property, whose good permutations of each
    length are the ones given for it."""
    property_bitmaps = PropertyBitmaps()
    for length, perms in perms_by_length.items():
        property_bitmaps._keep(length, *_labels_of(length, perms))
    return property_bitmaps


def _from_good_and_bad(
    good: Mapping[int, Collection[Perm]], bad: Mapping[int, Collection[Perm]]
) -> PropertyBitmaps:
    """A PropertyBitmaps, with no property, from the good and the bad
    permutations of each length up to the shorter mapping's longest. A length
    one of them lacks is empty in it, and a permutation given twice on one
    side counts once. The good and the bad permutations of each length must
    not overlap, and must together be all of its permutations, or a
    ValueError is raised."""
    property_bitmaps = PropertyBitmaps()
    for length in range(min(max(good), max(bad)) + 1):
        good_labels, good_count = _labels_of(length, good.get(length, ()))
        bad_labels, bad_count = _labels_of(length, bad.get(length, ()))
        in_both_count = _overlap_count(good_labels, bad_labels)
        in_neither_count = factorial(length) - (good_count + bad_count - in_both_count)
        if in_both_count or in_neither_count:
            raise ValueError(
                "The good and the bad permutations of length {} must not overlap "
                "and must together be all of its {} permutations (in both: {}, "
                "in neither: {})".format(
                    length, factorial(length), in_both_count, in_neither_count
                )
            )
        property_bitmaps._keep(length, good_labels, good_count)
    return property_bitmaps


# The name of a stored set's file, whose set name may hold underscores itself
_STORED_SET_FILE_NAME: Final = re.compile(
    r"(?P<name>.+)_(?P<kind>good|bad)_len(?P<length>[0-9]+)\.json"
)


def _read_stored_set(
    name: str, min_length: int
) -> Optional[Tuple[Dict[int, List[Perm]], Dict[int, List[Perm]]]]:
    """The good and the bad permutations of a set stored in permuta/resources/bisc.

    Its files are named <name>_<good or bad>_len<length>.json, and the name may
    hold underscores itself. The first file of each kind that goes up to
    min_length or further is read, and None is returned without one. A file
    named otherwise is passed over.

    Examples:
        >>> good, bad = _read_stored_set("stack_sortable", 8)
        >>> len(good[8]), len(bad[8])
        (1430, 38890)
    """
    good_entry = None
    bad_entry = None
    bisc_dir = os.path.join(os.path.dirname(__file__), "..", "resources", "bisc")
    bisc_dir = os.path.abspath(bisc_dir)

    with os.scandir(bisc_dir) as entries:
        for entry in entries:
            name_parts = _STORED_SET_FILE_NAME.fullmatch(entry.name)
            if name_parts is None or name_parts["name"] != name:
                continue
            entry_name = entry.name.removesuffix(".json")
            kind = name_parts["kind"]
            goes_far_enough = int(name_parts["length"]) >= min_length
            if good_entry is None and kind == "good" and goes_far_enough:
                good_entry = entry_name
            if bad_entry is None and kind == "bad" and goes_far_enough:
                bad_entry = entry_name
            if good_entry is not None and bad_entry is not None:
                break
    if good_entry is not None and bad_entry is not None:
        return (
            read_bisc_file(bisc_dir + "/" + good_entry),
            read_bisc_file(bisc_dir + "/" + bad_entry),
        )
    return None


def create_bisc_input(N, prop):
    """
    Create a dictionary, D, containing keys 1, 2, 3, ..., N. Each key points to
    a list of permutations satisfying the property prop. The dictionary E has
    the same keys and they point to the complement.
    """

    A, B = {}, {}

    for n in range(N + 1):
        An, Bn = [], []

        for perm in Perm.of_length(n):
            if prop(perm):
                An.append(perm)
            else:
                Bn.append(perm)

        A[n], B[n] = An, Bn

    return A, B


def write_bisc_files(n: int, prop, info: str) -> None:
    """Create a dictionary, D, containing keys 1, 2, 3, ..., n. Each key points to
    a list of permutations satisfying the property prop. The dictionary E has
    the same keys and they point to the complement.
    """
    good, bad = create_bisc_input(n, prop)
    write_json_to_file(good, f"{info}_good_len{n}.json")
    write_json_to_file(bad, f"{info}_bad_len{n}.json")


def write_json_to_file(json_obj, file_name):
    try:
        with open(file_name, "a+") as f:
            f.write(json.dumps(json_obj))
    except OSError:
        print(f"Could not write to file: {file_name}")


def from_json(json_string):
    json_obj = json.loads(json_string)
    return {int(key): list(map(Perm, values)) for key, values in json_obj.items()}


def read_bisc_file(path):
    try:
        with open(f"{path}.json", "r") as f:
            return from_json(f.readline())
    except (ValueError, TypeError, OSError) as e:
        print(f"File is invalid: {path}")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {e}")
        return {}
