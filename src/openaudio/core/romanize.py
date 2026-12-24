"""Readable Latin transliteration for non-Latin lyric scripts.

Terminal fonts often cannot render non-Latin scripts, and even when they can the
glyphs are hard to read for listeners who do not know the writing system.  This
module converts the scripts behind most streamed music into a simple,
pronunciation-oriented Latin form.

Gurmukhi and Devanagari are handled by the hand-written Brahmic engine below
because it produces noticeably cleaner Punjabi and Hindi than generic tables.
Korean, Arabic/Persian/Urdu, and Hebrew have dedicated converters, and every
other script (Cyrillic, Greek, Thai, Chinese, Japanese kana, Tamil, Bengali,
Telugu, and so on) is delegated to ``anyascii``.  Latin text and punctuation
always pass through unchanged so mixed lines keep their English words.

The conversions favour readability over scholarly accuracy: long vowels often
collapse to single letters, unwritten short vowels stay unwritten, and the
inherent Brahmic vowel is kept inside words but dropped at word ends.
"""

from anyascii import anyascii

_GURMUKHI_START = 0x0A00
_GURMUKHI_END = 0x0A7F
_DEVANAGARI_START = 0x0900
_DEVANAGARI_END = 0x097F

_NUKTA = {0x0A3C, 0x093C}
_VIRAMAS = {0x0A4D, 0x094D}
_ADDAK = 0x0A71
_NASALS = {0x0A02, 0x0A70, 0x0901, 0x0902}
_VISARGAS = {0x0A03, 0x0903}
_DANDAS = {0x0964, 0x0965}
_ZERO_WIDTH = {0x200C, 0x200D, 0xFEFF}

_CONSONANTS: dict[int, str] = {
    # Gurmukhi
    0x0A15: "k",
    0x0A16: "kh",
    0x0A17: "g",
    0x0A18: "gh",
    0x0A19: "ng",
    0x0A1A: "ch",
    0x0A1B: "chh",
    0x0A1C: "j",
    0x0A1D: "jh",
    0x0A1E: "ny",
    0x0A1F: "t",
    0x0A20: "th",
    0x0A21: "d",
    0x0A22: "dh",
    0x0A23: "n",
    0x0A24: "t",
    0x0A25: "th",
    0x0A26: "d",
    0x0A27: "dh",
    0x0A28: "n",
    0x0A2A: "p",
    0x0A2B: "ph",
    0x0A2C: "b",
    0x0A2D: "bh",
    0x0A2E: "m",
    0x0A2F: "y",
    0x0A30: "r",
    0x0A32: "l",
    0x0A33: "l",
    0x0A35: "v",
    0x0A38: "s",
    0x0A39: "h",
    0x0A5C: "r",
    # Devanagari
    0x0915: "k",
    0x0916: "kh",
    0x0917: "g",
    0x0918: "gh",
    0x0919: "ng",
    0x091A: "ch",
    0x091B: "chh",
    0x091C: "j",
    0x091D: "jh",
    0x091E: "ny",
    0x091F: "t",
    0x0920: "th",
    0x0921: "d",
    0x0922: "dh",
    0x0923: "n",
    0x0924: "t",
    0x0925: "th",
    0x0926: "d",
    0x0927: "dh",
    0x0928: "n",
    0x092A: "p",
    0x092B: "ph",
    0x092C: "b",
    0x092D: "bh",
    0x092E: "m",
    0x092F: "y",
    0x0930: "r",
    0x0932: "l",
    0x0933: "l",
    0x0935: "v",
    0x0936: "sh",
    0x0937: "sh",
    0x0938: "s",
    0x0939: "h",
}

_NUKTA_VARIANTS: dict[int, str] = {
    # Gurmukhi
    0x0A16: "kh",
    0x0A17: "g",
    0x0A1C: "z",
    0x0A2B: "f",
    0x0A32: "l",
    0x0A38: "sh",
    # Devanagari
    0x0915: "q",
    0x0916: "kh",
    0x0917: "g",
    0x091C: "z",
    0x0921: "r",
    0x0922: "rh",
    0x092B: "f",
    0x092F: "y",
}

