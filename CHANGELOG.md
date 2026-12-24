# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](http://semver.org/spec/v2.0.0.html).

## Unreleased

### Added
- `PropertyBitmaps` in `permuta.bisc`: a property's values on the permutations,
  made from a property, given as bitmaps, or both. Each length is kept as a bitmap
  (lexicographic order) or, when fewer than one permutation in 64 is good, as the
  sorted indices of the good ones, whichever is smaller (in a list past length
  20, where an index can need more than 8 bytes). `auto_bisc` and `bisc`
  accept it as input, and label the lengths it lacks with its property.
- `lives_at` in `auto_bisc`, `bisc` and `run_clean_up`, for a set that lives only
  at some lengths, such as the lengths 2n: a function of the length, true at the
  set's lengths, with the set as a property or a `PropertyBitmaps`. At the other
  lengths a permutation is neither in the set nor out of it: the property is not
  asked there, their labels are not read, and the clean-up's bases need not keep
  out any of their permutations. When a basis fails, the permutations it is
  found with, or learned from, grow to the set's next length, and each basis is
  checked up to the set's next length past the permutations it is found with, at
  least. A `lives_at` that is not a function raises a `TypeError`, and one given
  with a list, a tuple of dictionaries, a stored set's name or a Mapping a
  `ValueError`, as does a set with no length within 64 past those permutations.
- Required CI coverage for stable PyPy 3.12 alongside PyPy 3.11.

### Changed
- Minimum Python version is now 3.11; CPython and PyPy 3.10 are no longer supported.
- Python 3.15 is primary for linting, packaging, and cross-platform tests, with
  CPython 3.11 through 3.14 compatibility coverage.
- Modernized GitHub Actions, dependency caching, and Black configuration.
- `bisc` and `auto_bisc` turn every input into a `PropertyBitmaps` and read the
  good and the bad permutations through its views, in lexicographic order, for
  the same results in far less memory at longer lengths: the permutations of
  length 10 take 454 KB as a bitmap, and 0.9 to 1.8 GB as lists of `Perm` objects,
  depending on the Python, and a length with few good permutations takes 8 bytes
  for each of them, to length 20.
- A permutation listed twice in the input of `bisc` or `auto_bisc` counts once.
  Before, duplicates could make `bisc` take a length as complete when it was not.
- `auto_bisc` raises a `ValueError` when the good and the bad permutations of a
  length, from a tuple of dictionaries or a stored set, overlap or are not
  together all of that length's permutations.
- `bisc` and `auto_bisc` raise a `ValueError` for a permutation given under the
  key of another length, and for a `Perm` given whose values are not those of a
  permutation of its length, such as one written from 1.
- `bisc` accepts any mapping of lengths to permutations, not only a `dict`.
- `auto_bisc` chooses its basis with a direct search for a smallest one, no longer by
  calling `run_clean_up` with one more pattern at a time, and is much faster where the
  basis has many patterns. The basis is as small as before, but it can be another one
  of that size: it has the shortest patterns, and of such bases the fewest shaded
  boxes. The lines it prints about the search are new.
- `auto_bisc` leaves out the patterns that a longer permutation of the set contains,
  as far as its checks reach. Such a pattern made the basis a bad one, and `auto_bisc`
  learned again. Now it chooses its basis among the others, and learns again when they
  do not keep out every permutation outside the set. So it can end sooner, though with
  more patterns in the basis than if it had learned again. It prints how many it leaves
  out.
- `patterns_suffice_for_bad` and `patterns_suffice_for_good` look for all the patterns
  at once, and what the first entries of a permutation show is kept for the next one
  that begins with them. So they are much faster, most of all with many patterns, and
  so is `auto_bisc`, which spent most of its time in them. What they return and print
  is as before. They now take boxes given as lists too, as JSON gives them.

### Fixed
- Supply the dependencies of PyPy's bundled cffi and HPy packages in tox.
- Fixed bug in `Perm.rtlmax_ltrmin_decomposition` and fixed associated tests.

## 2.3.1 - 2025-06-13 
### Changed
 - Migrated from setup.py to modern pyproject.toml packaging with hatchling backend
 - Updated minimum Python requirement to 3.10+ (removed support for 3.7-3.9)
 - Updated GitHub Actions workflows to use modern build tools
 - Removed legacy packaging files (setup.py, MANIFEST.in)

## 2.3.0 - 2024-04-03
### Changed
 - Updated dependency on automata-lib to version 7.0.1
 - Perm.avoids/contains will raise a TypeError if input is not an iterable of Patt

### Added
 - Now testing on Python 3.11
 - 'simple' to the permtool command for checking if finitely many simples in a class

### Fixed
 - bug in autobisc during setup

## 2.2.0 - 2021-10-21
### Added
 - Bijection class for known bijection.
 - An implementation of the Simion and Schmidt bijection.
 - Enumeration strategy to check whether a class has finitely many simple permutations

### Changed
 - Perm.to_standard now uses an lru cache

