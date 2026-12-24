"""The search for a smallest basis among the forbidden patterns bisc learned.

A basis keeps out a permutation that contains one of its patterns. So each bad
permutation gives a list, the patterns it contains, and a basis is a choice of
patterns with at least one from every list. smallest_basis makes the lists, with
a tree of the patterns, and then looks for the best choice. Before that,
patterns_in_none leaves out the patterns that a good permutation contains, and
first_avoider tells whether those left keep out every bad one.

containment tells which of many permutations contain any of the patterns, with
the same tree. The sanity checks of patterns and of bases are made with it.

The patterns are numbered, and a set of them, such as a list, is an int whose
bits are their numbers.
"""

from bisect import bisect
from itertools import chain
from math import inf
from typing import (
    Collection,
    Dict,
    Iterable,
    Iterator,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from permuta.patterns.perm import Perm

_Shading = Set[Tuple[int, int]]
# The forbidden patterns bisc returns: length -> {pattern: [shadings]}
_Patterns = Dict[int, Dict[Perm, List[_Shading]]]
# A mesh pattern as run_clean_up names it: its length, the place of its classical
# pattern among those of that length, and of its shading among the pattern's
_Triple = Tuple[int, int, int]
# The first entries of a pattern found in a permutation: the node of the tree they
# lead to, their indices, and their values in increasing order
_Start = Tuple["_PatternTree", Tuple[int, ...], Tuple[int, ...]]


def patterns_in_none(patterns: _Patterns, perms: Iterable[Perm]) -> _Patterns:
    """Return the patterns that none of the permutations contains.

    The patterns are given in the form bisc returns them, and so are those
    returned, but for a length with none of them, which is left out.

    Examples:
        >>> SG = {2: {Perm((0, 1)): [{(1, 1)}, {(1, 0)}], Perm((1, 0)): [set()]}}
        >>> patterns_in_none(SG, [Perm((0,)), Perm((0, 1, 2))])
        {2: {Perm((1, 0)): [set()]}}
        >>> patterns_in_none(SG, [Perm((0, 1)), Perm((1, 0))])
        {}
    """
    mesh_patterns = _mesh_patterns(patterns)
    tree = _PatternTree.of(mesh_patterns)
    contained = 0
    for perm in perms:
        contained |= tree.patterns_in(perm)
    not_contained: _Patterns = {}
    for number, (patt, shading) in enumerate(mesh_patterns):
        if not contained >> number & 1:
            shadings_of = not_contained.setdefault(len(patt), {})
            shadings_of.setdefault(patt, []).append(shading)
    return not_contained


def first_avoider(patterns: _Patterns, perms: Iterable[Perm]) -> Optional[Perm]:
    """Return the first permutation that contains none of the patterns, if any.

    The patterns are given in the form bisc returns them.

    Examples:
        >>> SG = {2: {Perm((0, 1)): [{(1, 1)}]}}
        >>> first_avoider(SG, [Perm((0, 1)), Perm((0, 2, 1)), Perm((1, 0))])
        Perm((1, 0))
        >>> first_avoider(SG, [Perm((0, 1)), Perm((0, 2, 1))]) is None
        True
    """
    return next(
        (perm for perm, contains in containment(patterns, perms) if not contains),
        None,
    )


def containment(
    patterns: _Patterns, perms: Iterable[Perm]
) -> Iterator[Tuple[Perm, bool]]:
    """Yield each permutation, with whether it contains any of the patterns.

    The patterns are given in the form bisc returns them. The permutations may
    come in any order, but the lexicographic one is the quickest.

    Examples:
        >>> SG = {2: {Perm((0, 1)): [{(1, 1)}]}}
        >>> perms = [Perm((0, 1)), Perm((0, 2, 1)), Perm((1, 0))]
        >>> [contains for _, contains in containment(SG, perms)]
        [True, True, False]
    """
    # Where a pattern occurs in a permutation, it occurs in every permutation of
    # that length that begins with the same entries, up to the occurrence's last:
    # the other entries are all to the right of it, whatever their order. So what
    # the first entries show is kept for the permutations that begin with them
    tree = _PatternTree.of(_mesh_patterns(patterns))
    # The last permutation searched, with what _entries_needed found in it
    searched = Perm()
    starts: List[List[_Start]] = [[(tree, (), ())]]
    needed: Optional[int] = None
    for perm in perms:
        if len(perm) != len(searched):
            del starts[1:]
            needed = None
        if needed is None or perm[:needed] != searched[:needed]:
            shared = 0
            while shared + 1 < len(starts) and perm[shared] == searched[shared]:
                shared += 1
            del starts[shared + 1 :]
            needed = _entries_needed(perm, starts)
            searched = perm
        yield perm, needed is not None


def smallest_basis(
    patterns: _Patterns, bad_perms: Iterable[Perm]
) -> Tuple[List[_Triple], Dict[_Triple, Tuple[Perm, _Shading]]]:
    """Return a smallest basis of forbidden patterns that keeps out bad_perms.

    A basis keeps out a permutation that contains one of its patterns. Of the
    bases with the fewest patterns, the one returned has the shortest patterns,
    by the sum of their lengths, and of those the fewest shaded boxes in all. A
    bad permutation that contains none of the patterns is a ValueError.

    The patterns are given in the form bisc returns them, and the basis is
    returned as run_clean_up returns each of its bases: a sorted list of triples
    (length, pattern, shading), with the dictionary from each triple to its
    pattern and shading.

    Examples:
        >>> SG = {
        ...     2: {Perm((0, 1)): [{(0, 0), (2, 2)}, {(0, 0)}]},
        ...     3: {Perm((2, 1, 0)): [set()]},
        ... }
        >>> bad_perms = [Perm((0, 1)), Perm((1, 0, 2)), Perm((2, 1, 0))]
        >>> basis, mesh_patterns = smallest_basis(SG, bad_perms)
        >>> [mesh_patterns[triple] for triple in basis]
        [(Perm((0, 1)), {(0, 0)}), (Perm((2, 1, 0)), set())]
    """
    mesh_patterns = {
        (length, patt_place, shading_place): (patt, shading)
        for length, shadings_of in patterns.items()
        for patt_place, patt in enumerate(sorted(shadings_of))
        for shading_place, shading in enumerate(sorted(shadings_of[patt], key=sorted))
    }
    # The better a pattern is, the lower its number: the shorter ones first, then
    # those with fewer boxes shaded
    ordered = sorted(
        mesh_patterns,
        key=lambda triple: (triple[0], len(mesh_patterns[triple][1]), triple),
    )
    tree = _PatternTree.of(mesh_patterns[triple] for triple in ordered)

    # The cost of a basis, the sum of its patterns' costs, compares first their
    # number, then the sum of their lengths, then their number of shaded boxes:
    # a unit of each is more than all the patterns have of the next
    length_unit = 1 + sum(len(shading) for _, shading in mesh_patterns.values())
    pattern_unit = length_unit * (1 + sum(length for length, _, _ in ordered))
    costs = [
        pattern_unit + length_unit * triple[0] + len(mesh_patterns[triple][1])
        for triple in ordered
    ]
    chosen = _cheapest_choice(_lists(tree, bad_perms), costs)
    assert chosen is not None, "every list has a pattern, so there is a choice"
    return sorted(ordered[number] for number in _members(chosen)), mesh_patterns


def _mesh_patterns(patterns: _Patterns) -> List[Tuple[Perm, _Shading]]:
    """The patterns bisc returned, each as its classical pattern and shading."""
    return [
        (patt, shading)
        for shadings_of in patterns.values()
        for patt, shadings in shadings_of.items()
        for shading in shadings
    ]


class _PatternTree:
    """The patterns to look for in a permutation, those that begin alike together.

    A node is reached by the first entries of a classical pattern. Its child
    under rank adds an entry that is above exactly rank of them. Its ending is
    the set of the patterns that end there, and its not_shading has, for each
    box, the set of those that do not shade it. Box (x, y) has the number
    MeshPatt.rank gives it. The patterns that go on add at least fewest_to_come
    entries.
    """

    def __init__(self) -> None:
        self.children: Dict[int, "_PatternTree"] = {}
        self.ending = 0
        self.not_shading: List[int] = []
        self.fewest_to_come: float = inf

    @classmethod
    def of(cls, mesh_patterns: Iterable[Tuple[Perm, _Shading]]) -> "_PatternTree":
        """The tree of the patterns, whose numbers are their places in the order
        given, from 0."""
        tree = cls()
        for number, (patt, shading) in enumerate(mesh_patterns):
            tree.add(patt, shading, 1 << number)
        return tree

    def add(self, patt: Perm, shading: Collection[Sequence[int]], bit: int) -> None:
        """Add the mesh pattern of patt and shading, whose bit is given."""
        node = self
        for index, value in enumerate(patt):
            node.fewest_to_come = min(node.fewest_to_come, len(patt) - index)
            rank = bisect(sorted(patt[:index]), value)
            node = node.children.setdefault(rank, _PatternTree())
        # A box can be a list, as JSON gives it, and a list never equals a tuple
        shaded = set(map(tuple, shading))
        column_size = len(patt) + 1
        if not node.ending:
            node.not_shading = [0] * column_size**2
        for box in range(column_size**2):
            if divmod(box, column_size) not in shaded:
                node.not_shading[box] |= bit
        node.ending |= bit

    def patterns_in(self, perm: Perm, enough: int = 0) -> int:
        """Return the set of the tree's patterns that perm contains.

        The search ends at the first pattern found that is in the set enough.

        Examples:
            >>> tree = _PatternTree()
            >>> tree.add(Perm((0, 1)), set(), 1)
            >>> tree.add(Perm((0, 1)), {(1, 0)}, 2)
            >>> tree.add(Perm((1, 0)), set(), 4)
            >>> bin(tree.patterns_in(Perm((1, 0, 2))))
            '0b111'
            >>> bin(tree.patterns_in(Perm((1, 2, 0))))
            '0b111'
            >>> bin(tree.patterns_in(Perm((0, 1, 2)), enough=1))
            '0b11'
        """
        found = 0
        # Each node reached, with the indices of the entries of perm that lead
        # to it, and their values in increasing order
        reached: List[Tuple[_PatternTree, Tuple[int, ...], Tuple[int, ...]]]
        reached = [(self, (), ())]
        while reached:
            node, indices, values = reached.pop()
            wanted = node.ending & ~found
            if wanted:
                found |= node.patterns_at(perm, indices, values, wanted)
                if found & enough:
                    break
            if node.children:
                for index in range(indices[-1] + 1 if indices else 0, len(perm)):
                    rank = bisect(values, perm[index])
                    child = node.children.get(rank)
                    if child is not None:
                        with_value = values[:rank] + (perm[index],) + values[rank:]
                        reached.append((child, indices + (index,), with_value))
        return found

    def patterns_at(
        self, perm: Perm, indices: Tuple[int, ...], values: Tuple[int, ...], wanted: int
    ) -> int:
        """Return which of the wanted patterns occur in perm at indices.

        wanted is a set of patterns that end at this node, and values are the
        entries of perm at indices, in increasing order. Every other entry lies
        in a box, and the patterns that shade that box do not occur there.

        Examples:
            >>> tree = _PatternTree.of([(Perm((0,)), {(0, 0)}), (Perm((0,)), {(1, 1)})])
            >>> node = tree.children[0]
            >>> bin(node.patterns_at(Perm((0, 1)), (0,), (0,), wanted=0b11))
            '0b1'
            >>> bin(node.patterns_at(Perm((0, 1)), (1,), (1,), wanted=0b11))
            '0b10'
        """
        first_box = start = 0
        for end in (*indices, len(perm)):
            for value in perm[start:end]:
                wanted &= self.not_shading[first_box + bisect(values, value)]
                if not wanted:
                    return 0
            first_box += len(indices) + 1
            start = end + 1
        return wanted


def _entries_needed(perm: Perm, starts: List[List[_Start]]) -> Optional[int]:
    """Return how many of the first entries of perm hold one of the patterns.

    It is the least number that do, or None when perm contains no pattern.
    starts[k] lists the starts of patterns whose last entry is the k-th of perm,
    and starts[0] the tree itself, for no entries. The lists known for perm are
    given, and the search adds the next ones, as far as it gets. It ends early
    where each start needs more entries than are left.

    Examples:
        >>> tree = _PatternTree.of([(Perm((1, 0)), {(1, 0)})])
        >>> starts = [[(tree, (), ())]]
        >>> _entries_needed(Perm((0, 2, 1, 3)), starts)
        3
        >>> [[indices for _, indices, _ in found] for found in starts]
        [[()], [(0,)], [(1,)]]
    """
    ((tree, _, _),) = starts[0]
    if tree.ending and tree.patterns_at(perm, (), (), wanted=tree.ending):
        return 0
    for index in range(len(starts) - 1, len(perm)):
        value, entries_left = perm[index], len(perm) - index
        longer: List[_Start] = []
        can_go_on = False
        for node, indices, values in chain.from_iterable(starts):
            if node.fewest_to_come > entries_left:
                continue
            can_go_on = True
            rank = bisect(values, value)
            child = node.children.get(rank)
            if child is None:
                continue
            with_index = indices + (index,)
            with_value = values[:rank] + (value,) + values[rank:]
            if child.ending and child.patterns_at(
                perm, with_index, with_value, wanted=child.ending
            ):
                return index + 1
            if child.children:
                longer.append((child, with_index, with_value))
        if not can_go_on:
            break
        starts.append(longer)
    return None


def _lists(tree: _PatternTree, bad_perms: Iterable[Perm]) -> Set[int]:
    """Return the lists a basis must choose from, those of the bad permutations.

    A list of one pattern forces it into every basis, so the later permutations
    that contain a forced pattern need no list.

    Examples:
        >>> tree = _PatternTree()
        >>> tree.add(Perm((0, 1)), set(), 1)
        >>> tree.add(Perm((1, 0)), set(), 2)
        >>> _lists(tree, [Perm((0, 1)), Perm((0, 2, 1)), Perm((1, 0))])
        {1, 2}
    """
    lists: Set[int] = set()
    forced = 0
    for perm in bad_perms:
        contained = tree.patterns_in(perm, enough=forced)
        if contained & forced:
            continue
        if not contained:
            raise ValueError(f"{perm} contains none of the patterns")
        lists.add(contained)
        if contained.bit_count() == 1:
            forced |= contained
    return lists


def _members(pattern_set: int) -> Iterator[int]:
    """The numbers of the patterns in a set, in increasing order."""
    while pattern_set:
        lowest_bit = pattern_set & -pattern_set
        yield lowest_bit.bit_length() - 1
        pattern_set ^= lowest_bit


def _cost(pattern_set: int, costs: Sequence[int]) -> int:
    """The cost of a set of patterns: the sum of theirs."""
    return sum(costs[number] for number in _members(pattern_set))


def _cheapest_choice(
    lists: Iterable[int], costs: Sequence[int], limit: float = inf
) -> Optional[int]:
    """Return the cheapest set of patterns with at least one from every list.

    costs are the patterns' costs, each positive, the cheapest first. The answer
    is None when no choice costs less than limit.

    Each pattern of a shortest list is tried in turn, the one in most lists
    first, and the lists it is not in are solved in the same way. The patterns
    tried before are then left out, as every choice with one of them has been
    seen. A lower bound on the cost ends most branches at once.

    Examples:
        >>> _cheapest_choice([0b011, 0b110, 0b101], [1, 1, 1])
        3
        >>> _cheapest_choice([0b011, 0b110], [2, 3, 3])
        2
        >>> _cheapest_choice([0b011, 0b110], [2, 3, 3], limit=3) is None
        True
    """
    chosen = 0
    while True:
        left, forced = _reduced(lists, costs)
        chosen |= forced
        limit -= _cost(forced, costs)
        bound, unspent = _lower_bound(left, costs)
        if bound >= limit:
            return None
        # A choice with a pattern in it costs at least the bound and what is
        # unspent of the pattern's cost, so a pattern can be too dear. No list
        # is emptied: each has a pattern with nothing unspent
        too_dear = sum(
            1 << number for number, cost in unspent.items() if bound + cost >= limit
        )
        if not too_dear:
            break
        lists = [pattern_set & ~too_dear for pattern_set in left]
    if not left:
        return chosen
    lists_with = {
        number: sum(pattern_set >> number & 1 for pattern_set in left)
        for number in _members(left[0])
    }
    best = None
    tried = 0
    for number in sorted(lists_with, key=lambda number: (-lists_with[number], number)):
        # No list is emptied: one with tried patterns alone would be a part of
        # left[0], and _reduced leaves no list that holds another
        rest = [
            pattern_set & ~tried
            for pattern_set in left
            if not pattern_set >> number & 1
        ]
        found = _cheapest_choice(rest, costs, limit - costs[number])
        if found is not None:
            best = found | 1 << number
            limit = _cost(best, costs)
        tried |= 1 << number
    return None if best is None else best | chosen


def _reduced(lists: Iterable[int], costs: Sequence[int]) -> Tuple[List[int], int]:
    """Return what is left to choose from, shortest lists first, and the forced.

    Some cheapest choice is one from the lists returned, together with the
    patterns forced. A list that holds another is left out. A list of one
    pattern forces it, which settles every list it is in. A pattern is dropped
    when another, no dearer, is in all of its lists.

    Examples:
        >>> _reduced([0b0011, 0b0111, 0b1000], [1, 1, 1, 1])
        ([], 9)
        >>> _reduced([0b011, 0b110, 0b101], [1, 1, 1])
        ([3, 5, 6], 0)
    """
    chosen = 0
    while True:
        left = _minimal(lists)
        forced = sum(
            pattern_set for pattern_set in left if pattern_set.bit_count() == 1
        )
        if forced:
            chosen |= forced
            lists = [pattern_set for pattern_set in left if not pattern_set & forced]
            continue
        # A pattern -> the patterns that are in all of its lists, itself too
        in_all_lists_of: Dict[int, int] = {}
        for pattern_set in left:
            for number in _members(pattern_set):
                in_all_lists_of[number] = in_all_lists_of.get(number, -1) & pattern_set
        dropped = 0
        for number in sorted(in_all_lists_of, reverse=True):
            others = in_all_lists_of[number] & ~dropped & ~(1 << number)
            # The least number is the cheapest
            if others and costs[next(_members(others))] <= costs[number]:
                dropped |= 1 << number
        if not dropped:
            return left, chosen
        lists = [pattern_set & ~dropped for pattern_set in left]


def _minimal(lists: Iterable[int]) -> List[int]:
    """Return the lists that hold no other, the shortest first.

    Examples:
        >>> _minimal([0b111, 0b011, 0b100, 0b011])
        [4, 3]
    """
    minimal: List[int] = []
    # The number of a pattern -> the minimal lists found whose least it is
    with_least: Dict[int, List[int]] = {}
    least_ones = 0
    for pattern_set in sorted(set(lists), key=lambda bits: (bits.bit_count(), bits)):
        if not any(
            shorter & pattern_set == shorter
            for number in _members(pattern_set & least_ones)
            for shorter in with_least[number]
        ):
            minimal.append(pattern_set)
            least = next(_members(pattern_set))
            with_least.setdefault(least, []).append(pattern_set)
            least_ones |= 1 << least
    return minimal


def _lower_bound(
    lists: Iterable[int], costs: Sequence[int]
) -> Tuple[int, Dict[int, int]]:
    """Return a cost that no choice from the lists is below, and what is unspent.

    Each list in turn is given the least that is unspent of its patterns' costs,
    and all of its patterns spend that much. So a pattern gives the lists it is
    in at most its cost, and a choice, which has a pattern from every list,
    costs at least what all the lists are given.

    Examples:
        >>> _lower_bound([0b011, 0b110, 0b1000], [2, 3, 3, 4])
        (7, {0: 0, 1: 0, 2: 2, 3: 0})
    """
    unspent: Dict[int, int] = {}
    bound = 0
    for pattern_set in lists:
        members = list(_members(pattern_set))
        given = min(unspent.get(number, costs[number]) for number in members)
        bound += given
        for number in members:
            unspent[number] = unspent.get(number, costs[number]) - given
    return bound, unspent