_VOWELS: dict[int, str] = {
    # Gurmukhi
    0x0A05: "a",
    0x0A06: "a",
    0x0A07: "i",
    0x0A08: "i",
    0x0A09: "u",
    0x0A0A: "u",
    0x0A0F: "e",
    0x0A10: "ai",
    0x0A13: "o",
    0x0A14: "au",
    # Devanagari
    0x0905: "a",
    0x0906: "a",
    0x0907: "i",
    0x0908: "i",
    0x0909: "u",
    0x090A: "u",
    0x090B: "ri",
    0x0960: "ri",
    0x090C: "li",
    0x090D: "e",
    0x090E: "e",
    0x090F: "e",
    0x0910: "ai",
    0x0911: "o",
    0x0912: "o",
    0x0913: "o",
    0x0914: "au",
}

_MATRAS: dict[int, str] = {
    # Gurmukhi
    0x0A3E: "a",
    0x0A3F: "i",
    0x0A40: "i",
    0x0A41: "u",
    0x0A42: "u",
    0x0A47: "e",
    0x0A48: "ai",
    0x0A4B: "o",
    0x0A4C: "au",
    # Devanagari
    0x093E: "a",
    0x093F: "i",
    0x0940: "i",
    0x0941: "u",
    0x0942: "u",
    0x0943: "ri",
    0x0944: "ri",
    0x0945: "e",
    0x0947: "e",
    0x0948: "ai",
    0x0949: "o",
    0x094A: "o",
    0x094B: "o",
    0x094C: "au",
}

_DIGITS = {
    0x0A66: "0",
    0x0A67: "1",
    0x0A68: "2",
    0x0A69: "3",
    0x0A6A: "4",
    0x0A6B: "5",
    0x0A6C: "6",
    0x0A6D: "7",
    0x0A6E: "8",
    0x0A6F: "9",
    0x0966: "0",
    0x0967: "1",
    0x0968: "2",
    0x0969: "3",
    0x096A: "4",
    0x096B: "5",
    0x096C: "6",
    0x096D: "7",
    0x096E: "8",
    0x096F: "9",
}

_BILABIALS = {
    0x0A2A,
    0x0A2B,
    0x0A2C,
    0x0A2D,
    0x0A2E,
    0x092A,
    0x092B,
    0x092C,
    0x092D,
    0x092E,
}

_IK_ONKAR = {0x0A74: "ik onkar", 0x0950: "om"}


def _is_brahmic(code_point: int) -> bool:
    return (
        _GURMUKHI_START <= code_point <= _GURMUKHI_END
        or _DEVANAGARI_START <= code_point <= _DEVANAGARI_END
    )


def _next_consonant_has_vowel(text: str, index: int) -> bool:
    """Return True when the consonant at ``index`` carries its own vowel."""
    if index >= len(text) or ord(text[index]) not in _CONSONANTS:
        return False
    cursor = index + 1
    if cursor < len(text) and ord(text[cursor]) in _NUKTA:
        cursor += 1
    return cursor < len(text) and ord(text[cursor]) in _MATRAS


def _doubling_letter(roman: str) -> str:
    """Extra letter for an addak: t -> t (tt), dh -> d (ddh)."""
    return roman[0]


def _nasal(text: str, index: int) -> str:
    next_code = ord(text[index + 1]) if index + 1 < len(text) else None
    return "m" if next_code in _BILABIALS else "n"


def _consonant(text: str, index: int) -> tuple[str, int]:
    code_point = ord(text[index])
    roman = _CONSONANTS[code_point]
    if (
        index + 1 < len(text)
        and ord(text[index + 1]) in _NUKTA
        and code_point in _NUKTA_VARIANTS
    ):
        return _NUKTA_VARIANTS[code_point], 2
    return roman, 1


