"""
A feltöltött PDF-fájlok szövegének kinyerése (pypdf).

A kinyert szöveg a jegyzet mellett az adatbázisba kerül, így az AI-funkciók
(generálás és chat) a dokumentum tényleges tartalmát kapják kontextusként.
A képek szövegének felismerése (OCR) nem része a rendszernek.
"""
import re

from pypdf import PdfReader

# Az adatbázisban eltárolt szöveg felső korlátja (karakter).
PDF_TEXT_MAX_CHARS = 100_000

_WHITESPACE_RE = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES_RE = re.compile(r"\n\s*\n+")


def _normalize(text: str) -> str:
    """Eltávolítja a NUL karaktereket és összevonja a fölösleges térközöket."""
    text = text.replace("\x00", "")
    text = _WHITESPACE_RE.sub(" ", text)
    text = _BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def extract_pdf_text(file_path: str, max_chars: int = PDF_TEXT_MAX_CHARS) -> str | None:
    """
    Kinyeri a PDF szöveges tartalmát oldalanként.

    Args:
        file_path: a szerveren eltárolt PDF elérési útja.
        max_chars: a visszaadott szöveg legnagyobb hossza.
    Returns:
        A kinyert szöveg, vagy None, ha a fájl nem olvasható, illetve nem
        tartalmaz szöveget (pl. beszkennelt, csak képekből álló PDF).
        A függvény soha nem dob kivételt: hibás fájl esetén a feltöltés
        a korábbi módon, szöveg nélkül folytatódik.
    """
    try:
        reader = PdfReader(file_path)
        parts: list[str] = []
        length = 0
        for page in reader.pages:
            page_text = _normalize(page.extract_text() or "")
            if not page_text:
                continue
            parts.append(page_text)
            length += len(page_text) + 2
            if length >= max_chars:
                break
        text = "\n\n".join(parts)[:max_chars].strip()
        return text or None
    except Exception:
        return None
