"""SkySearcher: küçük ve soğuk yıldızların çevresinde Dünya boyutunda gezegen adayı arama."""
import sys


def _write_turkish(stream):
    """Çıktının kodlaması Türkçe harfleri bilmiyorsa UTF-8 yapar.

    Batı Avrupa Windows'unda (cp1252) dosyaya veya başka bir programa yönlendirilen çıktı ilk "ı" harfinde dururdu.
    """
    if hasattr(stream, "reconfigure"):
        try:
            "ğışİĞŞ".encode(stream.encoding)
        except UnicodeEncodeError:
            stream.reconfigure(encoding="utf-8")


_write_turkish(sys.stdout)
_write_turkish(sys.stderr)
