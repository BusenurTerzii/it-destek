"""Türkçe arama. Veritabanı "I" ile "ı"yı eşleştiremediği için metni sadeleştiririz."""

_LETTERS = str.maketrans("ıİIçÇğĞöÖşŞüÜ", "iiiccggoossuu")


def normalize(text):
    """"Yazıcı", "YAZICI" ve "yazici" aynı metne dönüşür."""
    # PostgreSQL metinde NUL karakterini kabul etmez
    return text.replace("\x00", "").translate(_LETTERS).lower()