def _romanize_brahmic(text: str) -> str:
    """Transliterate Gurmukhi and Devanagari, leaving other characters alone."""
    if not text or not any(_is_brahmic(ord(char)) for char in text):
        return text

    output = []
    index = 0
    length = len(text)
    word_start = True
    while index < length:
        char = text[index]
        code_point = ord(char)

        if code_point in _DIGITS:
            output.append(_DIGITS[code_point])
            index += 1
            word_start = False
            continue

        if code_point == _ADDAK:
            # Addak doubles the following consonant.
            if index + 1 < length and ord(text[index + 1]) in _CONSONANTS:
                doubled, _ = _consonant(text, index + 1)
                output.append(_doubling_letter(doubled))
            index += 1
            continue

        if code_point in _CONSONANTS:
            roman, step = _consonant(text, index)
            next_code = ord(text[index + step]) if index + step < length else None
            if next_code in _MATRAS:
                output.append(roman + _MATRAS[next_code])
                index += step + 1
            elif next_code in _VIRAMAS:
                output.append(roman)
                index += step + 1
            elif next_code in _NASALS:
                output.append(roman + "a" + _nasal(text, index + step))
                index += step + 1
            else:
                output.append(roman)
                # Keep the inherent vowel inside a word and drop it at a word
                # end. Between consonants, drop it when the next consonant
                # already carries its own vowel ("Ashke", not "Ashake").
                if (
                    next_code == _ADDAK
                    or next_code in _VOWELS
                    or (
                        next_code in _CONSONANTS
                        and (
                            word_start
                            or not _next_consonant_has_vowel(text, index + step)
                        )
                    )
                ):
                    output.append("a")
                index += step
            word_start = False
            continue

        if code_point in _MATRAS:
            output.append(_MATRAS[code_point])
            index += 1
            continue

        if code_point in _VOWELS:
            output.append(_VOWELS[code_point])
            index += 1
            word_start = False
            continue

        if code_point in _NASALS:
            output.append(_nasal(text, index))
            index += 1
            continue

        if code_point in _VIRAMAS or code_point in _NUKTA:
            index += 1
            continue

        if code_point in _VISARGAS:
            output.append("h")
            index += 1
            continue

        if code_point in _DANDAS:
            output.append(".")
            index += 1
            continue

        if code_point in _IK_ONKAR:
            output.append(_IK_ONKAR[code_point])
            index += 1
            continue

        if code_point in _ZERO_WIDTH:
            index += 1
            continue

        output.append(char)
        index += 1
        word_start = True

    return "".join(output)


_HANGUL_FIRST = 0xAC00
_HANGUL_LAST = 0xD7A3

_HANGUL_INITIALS = (
    "g",
    "kk",
    "n",
    "d",
    "tt",
    "r",
    "m",
    "b",
    "pp",
    "s",
    "ss",
    "",
    "j",
    "jj",
    "ch",
    "k",
    "t",
    "p",
    "h",
)

_HANGUL_VOWELS = (
    "a",
    "ae",
    "ya",
    "yae",
    "eo",
    "e",
    "yeo",
    "ye",
    "o",
    "wa",
    "wae",
    "oe",
    "yo",
    "u",
    "wo",
    "we",
    "wi",
    "yu",
    "eu",
    "ui",
    "i",
)

_HANGUL_FINALS = (
    "",
    "k",
    "k",
    "ks",
    "n",
    "nj",
    "nh",
    "t",
    "l",
    "lk",
    "lm",
    "lb",
    "ls",
    "lt",
    "lp",
    "lh",
    "m",
    "p",
    "ps",
    "t",
    "t",
    "ng",
    "t",
    "t",
    "k",
    "t",
    "p",
    "t",
)


def _romanize_hangul(text: str) -> str:
    """Transliterate precomposed Hangul syllables to Revised Romanization."""
    if not any(_HANGUL_FIRST <= ord(char) <= _HANGUL_LAST for char in text):
        return text

    output = []
    for char in text:
        code_point = ord(char)
        if not _HANGUL_FIRST <= code_point <= _HANGUL_LAST:
            output.append(char)
            continue
        syllable = code_point - _HANGUL_FIRST
        initial = syllable // 588
        vowel = (syllable % 588) // 28
        final = syllable % 28
        output.append(
            _HANGUL_INITIALS[initial] + _HANGUL_VOWELS[vowel] + _HANGUL_FINALS[final]
        )
    return "".join(output)


