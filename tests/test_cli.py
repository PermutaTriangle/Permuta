import pytest

from permuta.cli import main


@pytest.fixture(name="permtools")
def permtools_fixture(monkeypatch, capsys):
    """A function that runs permtools and returns the lines it prints."""

    def run(*arguments):
        monkeypatch.setattr("sys.argv", ["permtools", *arguments])
        main()
        return capsys.readouterr().out.splitlines()

    return run


def test_strategies(permtools):
    assert permtools("strategies", "132_4321") == [
        "Enumeration strategies for the class Av(021,3210):",
        "- The insertion encoding of permutations: Corollary 10",
        "- On the effective and automatic enumeration of polynomial permutation "
        "classes: Theorem 1.3",
        "- The class contains only finitely many simple permutations",
    ]


def test_strategies_fast(permtools):
    heading = "Enumeration strategies for the class Av(1302,2031):"
    corollary = (
        "- Enumeration of Permutation Classes and Weighted Labelled Independent Sets: "
        "Corollary 4.6"
    )
    simples = "- The class contains only finitely many simple permutations"
    assert permtools("strategies", "2413_3142") == [heading, corollary, simples]
    assert permtools("strategies", "--fast", "2413_3142") == [heading, corollary]


def test_strategies_with_none_found(permtools):
    assert permtools("strategies", "12345") == [
        "No enumeration strategy found for the class Av(01234)"
    ]
