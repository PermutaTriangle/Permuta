import random
from math import factorial

import pytest

from permuta import MeshPatt, Perm
from permuta.perm_sets import Av
from permuta.perm_sets.basis import Basis, MeshBasis


# binom will be added to math in 3.8 so when pypy is compatible with 3.8, replace:
def binom(n, k):
    return factorial(n) // (factorial(n - k) * factorial(k))


def catalan(n):
    return binom(2 * n, n) // (n + 1)


test_classes = [
    ([[0, 1]], [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]),
    ([[1, 0]], [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]),
    ([[0, 1, 2]], [catalan(i) for i in range(8)]),
    ([[0, 2, 1]], [catalan(i) for i in range(8)]),
    ([[1, 0, 2]], [catalan(i) for i in range(8)]),
    ([[1, 2, 0]], [catalan(i) for i in range(8)]),
    ([[2, 0, 1]], [catalan(i) for i in range(8)]),
    ([[2, 1, 0]], [catalan(i) for i in range(8)]),
    ([[0, 2, 1, 3]], [1, 1, 2, 6, 23, 103, 513, 2762]),
    ([[0, 2, 3, 1]], [1, 1, 2, 6, 23, 103, 512, 2740, 15485]),
    ([[0, 3, 2, 1]], [1, 1, 2, 6, 23, 103, 513, 2761, 15767]),
    ([[1, 0, 2], [2, 1, 0]], [1, 1, 2, 4, 7, 11, 16, 22]),
    ([[0, 2, 1], [3, 2, 1, 0]], [1, 1, 2, 5, 13, 31, 66, 127]),
    ([[2, 1, 0], [1, 2, 3, 0]], [1, 1, 2, 5, 13, 34, 89, 233]),
    ([[3, 2, 1, 0], [3, 2, 0, 1]], [1, 1, 2, 6, 22, 90, 394, 1806]),
    ([[2, 3, 0, 1], [1, 3, 0, 2]], [1, 1, 2, 6, 22, 90, 395, 1823]),
    (
        [[3, 1, 2, 0], [2, 4, 0, 3, 1], [3, 1, 4, 0, 2], [2, 4, 0, 5, 1, 3]],
        [1, 1, 2, 6, 23, 101, 477, 2343, 11762],
    ),
    ([[0, 2, 1], [2, 1, 3, 4, 0]], [1, 1, 2, 5, 14, 41, 122, 365, 1094]),
]


@pytest.mark.parametrize("patts,enum", test_classes)
def test_avoiding_enumeration(patts, enum):
    patts = [Perm(patt) for patt in patts]
    basis = Basis(*patts)
    for n, cnt in enumerate(enum):
        # print(n, cnt)
        inst = Av(basis).of_length(n)
        gen = list(inst)
        # assert len(gen) == cnt
        assert len(gen) == len(set(gen))
        for perm in gen:
            assert perm.avoids(*patts)

    mx = len(enum) - 1
    cnt = [0 for _ in range(mx + 1)]
    for perm in Av(basis).up_to_length(mx):
        assert perm.avoids(*patts)
        cnt[len(perm)] += 1

    assert enum == cnt


def test_avoiding_generic_mesh_patterns():
    p = Perm((2, 0, 1))
    shading = ((2, 0), (2, 1), (2, 2), (2, 3))
    mps = [MeshPatt(p, shading)]
    meshbasis = MeshBasis(*mps)
    avoiding_generic_basis = Av(meshbasis)
    enum = [1, 1, 2, 5, 15, 52, 203, 877]  # Bell numbers

    for n, cnt in enumerate(enum):
        inst = avoiding_generic_basis.of_length(n)
        gen = list(inst)
        assert len(gen) == cnt
        assert len(gen) == len(set(gen))
        for perm in gen:
            assert perm.avoids(*mps)
            assert perm in avoiding_generic_basis

    mx = len(enum) - 1
    cnt = [0 for _ in range(mx + 1)]
    for perm in Av(meshbasis).up_to_length(mx):
        assert perm.avoids(*mps)
        cnt[len(perm)] += 1

    assert enum == cnt


