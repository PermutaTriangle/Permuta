from permuta import Perm
from permuta.bisc import PropertyBitmaps, bisc
from permuta.bisc.bisc_subfunctions import (
    maximal_mesh_pattern_of_occurrence,
    run_clean_up,
)


def test_maximal_mesh_pattern_of_occurrence():
    assert maximal_mesh_pattern_of_occurrence(Perm((0,)), (0,)) == set(
        [(0, 0), (0, 1), (1, 0), (1, 1)]
    )
    assert maximal_mesh_pattern_of_occurrence(Perm((0, 1)), (0,)) == set(
        [(0, 0), (0, 1), (1, 0)]
    )
    assert maximal_mesh_pattern_of_occurrence(Perm((0, 1)), (1,)) == set(
        [(0, 1), (1, 0), (1, 1)]
    )
    assert maximal_mesh_pattern_of_occurrence(Perm((1, 0)), (0,)) == set(
        [(0, 0), (0, 1), (1, 1)]
    )
    assert maximal_mesh_pattern_of_occurrence(Perm((1, 0)), (1,)) == set(
        [(0, 0), (1, 0), (1, 1)]
    )


def avoids_123_and_321(perm):
    return perm.avoids(Perm((0, 1, 2)), Perm((2, 1, 0)))


def two_shortest_patterns():
    """The patterns of Av(123, 321), whose shortest are two, of length 3, with
    its labels up to length 5."""
    labels = PropertyBitmaps(avoids_123_and_321)
    for length in range(6):
        labels.add_length(length)
    return bisc(avoids_123_and_321, 3, 5), labels


def test_run_clean_up_puts_no_limit_on_a_basis_by_default(capsys):
    SG, labels = two_shortest_patterns()
    bases, _ = run_clean_up(SG, labels.bad, 5)
    assert bases and all(len(basis) == 2 for basis in bases)
    capsys.readouterr()
    bases, _ = run_clean_up(SG, labels.bad, 5, limit_monitors=1)
    assert bases == []
    assert "You need to allow larger bases" in capsys.readouterr().out


def test_run_clean_up_reports_the_search_when_asked(capsys):
    SG, labels = two_shortest_patterns()
    capsys.readouterr()
    run_clean_up(SG, labels.bad, 5)
    quiet = capsys.readouterr().out
    run_clean_up(SG, labels.bad, 5, report=True)
    reported = capsys.readouterr().out
    run_clean_up(SG, labels.bad, 5, report=True, detailed_report=True)
    detailed = capsys.readouterr().out
    assert "Creating the sets to monitor" in reported
    assert "Creating the sets to monitor" not in quiet
    assert len(detailed) > len(reported)


def test_run_clean_up_starts_at_the_length_after_the_shortest_patterns():
    """The increasing permutations but 012: the bad 012, of the length after the
    shortest patterns', avoids 21, so the basis needs 012 too."""

    def members(perm):
        return perm.is_increasing() and len(perm) != 3

    labels = PropertyBitmaps(members)
    for length in range(6):
        labels.add_length(length)
    SG = bisc(members, 3, 5)
    bases, numbers = run_clean_up(SG, labels.bad, 5)
    assert bases
    first = sorted(numbers[number][0] for number in bases[0])
    assert first == [Perm((1, 0)), Perm((0, 1, 2))]