## 2.1.0 - 2021-06-14
### Added
 - Statistic: bounce of a permutation.
 - Statistic: maximum drop size.
 - Statistic: number of primes in the column sums.
 - Statistic: holeyness of a permutation.
 - Algorithm: `pop stack sort`.
 - Statistic: count stack sorts.
 - Statistic: count pop stack sorts.
 - Statistic: Pinnacle set and number of pinnacles.

### Changed
  - Functions for ascents and descents now take an optional argument to specify what step size to calculate.
  - Moved sorting functions from `permuta/bisc/perm_properties.py` to `permuta/patterns/perm.py`.
  - If you pass an iterable (that is not a perm) to a contains method, then it will now raise an error. 
  These should be passed with the splat '*'. 

## 2.0.3 - 2021-04-28
### Added
 - using Github Actions for testing and deployment
 - `containment_to_tikz` method in `Perm` that returns an iterator of tikz pictures
   displaying occurrences of classical patterns in self.
 - `permuta.permutils.PermutationStatistic` to check statistic distribution in
   classes and preservation and transformation in bijections.

### Deprecated
 - Python 3.6 is no longer supported

## 2.0.2 - 2020-08-06
### Fixed
  - Include the type hints in the pypi release.

## 2.0.1 - 2020-07-23
### Fixed
  - Typing for `apply` in `Perm` fixed. It is now of the same base type as argument.

## 2.0.0 - 2020-07-20
### Added
  - Two new tools added to permtools. A command to check if a class has a regular
    insertion encoding, and a command to compute the lexicographically minimal
    basis.
  - Typing
  - pylint
  - `clear_cache` method in `Perm` and `Av`
  - `up_to_length`, `of_length`, `first` iterators in Perm and Av
  - `to_svg` for all patterns
  - `show` method for all patterns (opens browser tab)
  - Functions returning list (or other data structures) made into generators when possible
  - `BivincularPatt`, `VincularPatt`, `CovincularPatt` patterns,
  - `dihedral_group` generator added to `permutils`
  - `from_string` method to `Basis` and `Av`. It accepts both 0 and 1 based perms
    seperated by anything
  - Check if polynomial added to `cli`, which can be used with the `poly` command

### Fixed
  - Bisc's resource files now included with pypi package

### Changed
  - Type and condition checking and Exception throwing changed to assertions
  - `Basis` moved to `permset` module
  - `gen_meshpatt` moved to meshpatt as `of_length` generator
  - Client now uses `Basis.from_string` to parse basis

### Removed
  - Permsets and their interfaces
  - Unused algorithms and utils
  - Symmetric interfaces
  - All rotate function other than `rotate`
  - `descriptors` module
  - sympy dependency

## 1.5.0 - 2020-06-23
## Added
- A quick command line interface to compute the enumeration of a permutation class.
- `Perm.skew_decomposition` and `Perm.sum_decomposition` methods.

## 1.4.2 - 2020-06-17
### Fixed
- Make `permuta.bisc.permsets` a proper package.

## 1.4.1 - 2020-06-12
### Removed
- The unused `permuta.misc.misc` module

### Fixed
- Installation on windows

## 1.4.0 - 2020-05-11
### Added
- The BiSC algorithm that can tell you what mesh patterns are avoided by a set
  of permutations.

### Changed
- Updated `__str__` method of `Av` and `MeshPatt`.
- Introduce a more efficient algorithm to build permutation in a permutation
  class.

### Fixed
- `Av([])` returns `PermSetAll()`

### Removed
- Support for Python 3.5 and earlier

## [1.3.0] - 2019-12-16
### Added
- `MeshPatt`s are now comparable (i.e. a mesh patt is always less then,
  equal to or greater than another mesh patt) and therefore sortable
- Added enumeration strategies that can point out to useful results to find the
  enumeration of a permutation class.

## [1.2.1] - 2019-09-10
### Fixed
- Allow for a mix of permutation and mesh patterns in MeshBasis

## [1.2.0] - 2019-09-05
### Added
- The `occurences_in` method of permutation can can handle coloured
  permutations.
- Support for containment of mesh pattern in a mesh pattern.

## [1.1.0] - 2019-08-26
### Added
- The ascii_plot, and to_tikz method in MeshPatt
- is_subclass method in Av
- Support for avoidance of mesh patterns with `Av`
### Removed
- The broken latex method in MeshPatt
### Fixed
- Wrong examples in the README. README.rst is now tested

## [1.0.0] - 2019-04-15
### Added
- Made master branch deploy to PyPi.
- Added testing for Python 3.7 and 3.8.
- Added a from integer method, for creating a Perm from integer.
- Added inversions and non-inversions function that yield pairs.
### Changed
- Updated repr and str methods to Av, PermSetAll and PermSetStatic.
- The string of a Perm is now one-line notation.
- Can no longer initialise Perm with an integer.
### Removed
- The demo.
- Broken plot function
- Support for Python 3.4 and earlier.
### Fixed
- The ascii plot, and to_tikz method in Perm.
- Bug in polynomial checker.

## [0.1.1] - 2017-03-05
### Added
- Readme was rewritten in ReST.
- Classifiers and python versions added to setup.py.

## [0.1.0] - 2017-03-05
### Added
- This CHANGELOG file.
- Package added to PYPI
- Tests passing.
- Conforming to PEP8.