def test_avoiding_generic_finite_class():
    ts = [
        ([[0]], [1, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        ([[0, 1], [3, 2, 1, 0]], [1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0]),
        ([[0, 1, 2], [3, 2, 1, 0]], [1, 1, 2, 5, 13, 25, 25, 0, 0, 0, 0, 0]),
    ]

    for patts, enum in ts:
        patts = [Perm(patt) for patt in patts]
        basis = Basis(*patts)
        for n, cnt in enumerate(enum):
            inst = Av(basis).of_length(n)
            gen = list(inst)
            assert len(gen) == cnt
            assert len(gen) == len(set(gen))
            for perm in gen:
                assert perm.avoids(*patts)

        mx = len(enum) - 1
        cnt = [0 for _ in range(mx + 1)]
        for perm in Av(basis).up_to_length(mx):
            assert perm.avoids(*patts)
            cnt[len(perm)] += 1

        assert enum == cnt


def test_is_subclass():
    av1 = Av.from_iterable((Perm((0,)),))
    av12_21 = Av.from_iterable((Perm((0, 1)), Perm((1, 0))))
    av123 = Av.from_iterable((Perm((0, 1, 2)),))
    av1234 = Av.from_iterable((Perm((0, 1, 2, 3)),))
    assert av1.is_subclass(av123)
    assert not av123.is_subclass(av1)
    assert av123.is_subclass(av1234)
    assert not av1234.is_subclass(av12_21)
    assert av12_21.is_subclass(av1234)
    assert av123.is_subclass(av123)
    av1324_1423_12345 = Av.from_iterable(
        (Perm((0, 2, 1, 3)), Perm((0, 3, 1, 2)), Perm((0, 1, 2, 3, 4, 5)))
    )
    av1324_1234 = Av.from_iterable((Perm((0, 2, 1, 3)), Perm((0, 1, 2, 3))))
    av1234_132 = Av.from_iterable((Perm((0, 1, 2, 3)), Perm((0, 2, 1))))
    assert av123.is_subclass(av1324_1423_12345)
    assert not av1324_1234.is_subclass(av1324_1423_12345)
    assert av1234_132.is_subclass(av1324_1423_12345)


def test_is_subclass_against_brute_force():
    seeded_random = random.Random(11)
    by_length = [list(Perm.of_length(length)) for length in range(3, 6)]

    def random_class():
        patts = [
            seeded_random.choice(seeded_random.choice(by_length))
            for _ in range(seeded_random.randint(1, 4))
        ]
        return Av(patts)

    answers = []
    for _ in range(300):
        first, second = random_class(), random_class()
        expected = all(perm.avoids(*second.basis) for perm in first.up_to_length(6))
        assert first.is_subclass(second) == expected
        answers.append(expected)
    assert any(answers) and not all(answers)


def test_is_subclass_generates_no_permutations():
    Av.clear_cache()
    av1234 = Av.from_iterable((Perm((0, 1, 2, 3)),))
    increasing, decreasing = Perm(range(8)), Perm(range(7, -1, -1))
    for pattern, expected in ((increasing, True), (decreasing, False)):
        assert av1234.is_subclass(Av([pattern])) == expected
        assert av1234.is_subclass(Av([MeshPatt(pattern, [(0, 0)])])) == expected
    # The class holds its level of length 0 alone, as when it was made
    assert len(av1234.cache) == 1


def test_is_subclass_of_a_mesh_class():
    av12 = Av.from_iterable((Perm((0, 1)),))
    # Av(12) holds 21, which contains the mesh pattern 21 with no box shaded
    assert not av12.is_subclass(Av(MeshBasis(Perm((1, 0)))))
    assert av12.is_subclass(Av(MeshBasis(Perm((0, 1)))))
    # Of these two, 21 is in Av(12), though 12 is not
    assert not av12.is_subclass(Av(MeshBasis(Perm((0, 1)), Perm((1, 0)))))
    shaded_132 = MeshPatt(Perm((0, 2, 1)), [(0, 0)])
    assert Av.from_iterable((Perm((0, 2, 1)),)).is_subclass(Av([shaded_132]))
    # 132 avoids 123, and contains each mesh pattern made from it
    assert not Av.from_iterable((Perm((0, 1, 2)),)).is_subclass(Av([shaded_132]))
    lonely_point = MeshPatt(Perm((0,)), [(0, 0), (0, 1), (1, 0), (1, 1)])
    assert Av.from_iterable((Perm((0,)),)).is_subclass(Av([lonely_point]))
    assert not Av.from_iterable((Perm((0, 1)),)).is_subclass(Av([lonely_point]))
    # The empty permutation is in every classical class, and contains the empty
    # pattern, shaded or not
    for empty_pattern in (MeshPatt(), MeshPatt(Perm(()), [(0, 0)])):
        assert not av12.is_subclass(Av([empty_pattern]))


def test_is_subclass_of_a_mesh_class_against_brute_force():
    seeded_random = random.Random(10)
    classical = [perm for length in range(1, 5) for perm in Perm.of_length(length)]
    short = [perm for length in range(1, 4) for perm in Perm.of_length(length)]
    answers = []
    for _ in range(300):
        basis = seeded_random.sample(classical, seeded_random.randint(1, 2))
        mesh_basis = []
        for _ in range(seeded_random.randint(1, 2)):
            pattern = seeded_random.choice(short)
            shading = [
                (x, y)
                for x in range(len(pattern) + 1)
                for y in range(len(pattern) + 1)
                if seeded_random.random() < 0.4
            ]
            mesh_basis.append(MeshPatt(pattern, shading))
        av_classical = Av(basis)
        expected = all(
            perm.avoids(*mesh_basis) for perm in av_classical.up_to_length(6)
        )
        assert av_classical.is_subclass(Av(mesh_basis)) == expected
        answers.append(expected)
    assert any(answers) and not all(answers)


def test_is_subclass_raises_for_a_mesh_class():
    lonely_point = MeshPatt(Perm((0,)), [(0, 0), (0, 1), (1, 0), (1, 1)])
    av_lonely_point = Av([lonely_point])
    # The class holds 12 but not its pattern 1, the basis of Av(1), so it is not
    # a subclass of Av(1), though no pattern of that basis is in it
    assert Perm((0, 1)) in av_lonely_point
    assert Perm((0,)) not in av_lonely_point
    for other in (Av.from_iterable((Perm((0,)),)), av_lonely_point):
        with pytest.raises(NotImplementedError):
            av_lonely_point.is_subclass(other)


def test_is_subclass_raises_with_its_message_for_any_mesh_basis():
    lonely_point = MeshPatt(Perm((0,)), [(0, 0), (0, 1), (1, 0), (1, 1)])
    # A MeshBasis with no box shaded is refused too, though its class is classical
    for mesh_class in (Av([lonely_point]), Av(MeshBasis(Perm((0, 1))))):
        for other in (Av.from_iterable((Perm((0, 1, 2)),)), mesh_class):
            with pytest.raises(NotImplementedError, match="Only supported for Basis!"):
                mesh_class.is_subclass(other)


def test_av_of_length():
    assert [
        sum(1 for _ in Av(Basis(Perm((0, 2, 1)))).of_length(i)) for i in range(8)
    ] == [1, 1, 2, 5, 14, 42, 132, 429]


def test_av_perm():
    p = Perm((0, 1))
    av = Av([p])
    for length in range(10):
        assert len(set(av.of_length(length))) == 1


def test_av_meshpatt():
    p = Perm((2, 0, 1))
    shading = ((2, 0), (2, 1), (2, 2), (2, 3))
    mp = MeshPatt(p, shading)
    av = Av([mp])
    enum = [1, 1, 2, 5, 15, 52, 203, 877]  # Bell numbers

    for n, cnt in enumerate(enum):
        inst = av.of_length(n)
        gen = list(inst)
        assert len(gen) == cnt


def test_a_mesh_class_whose_basis_holds_an_empty_pattern():
    """The empty permutation contains each empty pattern, shaded or not, and the
    shaded one is in no other permutation."""
    shaded_empty = MeshPatt(Perm(()), [(0, 0)])
    assert Av([shaded_empty]).enumeration(4) == [0, 1, 2, 6, 24]
    assert Av([shaded_empty, Perm((0, 1))]).enumeration(4) == [0, 1, 1, 1, 1]
    assert Av(MeshBasis(MeshPatt())).enumeration(4) == [0, 0, 0, 0, 0]
    assert Perm(()) not in Av([shaded_empty])
    assert Perm(()) in Av([Perm((0, 1))])
    lonely_point = MeshPatt(Perm((0,)), [(0, 0), (0, 1), (1, 0), (1, 1)])
    for basis in (
        [shaded_empty, lonely_point],
        [shaded_empty, MeshPatt(Perm((0, 1)), [(1, 1)]), Perm((2, 1, 0))],
        [MeshPatt(), Perm((0, 1))],
    ):
        perm_class = Av(basis)
        for length in range(6):
            assert list(perm_class.of_length(length)) == [
                perm for perm in Perm.of_length(length) if perm.avoids(*basis)
            ]


def test_enumeration():
    assert (
        Av.from_string("132").enumeration(8)
        == Av(Basis(Perm((0, 2, 1)))).enumeration(8)
        == [1, 1, 2, 5, 14, 42, 132, 429, 1430]
    )
    assert (
        Av.from_string("Av(123,231)").enumeration(8)
        == Av(Basis(Perm((0, 1, 2)), Perm((1, 2, 0)))).enumeration(8)
        == [1, 1, 2, 4, 7, 11, 16, 22, 29]
    )
    assert Av(
        (Perm((0, 1, 2)), MeshPatt(Perm((2, 0, 1)), [(0, 1), (1, 1), (2, 1), (3, 1)]))
    ).enumeration(7) == [1, 1, 2, 4, 8, 16, 32, 64]
    assert (
        Av.from_string("0123_2013_1023").enumeration(8)
        == Av(
            Basis(Perm((0, 1, 2, 3)), Perm((2, 0, 1, 3)), Perm((1, 0, 2, 3)))
        ).enumeration(8)
        == [1, 1, 2, 6, 21, 79, 309, 1237, 5026]
    )
    assert (
        Av.from_string("1243 1342 3241 3241").enumeration(8)
        == Av(
            Basis(
                Perm((0, 1, 3, 2)),
                Perm((0, 2, 3, 1)),
                Perm((2, 1, 3, 0)),
                Perm((2, 1, 3, 0)),
            )
        ).enumeration(8)
        == [1, 1, 2, 6, 21, 75, 262, 891, 2964]
    )
    assert (
        Av.from_string("Av(1342, 3124, 1432, 4312)").enumeration(8)
        == Av(
            Basis(
                Perm((0, 2, 3, 1)),
                Perm((2, 0, 1, 3)),
                Perm((0, 3, 2, 1)),
                Perm((3, 2, 0, 1)),
            )
        ).enumeration(8)
        == [1, 1, 2, 6, 20, 61, 169, 442, 1120]
    )


@pytest.mark.timeout(20, method="thread")
def test_generators():
    assert list(Av(Basis(Perm((0, 1)), Perm((1, 0)))).first(500)) == [
        Perm(),
        Perm((0,)),
    ]
    assert sorted(Av(Basis(Perm((0, 2, 1)), Perm((1, 2, 0)))).of_length(3)) == sorted(
        set(Perm.of_length(3)) - {Perm((0, 2, 1)), Perm((1, 2, 0))}
    )
    assert sorted(
        Av(Basis(Perm((0, 2, 1)), Perm((1, 2, 0)))).up_to_length(3)
    ) == sorted(set(Perm.up_to_length(3)) - {Perm((0, 2, 1)), Perm((1, 2, 0))})


LONELY_POINT = MeshPatt(Perm((0,)), [(0, 0), (0, 1), (1, 0), (1, 1)])


def test_first_goes_on_past_an_empty_length_of_a_mesh_class():
    """The pattern 1 with every box shaded is in the permutation 1 alone."""
    perm_class = Av([LONELY_POINT])
    assert [perm_class.count(length) for length in range(4)] == [1, 0, 2, 6]
    assert list(perm_class.first(9)) == [
        Perm(()),
        *Perm.of_length(2),
        *Perm.of_length(3),
    ]


def test_first_stops_where_the_unshaded_patterns_leave_no_permutation():
    """It gives all of a mesh class that unshaded patterns keep finite."""
    # Av(123, 321) has none of length 5; the lonely point takes out 1 alone
    perm_class = Av([LONELY_POINT, Perm((0, 1, 2)), Perm((2, 1, 0))])
    assert [perm_class.count(length) for length in range(6)] == [1, 0, 2, 4, 4, 0]
    assert list(perm_class.first(100)) == [
        perm for length in range(5) for perm in perm_class.of_length(length)
    ]
    assert list(Av([LONELY_POINT, Perm((0, 1)), Perm((1, 0))]).first(5)) == [Perm(())]
    # Every permutation contains the unshaded empty pattern, so the class ends
    # at once, without building Av(Basis(Perm())), which would raise
    assert Av(MeshBasis(MeshPatt()))._is_empty_from(1)


@pytest.mark.timeout(20, method="thread")
def test_first_stops_at_the_end_of_a_finite_classical_class():
    """A classical class with no permutation of one length has none longer."""
    perm_class = Av([Perm((0, 1, 2)), Perm((2, 1, 0))])
    perms = list(perm_class.first(10**6))
    assert len(perms) == 12
    assert perms == list(perm_class.up_to_length(4))


def test_is_empty_from_is_false_at_a_length_with_a_permutation():
    """_all asks _is_empty_from only at a length with no permutation, so its first
    check is tested here: Av(12, 21) has the permutation 1 of length 1."""
    assert not Av([Perm((0, 1)), Perm((1, 0))])._is_empty_from(1)
    assert not Av([LONELY_POINT])._is_empty_from(2)


def test_instance_variable_cache():
    Av.clear_cache()
    basis = Basis(Perm((0, 1)))
    av = Av(basis)
    assert basis in Av._CLASS_CACHE
    list(av.of_length(5))
    assert len(av.cache) == 6
    assert len(Av(Basis(Perm((0, 1)))).cache) == 6
    av2 = Av(Basis(Perm((0, 1))))
    assert len(av2.cache) == 6
    list(av2.of_length(10))
    assert len(av.cache) == 11
    assert len(av2.cache) == 11
    assert len(Av.from_string("12").cache) == 11
    assert len(Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))).cache) == 1
    list(Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))).of_length(5))
    assert len(Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))).cache) == 6
    assert (
        len(Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)), Perm((1, 2, 0, 3)))).cache) == 6
    )
    assert len(Av(Basis(Perm((1, 2, 0)), Perm((2, 0, 1)))).cache) == 6
    for p in Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)), Perm((1, 2, 0, 3)))).of_length(
        10
    ):
        pass
    assert len(Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))).cache) == 11
    Av.clear_cache()