_ARABIC_LETTERS: dict[int, str] = {
    0x0621: "'",
    0x0622: "a",
    0x0623: "a",
    0x0624: "u",
    0x0625: "i",
    0x0626: "i",
    0x0627: "a",
    0x0628: "b",
    0x0629: "a",
    0x062A: "t",
    0x062B: "th",
    0x062C: "j",
    0x062D: "h",
    0x062E: "kh",
    0x062F: "d",
    0x0630: "dh",
    0x0631: "r",
    0x0632: "z",
    0x0633: "s",
    0x0634: "sh",
    0x0635: "s",
    0x0636: "d",
    0x0637: "t",
    0x0638: "z",
    0x0639: "'",
    0x063A: "gh",
    0x0641: "f",
    0x0642: "q",
    0x0643: "k",
    0x0644: "l",
    0x0645: "m",
    0x0646: "n",
    0x0647: "h",
    0x0648: "u",
    0x0649: "a",
    0x064A: "i",
    # Persian, Urdu, and neighbouring languages.
    0x0671: "a",
    0x0679: "t",
    0x067E: "p",
    0x0686: "ch",
    0x0688: "d",
    0x0691: "r",
    0x0698: "zh",
    0x06A9: "k",
    0x06AF: "g",
    0x06BA: "n",
    0x06BE: "h",
    0x06C0: "a",
    0x06C1: "h",
    0x06C3: "a",
    0x06CC: "i",
    0x06D0: "e",
    0x06D2: "e",
    0x06D5: "a",
}

# Waw and yeh act as consonants at the start of a word and as long vowels
# everywhere else ("ولا" -> "wla", but "هو" -> "hu").
_ARABIC_VOWEL_LETTERS = {
    0x0648: ("w", "u"),
    0x064A: ("y", "i"),
    0x06CC: ("y", "i"),
}

_ARABIC_MARKS = (
    set(range(0x0600, 0x0606))
    | set(range(0x0610, 0x061B))
    | {0x061C, 0x0640}
    | set(range(0x0653, 0x0660))
    | set(range(0x06D6, 0x06DD))
    | set(range(0x06DF, 0x06E5))
    | set(range(0x06E7, 0x06E9))
    | set(range(0x06EA, 0x06EE))
)

_ARABIC_HARAKAT = {
    0x064B: "an",
    0x064C: "un",
    0x064D: "in",
    0x064E: "a",
    0x064F: "u",
    0x0650: "i",
    0x0652: "",
    0x0670: "a",
}

_ARABIC_SHADDA = 0x0651

# Alef forms that repeat a fatha rather than adding a second vowel.
_ARABIC_LONG_A = {0x0622, 0x0627, 0x0649}

_ARABIC_PUNCTUATION = {
    0x060C: ",",
    0x061B: ";",
    0x061F: "?",
    0x066A: "%",
    0x066B: ".",
    0x066C: ",",
    0x06D4: ".",
}

_ARABIC_LAM_ALEF = {0xFEFB, 0xFEFC, 0xFEF5, 0xFEF6, 0xFEF7, 0xFEF8, 0xFEF9, 0xFEFA}


def _is_arabic(code_point: int) -> bool:
    return (
        0x0600 <= code_point <= 0x06FF
        or 0x0750 <= code_point <= 0x077F
        or 0x08A0 <= code_point <= 0x08FF
        or 0xFB50 <= code_point <= 0xFDFF
        or 0xFE70 <= code_point <= 0xFEFF
    )


def _romanize_arabic(text: str) -> str:
    """Transliterate Arabic, Persian, and Urdu consonants and long vowels."""
    if not any(_is_arabic(ord(char)) for char in text):
        return text

    output = []
    word_start = True
    previous_consonant = ""
    last_consonant = ""
    last_vowel = ""
    last_vowel_pos = -1
    for char in text:
        code_point = ord(char)

        if 0x0660 <= code_point <= 0x0669:
            output.append(str(code_point - 0x0660))
            word_start = False
            last_vowel = ""
            last_vowel_pos = -1
            continue
        if 0x06F0 <= code_point <= 0x06F9:
            output.append(str(code_point - 0x06F0))
            word_start = False
            last_vowel = ""
            last_vowel_pos = -1
            continue
        if code_point == _ARABIC_SHADDA:
            # Shadda doubles the consonant it sits on.  Unicode can order the
            # haraka before the shadda, so move a trailing vowel after it.
            # "الله" already writes both lams, so do not triple the letter.
            if last_consonant and previous_consonant != last_consonant:
                if last_vowel_pos >= 0:
                    vowel = output.pop(last_vowel_pos)
                    output.append(last_consonant)
                    output.append(vowel)
                else:
                    output.append(last_consonant)
                last_vowel_pos = -1
            continue
        if code_point in _ARABIC_HARAKAT:
            vowel = _ARABIC_HARAKAT[code_point]
            last_vowel = vowel
            last_vowel_pos = len(output) if vowel else -1
            output.append(vowel)
            word_start = False
            continue
        if code_point in _ARABIC_MARKS:
            continue
        if code_point in _ARABIC_LAM_ALEF:
            output.append("la")
            word_start = False
            previous_consonant, last_consonant = "", ""
            last_vowel = ""
            last_vowel_pos = -1
            continue
        if code_point in _ARABIC_PUNCTUATION:
            output.append(_ARABIC_PUNCTUATION[code_point])
            word_start = True
            previous_consonant, last_consonant = "", ""
            last_vowel = ""
            last_vowel_pos = -1
            continue
        if code_point in _ARABIC_LETTERS:
            if code_point in _ARABIC_VOWEL_LETTERS:
                consonant, vowel = _ARABIC_VOWEL_LETTERS[code_point]
                if word_start:
                    output.append(consonant)
                    previous_consonant, last_consonant = last_consonant, consonant
                elif last_vowel == vowel:
                    # The haraka already supplied this long vowel.
                    last_vowel = ""
                else:
                    output.append(vowel)
                    previous_consonant, last_consonant = last_consonant, ""
            elif code_point in _ARABIC_LONG_A and last_vowel == "a":
                last_vowel = ""
            else:
                roman = _ARABIC_LETTERS[code_point]
                output.append(roman)
                previous_consonant, last_consonant = last_consonant, roman
            word_start = False
            last_vowel = ""
            last_vowel_pos = -1
            continue

        output.append(char)
        word_start = not char.isalnum()
        previous_consonant, last_consonant = "", ""
        last_vowel = ""
        last_vowel_pos = -1

    return "".join(output)


