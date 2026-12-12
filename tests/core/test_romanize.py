from openaudio.core.romanize import romanize_text


def test_romanize_gurmukhi_lyrics_into_readable_latin():
    assert romanize_text("ਜਿੱਤਾਂ ਦੇ ਸ਼ੌਂਕੀ") == "jittan de shaunki"
    assert romanize_text("ਮੈਂ ਕਿਹਾ ਦੱਸ ਕੇ") == "main kiha dass ke"
    assert romanize_text("ਗਿੱਧਾ") == "giddha"
    assert romanize_text("ਅਸ਼ਕੇ") == "ashke"


def test_romanize_applies_nukta_and_gemination():
    assert romanize_text("ਫ਼ਰਕ ਨਹੀਂ") == "farak nahin"
    assert romanize_text("ਸੱਤ") == "satt"
    assert romanize_text("ਪੱਕਾ ਘਰ") == "pakka ghar"


def test_romanize_devanagari_lyrics():
    assert romanize_text("राम कर दिल है तेरा") == "ram kar dil hai tera"
    assert romanize_text("मैंने कहा") == "mainne kaha"


def test_romanize_korean_hangul():
    assert romanize_text("사랑해") == "saranghae"
    assert romanize_text("안녕하세요") == "annyeonghaseyo"
    assert romanize_text("나는 너를 사랑해") == "naneun neoreul saranghae"


def test_romanize_russian_and_ukrainian_cyrillic():
    assert romanize_text("Я тебя люблю") == "Ya tebya lyublyu"
    assert romanize_text("Я тебе кохаю") == "Ya tebe kokhayu"


def test_romanize_greek():
    assert romanize_text("Σ' αγαπώ") == "S' agapo"


def test_romanize_arabic_and_persian():
    assert romanize_text("أحبك يا حبيبي") == "ahbk ya hbibi"
    assert romanize_text("دوستت دارم") == "dustt darm"
    assert romanize_text("میں تم سے پیار کرتا ہوں") == "min tm se piar krta hun"


def test_romanize_arabic_uses_written_vowels():
    assert romanize_text("مُحَمَّد") == "muhammad"
    assert romanize_text("قَلْبِي") == "qalbi"
    assert romanize_text("اللَّهُ") == "allahu"


def test_romanize_hebrew():
    assert romanize_text("אני אוהב אותך") == "ani ohv otkh"
    assert romanize_text("שָׁלוֹם") == "shalom"


def test_romanize_chinese_and_japanese():
    assert romanize_text("我爱你") == "wo ai ni"
    assert romanize_text("我爱 you") == "wo ai you"
    assert romanize_text("愛してる") == "aishiteru"


def test_romanize_spaces_pinyin_and_cjk_punctuation():
    assert romanize_text("你好，世界！") == "ni hao, shi jie!"
    assert romanize_text("こんにちは。") == "konnichiha."


def test_romanize_thai_tamil_bengali_and_telugu():
    assert romanize_text("ฉันรักคุณ") == "chanrakkhun"
    assert romanize_text("நான் உன்னை காதலிக்கிறேன்") == "nan unnai katlikkiren"
    assert romanize_text("আমি তোমাকে ভালোবাসি") == "ami tomake bhalobasi"
    assert romanize_text("నేను నిన్ను ప్రేమిస్తున్నాను") == "nenu ninnu premistunnanu"


def test_romanize_keeps_latin_words_in_mixed_lyrics():
    assert romanize_text("사랑해 baby") == "saranghae baby"
    assert romanize_text("Mxrci - 2026 [Verse 1]") == "Mxrci - 2026 [Verse 1]"
    assert romanize_text("Tôi yêu em") == "Tôi yêu em"
    assert romanize_text("") == ""


def test_romanize_handles_indic_digits_and_danda():
    assert romanize_text("੨੦੨੬ ਸਾਲ") == "2026 sal"
    assert romanize_text("ਪਹਿਲਾ ॥ ਦੂਜਾ") == "pahila . duja"