def test_class_variable_cache():
    Av.clear_cache()
    assert len(Av._CLASS_CACHE) == 0
    assert Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))) is Av(
        Basis(Perm((2, 0, 1)), Perm((1, 2, 0)))
    )
    av = Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0))))
    assert av is Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0))))
    assert av is Av(Basis(Perm((2, 0, 1)), Perm((1, 2, 0)), Perm((1, 2, 0, 3))))
    assert len(Av._CLASS_CACHE) == 1
    av2 = Av(Basis(Perm((0, 1, 3, 2)), Perm((0, 2, 1))))
    assert len(Av._CLASS_CACHE) == 2
    assert av is not av2
    assert av2 is Av(Basis(Perm((0, 2, 1))))
    assert Av.from_string("132") is av2
    assert Basis(Perm((0, 2, 1))) in Av._CLASS_CACHE
    assert (
        Av._CLASS_CACHE[Basis(Perm((0, 2, 1)))]
        is Av._CLASS_CACHE[Basis(Perm((0, 1, 3, 2)), Perm((0, 2, 1)))]
    )
    assert Av((Perm((2, 0, 1)),)) is Av(Basis(Perm((2, 0, 1))))
    Av.clear_cache()
    assert len(Av._CLASS_CACHE) == 0


def test_valid_error_in_construction():
    with pytest.raises(ValueError):
        Av(Basis())
    with pytest.raises(ValueError):
        Av(Basis(Perm()))


