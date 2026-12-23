"""국기 이모지 / 디스코드 언어 설정 → 번역 언어 매핑."""

# Google 번역 언어 코드 → (표시 이름, 대표 국기)
LANG_INFO: dict[str, tuple[str, str]] = {
    "ko": ("한국어", "🇰🇷"),
    "en": ("English", "🇺🇸"),
    "ja": ("日本語", "🇯🇵"),
    "zh-CN": ("中文(简体)", "🇨🇳"),
    "zh-TW": ("中文(繁體)", "🇹🇼"),
    "es": ("Español", "🇪🇸"),
    "fr": ("Français", "🇫🇷"),
    "de": ("Deutsch", "🇩🇪"),
    "ru": ("Русский", "🇷🇺"),
    "pt": ("Português", "🇧🇷"),
    "it": ("Italiano", "🇮🇹"),
    "vi": ("Tiếng Việt", "🇻🇳"),
    "th": ("ไทย", "🇹🇭"),
    "id": ("Bahasa Indonesia", "🇮🇩"),
    "ms": ("Bahasa Melayu", "🇲🇾"),
    "tl": ("Filipino", "🇵🇭"),
    "tr": ("Türkçe", "🇹🇷"),
    "ar": ("العربية", "🇸🇦"),
    "iw": ("עברית", "🇮🇱"),
    "hi": ("हिन्दी", "🇮🇳"),
    "nl": ("Nederlands", "🇳🇱"),
    "pl": ("Polski", "🇵🇱"),
    "uk": ("Українська", "🇺🇦"),
    "sv": ("Svenska", "🇸🇪"),
    "el": ("Ελληνικά", "🇬🇷"),
    # ↑ 여기까지 25개가 우클릭 번역의 언어 선택 메뉴에 나옴 (디스코드 제한: 최대 25개)
    "cs": ("Čeština", "🇨🇿"),
    "da": ("Dansk", "🇩🇰"),
    "fi": ("Suomi", "🇫🇮"),
    "hu": ("Magyar", "🇭🇺"),
    "ro": ("Română", "🇷🇴"),
    "bg": ("Български", "🇧🇬"),
    "hr": ("Hrvatski", "🇭🇷"),
    "lt": ("Lietuvių", "🇱🇹"),
    "lv": ("Latviešu", "🇱🇻"),
    "et": ("Eesti", "🇪🇪"),
    "sk": ("Slovenčina", "🇸🇰"),
    "sl": ("Slovenščina", "🇸🇮"),
    "sr": ("Српски", "🇷🇸"),
    "bs": ("Bosanski", "🇧🇦"),
    "mk": ("Македонски", "🇲🇰"),
    "sq": ("Shqip", "🇦🇱"),
    "be": ("Беларуская", "🇧🇾"),
    "no": ("Norsk", "🇳🇴"),
    "is": ("Íslenska", "🇮🇸"),
    "ka": ("ქართული", "🇬🇪"),
    "hy": ("Հայերեն", "🇦🇲"),
    "az": ("Azərbaycan", "🇦🇿"),
    "kk": ("Қазақ", "🇰🇿"),
    "uz": ("Oʻzbek", "🇺🇿"),
    "mn": ("Монгол", "🇲🇳"),
    "km": ("ខ្មែរ", "🇰🇭"),
    "lo": ("ລາວ", "🇱🇦"),
    "my": ("မြန်မာ", "🇲🇲"),
    "ur": ("اردو", "🇵🇰"),
    "bn": ("বাংলা", "🇧🇩"),
    "ne": ("नेपाली", "🇳🇵"),
    "si": ("සිංහල", "🇱🇰"),
    "fa": ("فارسی", "🇮🇷"),
    "ps": ("پښتو", "🇦🇫"),
    "am": ("አማርኛ", "🇪🇹"),
    "sw": ("Kiswahili", "🇰🇪"),
    "ht": ("Kreyòl", "🇭🇹"),
}

MENU_LANGUAGES: list[str] = list(LANG_INFO)[:25]

# 국가 코드(ISO 3166-1 alpha-2) → 언어 코드
COUNTRY_TO_LANG: dict[str, str] = {
    "KR": "ko", "KP": "ko",
    "JP": "ja",
    "CN": "zh-CN", "SG": "zh-CN",
    "TW": "zh-TW", "HK": "zh-TW", "MO": "zh-TW",
    "US": "en", "GB": "en", "AU": "en", "CA": "en", "NZ": "en", "IE": "en", "ZA": "en",
    "ES": "es", "MX": "es", "AR": "es", "CL": "es", "CO": "es", "PE": "es", "VE": "es", "CU": "es",
    "FR": "fr", "BE": "fr",
    "DE": "de", "AT": "de", "CH": "de",
    "RU": "ru",
    "PT": "pt", "BR": "pt",
    "IT": "it", "VN": "vi", "TH": "th", "ID": "id", "MY": "ms", "PH": "tl",
    "TR": "tr",
    "SA": "ar", "AE": "ar", "EG": "ar",
    "IL": "iw", "IN": "hi", "NL": "nl", "PL": "pl", "UA": "uk", "SE": "sv", "GR": "el",
    "CZ": "cs", "DK": "da", "FI": "fi", "HU": "hu", "RO": "ro", "BG": "bg", "HR": "hr",
    "LT": "lt", "LV": "lv", "EE": "et", "SK": "sk", "SI": "sl", "RS": "sr", "BA": "bs",
    "MK": "mk", "AL": "sq", "BY": "be", "NO": "no", "IS": "is", "GE": "ka", "AM": "hy",
    "AZ": "az", "KZ": "kk", "UZ": "uz", "MN": "mn", "KH": "km", "LA": "lo", "MM": "my",
    "PK": "ur", "BD": "bn", "NP": "ne", "LK": "si", "IR": "fa", "AF": "ps", "ET": "am",
    "KE": "sw", "TZ": "sw", "HT": "ht",
}


def lang_for_flag(emoji: str) -> str | None:
    """국기 이모지(지역 표시 문자 2개)를 언어 코드로 변환. 국기가 아니거나 모르는 나라면 None."""
    if len(emoji) != 2 or not all(0x1F1E6 <= ord(ch) <= 0x1F1FF for ch in emoji):
        return None
    country = "".join(chr(ord(ch) - 0x1F1E6 + ord("A")) for ch in emoji)
    return COUNTRY_TO_LANG.get(country)


def lang_for_locale(locale: str) -> str:
    """디스코드 로케일(예: 'ko', 'en-US', 'zh-TW', 'pt-BR')을 번역 언어 코드로 변환."""
    if locale in ("zh-CN", "zh-TW"):
        return locale
    base = locale.split("-")[0]
    base = {"he": "iw", "nb": "no"}.get(base, base)
    return base if base in LANG_INFO else "en"
