# This folder is GPL-3.0

`film.py` and `stock.py` (and their test, `skills/look/tests/test_film.py`) are own Python code written after two programs under the GNU General Public License 3.0. They stay under that licence: [LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt).

| program | by | licence | what comes from it |
|---|---|---|---|
| [spektrafilm](https://github.com/andreavolpato/spektrafilm) 0.3.3 (Python) | Andrea Volpato | GPL-3.0 | the whole chain: spectrum, layers, couplers, printer lamp, print, projector |
| [SOLBE](https://github.com/shibten/SOLBE) 1.0.1 (Swift) | shibten | GPL-3.0 | its rebuilding of that chain, grain read off the data sheets, halo, softness, tables |

Changed here (December 2026): numpy and numba, one table for the last half of the chain so that films in 4K take seconds, white balance read out of a scene, settings for room light, tint, colour and grain.

**What that means**

- Whoever hands on these two files, changed or not, hands them on under GPL-3.0 with both names.
- `develop.py` loads them only with `--film`. Whoever passes on a program in which both are joined passes on the whole under GPL-3.0. The other files of this kit do not need this folder.
- **Your films are yours.** Neither licence reaches the pictures.

**The data is not here.** `python kit.py get film-profiles` fetches it from both makers (12 MB):

- 28 film and paper profiles and the print filter table: Andrea Volpato, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); its own text comes with them (`SPEKTRAFILM_LICENSE.txt`). Hand on copies only with his name, the address and this licence. A colour table made with `film cube` is a derivative: same licence, the name stands in its head, leave it there.
- `hanatos2025_spectra.bin` (light to spectrum, by [Hanatos](https://github.com/hanatos)) and `spectral_tables.json` (from spektrafilm and [Colour](https://github.com/colour-science/colour), BSD-3-Clause): see `THIRD_PARTY_NOTICES.md` beside them. Their own terms for handing them on separately are not settled: do not publish them, fetch them.

No name is needed in a film. A friendly line for the description: *Film colours: spektrafilm by Andrea Volpato.* Kodak, Fujifilm and the names of their films are trade marks of their owners; this is not their product. Do not write them into a picture or a title.