def test_invalid_ops_with_mesh_patt():
    with pytest.raises(NotImplementedError):
        Av(MeshBasis(Perm((0, 1)))).is_finite()
    with pytest.raises(NotImplementedError):
        Av(MeshBasis(Perm((0, 1)))).is_insertion_encodable()
    with pytest.raises(NotImplementedError):
        Av(MeshBasis(Perm((0, 1)))).is_polynomial()


# Tests for right_juxtaposition


def test_right_juxtaposition_basic():
    """Test Av(21) | Av(12) = Av(213, 312)."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_12 = Av(Basis(Perm((0, 1))))
    result = av_21.right_juxtaposition(av_12)
    expected_basis = {Perm((1, 0, 2)), Perm((2, 0, 1))}
    assert set(result.basis) == expected_basis


def test_right_juxtaposition_same_class():
    """Test Av(21) | Av(21) gives expected basis."""
    av_21 = Av(Basis(Perm((1, 0))))
    result = av_21.right_juxtaposition(av_21)
    # Basis should be {321, 2143, 2431} = {(2,1,0), (1,0,3,2), (1,3,2,0)}
    expected_basis = {Perm((2, 1, 0)), Perm((1, 0, 3, 2)), Perm((2, 0, 3, 1))}
    assert set(result.basis) == expected_basis


def test_right_juxtaposition_enumeration():
    """Test that juxtaposition class has correct enumeration."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_12 = Av(Basis(Perm((0, 1))))
    result = av_21.right_juxtaposition(av_12)
    # [Av(21)|Av(12)] = permutations that can be split into decreasing|increasing
    # Enumeration: 1, 1, 2, 4, 8, 16, 32 (powers of 2 starting at n=2)
    assert result.enumeration(6) == [1, 1, 2, 4, 8, 16, 32]