_HEBREW_VOWELS = {
    0x05B0: "e",
    0x05B4: "i",
    0x05B5: "e",
    0x05B6: "e",
    0x05B7: "a",
    0x05B8: "a",
    0x05B9: "o",
    0x05BB: "u",
}

_HEBREW_LETTERS: dict[int, str] = {
    0x05D0: "",
    0x05D1: "v",
    0x05D2: "g",
    0x05D3: "d",
    0x05D4: "h",
    0x05D5: "o",
    0x05D6: "z",
    0x05D7: "kh",
    0x05D8: "t",
    0x05D9: "i",
    0x05DA: "kh",
    0x05DB: "kh",
    0x05DC: "l",
    0x05DD: "m",
    0x05DE: "m",
    0x05DF: "n",
    0x05E0: "n",
    0x05E1: "s",
    0x05E2: "",
    0x05E3: "f",
    0x05E4: "f",
    0x05E5: "ts",
    0x05E6: "ts",
    0x05E7: "k",
    0x05E8: "r",
    0x05E9: "sh",
    0x05EA: "t",
    0x05F0: "v",
    0x05F1: "v",
    0x05F2: "y",
}

_HEBREW_HARD = {0x05D1: "b", 0x05DB: "k", 0x05E4: "p"}


def _romanize_hebrew(text: str) -> str:
    """Transliterate Hebrew, using niqqud vowels when the text has them."""
    if not any(0x0590 <= ord(char) <= 0x05FF for char in text):
        return text

    output = []
    word_start = True
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        code_point = ord(char)
        next_code = ord(text[index + 1]) if index + 1 < length else None

        if code_point in _HEBREW_VOWELS:
            output.append(_HEBREW_VOWELS[code_point])
            word_start = False
            index += 1
            continue

        if 0x0591 <= code_point <= 0x05C7:
            # Cantillation marks, dagesh, and the shin/sin dots.
            index += 1
            continue

        if code_point in _HEBREW_LETTERS:
            if code_point == 0x05D0:  # alef
                if (
                    word_start
                    and next_code in _HEBREW_LETTERS
                    and next_code not in (0x05D5, 0x05D9)
                ):
                    output.append("a")
            elif code_point == 0x05D5:  # vav
                if next_code == 0x05B9:
                    pass  # The holam that follows supplies the "o".
                elif word_start:
                    output.append("v")
                else:
                    output.append("o")
            elif code_point == 0x05D9:  # yud
                output.append("y" if word_start else "i")
            elif code_point == 0x05E9:  # shin
                output.append("s" if next_code == 0x05C2 else "sh")
            else:
                roman = _HEBREW_LETTERS[code_point]
                if next_code == 0x05BC and code_point in _HEBREW_HARD:
                    roman = _HEBREW_HARD[code_point]
                output.append(roman)
            word_start = False
            index += 1
            continue

        output.append(char)
        word_start = not char.isalnum()
        index += 1

    return "".join(output)


