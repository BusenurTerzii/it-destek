"""Türkçe arama. Veritabanı "I" ile "ı"yı eşleştiremediği için metni sadeleştiririz."""

_LETTERS = str.maketrans("ıİIçÇğĞöÖşŞüÜ", "iiiccggoossuu")


def normalize(text):
    """"Yazıcı", "YAZICI" ve "yazici" aynı metne dönüşür."""
    return text.translate(_LETTERS).lower()