def test_right_juxtaposition_multiple_basis_elements():
    """Test juxtaposition with multiple basis elements."""
    # Only contains empty and singleton permutations
    av_21_12 = Av(Basis(Perm((1, 0)), Perm((0, 1))))
    av_132 = Av(Basis(Perm((0, 2, 1))))
    result = av_21_12.right_juxtaposition(av_132)
    # The result should be a valid Av object with a minimized basis
    assert isinstance(result.basis, Basis)
    assert len(result.basis) > 0


def test_right_juxtaposition_longer_patterns():
    """Test juxtaposition with longer patterns."""
    av_132 = Av(Basis(Perm((0, 2, 1))))
    av_231 = Av(Basis(Perm((1, 2, 0))))
    result = av_132.right_juxtaposition(av_231)
    # Verify result is valid and has expected structure
    assert isinstance(result.basis, Basis)
    # All basis elements should have length between 3 and 6 (|b1|+|b2|-1 to |b1|+|b2|)
    for perm in result.basis:
        assert 5 <= len(perm) <= 6


def test_right_juxtaposition_mesh_basis_raises():
    """Test that juxtaposition with MeshBasis raises NotImplementedError."""
    av_classical = Av(Basis(Perm((1, 0))))
    av_mesh = Av(MeshBasis(Perm((0, 1))))
    with pytest.raises(NotImplementedError):
        av_classical.right_juxtaposition(av_mesh)
    with pytest.raises(NotImplementedError):
        av_mesh.right_juxtaposition(av_classical)


