import translators as ts

def translate_text(text: str, target_lang: str) -> str:
    """
    Fully dynamic translator using the 'translators' package.
    Translates any custom sentence into English, Nepali, or Korean.
    """
    if not text.strip():
        return "Please enter text to translate."

    lang_map = {
        "english": "en",
        "nepali": "ne",
        "korean": "ko"
    }
    
    code = lang_map.get(target_lang.lower(), "en")
    
    try:
        # Dynamically translates any text on the fly
        result = ts.translate_text(text, translator='google', to_language=code)
        return result
    except Exception as e:
        return f"Translation error: {str(e)}"