# Scripts handled by anyascii.  Gurmukhi, Devanagari, Arabic-family, Hebrew,
# and precomposed Hangul are intentionally absent because they have their own
# converters above.
_FALLBACK_RANGES = (
    (0x0370, 0x03FF),  # Greek
    (0x0400, 0x052F),  # Cyrillic
    (0x0530, 0x058F),  # Armenian
    (0x0980, 0x09FF),  # Bengali
    (0x0A80, 0x0AFF),  # Gujarati
    (0x0B00, 0x0B7F),  # Oriya
    (0x0B80, 0x0BFF),  # Tamil
    (0x0C00, 0x0C7F),  # Telugu
    (0x0C80, 0x0CFF),  # Kannada
    (0x0D00, 0x0D7F),  # Malayalam
    (0x0D80, 0x0DFF),  # Sinhala
    (0x0E00, 0x0E7F),  # Thai
    (0x0E80, 0x0EFF),  # Lao
    (0x0F00, 0x0FFF),  # Tibetan
    (0x1000, 0x109F),  # Myanmar
    (0x10A0, 0x10FF),  # Georgian
    (0x1100, 0x11FF),  # Hangul Jamo
    (0x1200, 0x137F),  # Ethiopic
    (0x1780, 0x17FF),  # Khmer
    (0x1F00, 0x1FFF),  # Greek extended
    (0x3000, 0x303F),  # CJK punctuation
    (0x3040, 0x30FF),  # Hiragana and Katakana
    (0x3130, 0x318F),  # Hangul compatibility Jamo
    (0x31F0, 0x31FF),  # Katakana phonetic extensions
    (0x3400, 0x4DBF),  # CJK extension A
    (0x4E00, 0x9FFF),  # CJK unified ideographs
    (0xF900, 0xFAFF),  # CJK compatibility ideographs
    (0xFF01, 0xFF9F),  # Fullwidth and halfwidth forms
)

_HAN_RANGES = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF))

_CJK_PUNCTUATION_RANGES = (
    (0x3000, 0x303F),
    (0xFF01, 0xFF0F),
    (0xFF1A, 0xFF20),
    (0xFF3B, 0xFF40),
    (0xFF5B, 0xFF65),
)


def _in_ranges(code_point: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(start <= code_point <= end for start, end in ranges)


def _is_han(code_point: int) -> bool:
    return _in_ranges(code_point, _HAN_RANGES)


def _is_cjk(code_point: int) -> bool:
    """Return True for Han characters and the punctuation that joins them."""
    return _is_han(code_point) or _in_ranges(code_point, _CJK_PUNCTUATION_RANGES)


def _space_pinyin(text: str) -> str:
    """Split anyascii's per-character pinyin ("WoAiNi") into words."""
    output = []
    for index, char in enumerate(text):
        if index > 0:
            previous = text[index - 1]
            if (char.isupper() and previous.islower()) or (
                char.isalnum() and previous in ",.!?;:"
            ):
                output.append(" ")
        output.append(char.lower())
    return "".join(output)


def _translate_fallback_run(run: str, cjk: bool) -> str:
    converted = anyascii(run)
    return _space_pinyin(converted) if cjk else converted


def _romanize_fallback(text: str) -> str:
    """Transliterate every remaining supported script with anyascii."""
    output = []
    run: list[str] = []
    run_is_cjk = False

    def flush() -> None:
        if run:
            output.append(_translate_fallback_run("".join(run), run_is_cjk))
            run.clear()

    for char in text:
        code_point = ord(char)
        is_cjk = _is_cjk(code_point)
        if is_cjk or _in_ranges(code_point, _FALLBACK_RANGES):
            if run and is_cjk != run_is_cjk:
                flush()
            run.append(char)
            run_is_cjk = is_cjk
        else:
            flush()
            output.append(char)
    flush()
    return "".join(output)


def romanize_text(text: str) -> str:
    """Return a readable Latin form of non-Latin text.

    Latin text, punctuation, and unsupported scripts pass through unchanged, so
    a mixed line keeps its English words.  Lines with no non-Latin characters
    are returned as-is.
    """
    if not text:
        return text

    for converter in (
        _romanize_brahmic,
        _romanize_hangul,
        _romanize_arabic,
        _romanize_hebrew,
        _romanize_fallback,
    ):
        text = converter(text)
    return text