def test_right_juxtaposition_containment():
    """Test that permutations in the juxtaposition class can be split correctly."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_12 = Av(Basis(Perm((0, 1))))
    result = av_21.right_juxtaposition(av_12)

    # Check some permutations that should be in the class
    # 21 can be split as (2)|(1) where (2) is decreasing and (1) is increasing
    assert Perm((1, 0)) in result
    # 12 can be split as ()|(12) where () is trivially decreasing and (12) is increasing
    assert Perm((0, 1)) in result
    # 1 is trivially in the class
    assert Perm((0,)) in result

    # Check some permutations that should NOT be in the class
    # 213 = (1,0,2) is a basis element, so not in the class
    assert Perm((1, 0, 2)) not in result
    # 312 = (2,0,1) is a basis element, so not in the class
    assert Perm((2, 0, 1)) not in result


# Tests for above_juxtaposition


def test_above_juxtaposition_basic():
    """Test basic above juxtaposition with Av(21) below and Av(12) above."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_12 = Av(Basis(Perm((0, 1))))
    result = av_21.above_juxtaposition(av_12)
    # Result should be valid Av with Basis
    assert isinstance(result.basis, Basis)
    assert len(result.basis) > 0


def test_above_juxtaposition_inverse_relationship():
    """Test that above_juxtaposition relates to right_juxtaposition via inverses."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_132 = Av(Basis(Perm((0, 2, 1))))

    # Compute above juxtaposition directly
    above_result = av_21.above_juxtaposition(av_132)

    # Compute via inverses manually
    av_21_inv = Av(Basis(*[p.inverse() for p in av_21.basis]))
    av_132_inv = Av(Basis(*[p.inverse() for p in av_132.basis]))
    right_result = av_21_inv.right_juxtaposition(av_132_inv)
    manual_result = Av(Basis(*[p.inverse() for p in right_result.basis]))

    # The bases should be equivalent
    assert set(above_result.basis) == set(manual_result.basis)


def test_above_juxtaposition_enumeration():
    """Test that above juxtaposition class has expected enumeration."""
    av_21 = Av(Basis(Perm((1, 0))))
    av_12 = Av(Basis(Perm((0, 1))))
    result = av_21.above_juxtaposition(av_12)
    # Permutations that can be split by value: lower values decreasing, upper increasing
    # This should give 2^(n-1) for n >= 1
    assert result.enumeration(6) == [1, 1, 2, 4, 8, 16, 32]


def test_above_juxtaposition_same_class():
    """Test above juxtaposition with the same class."""
    av_21 = Av(Basis(Perm((1, 0))))
    result = av_21.above_juxtaposition(av_21)
    # Should be valid and have a non-empty basis
    assert isinstance(result.basis, Basis)
    assert len(result.basis) > 0


def test_above_juxtaposition_longer_patterns():
    """Test above juxtaposition with longer patterns."""
    av_132 = Av(Basis(Perm((0, 2, 1))))
    av_231 = Av(Basis(Perm((1, 2, 0))))
    result = av_132.above_juxtaposition(av_231)
    # Verify result is valid
    assert isinstance(result.basis, Basis)
    # All basis elements should have length between 5 and 6
    for perm in result.basis:
        assert 5 <= len(perm) <= 6


def test_above_juxtaposition_mesh_basis_raises():
    """Test that above_juxtaposition with MeshBasis raises NotImplementedError."""
    av_classical = Av(Basis(Perm((1, 0))))
    av_mesh = Av(MeshBasis(Perm((0, 1))))
    with pytest.raises(NotImplementedError):
        av_classical.above_juxtaposition(av_mesh)
    with pytest.raises(NotImplementedError):
        av_mesh.above_juxtaposition(av_classical)


def test_a_basis_given_as_a_one_shot_iterable_is_read_once():
    """Av takes an iterator or a generator of patterns as it takes a list."""
    patterns = [MeshPatt(Perm((0, 1)), [(1, 1)]), Perm((0, 1, 2))]
    assert Av(iter(patterns)).basis == Av(patterns).basis
    assert Av.from_iterable(iter(patterns)).basis == Av(patterns).basis
    classical = [Perm((0, 2, 1)), Perm((1, 0))]
    assert Av(perm for perm in classical).basis == Av(classical).basis
