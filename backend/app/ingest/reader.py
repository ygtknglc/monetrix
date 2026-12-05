import csv
import io
import zipfile

from openpyxl import load_workbook

MAX_DATA_ROWS = 10_000
MAX_FILE_ROWS = MAX_DATA_ROWS + 50  # room for bank preamble lines
MAX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_COLUMNS = 100


class UnreadableFile(Exception):
    pass


def read_rows(data: bytes, filename: str) -> list[list[object]]:
    name = filename.lower()
    if name.endswith((".csv", ".txt")):
        return _read_csv(data)
    if name.endswith(".xlsx"):
        return _read_xlsx(data)
    raise UnreadableFile("Yalnız CSV veya XLSX dosyaları desteklenir")


def _limited(rows) -> list[list[object]]:
    result = []
    for row in rows:
        if len(result) >= MAX_FILE_ROWS:
            raise UnreadableFile(f"Dosyada en fazla {MAX_DATA_ROWS} işlem satırı olabilir")
        result.append(list(row)[:MAX_COLUMNS])
    return result


def _read_csv(data: bytes) -> list[list[object]]:
    if b"\x00" in data:
        raise UnreadableFile("Dosya metin tabanlı bir CSV değil")
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnreadableFile("Dosya kodlaması okunamadı (UTF-8 veya Windows-1254 olmalı)")
    sample = text.splitlines()[:30]
    # Most lines wins; ties go to ';' because Turkish amounts contain commas.
    delimiter = max((";", "\t", ","), key=lambda d: sum(d in line for line in sample))
    try:
        return _limited(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as error:
        raise UnreadableFile("CSV dosyası bozuk") from error


def _read_xlsx(data: bytes) -> list[list[object]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_UNCOMPRESSED:
                raise UnreadableFile("XLSX dosyasının açılmış boyutu çok büyük")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = book.worksheets[0]
        sheet.reset_dimensions()  # declared dimensions are untrusted
        return _limited(sheet.iter_rows(values_only=True))
    except UnreadableFile:
        raise
    except Exception as error:  # openpyxl raises many unrelated types on malformed input
        raise UnreadableFile("XLSX dosyası okunamadı") from error
