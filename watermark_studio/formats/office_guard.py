"""Conservatively refuse protected/signed modern Office packages before editing."""
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .engine_errors import WatermarkError

_OOXML = {".docx", ".xlsx", ".pptx", ".dotx", ".xltx", ".potx"}
_OLE_HEADER = bytes.fromhex("d0cf11e0a1b11ae1")
_PROTECTION = {"workbookProtection", "sheetProtection", "modifyVerifier",
               "documentProtection", "writeProtection", "fileSharing"}
_TRUE = {"1", "true", "on"}


def check_office(src: Path) -> None:
    if src.suffix.lower() not in _OOXML:
        return
    with src.open("rb") as stream:
        if stream.read(8) == _OLE_HEADER:
            raise WatermarkError("protected_document", "Encrypted or legacy office package")
    try:
        with zipfile.ZipFile(src) as archive:
            names = archive.namelist()
            if any(n.lower().startswith("_xmlsignatures/") for n in names):
                raise WatermarkError("signed_document", "Signed Office document")
            if any(n.lower().endswith("vbaproject.bin") for n in names):
                raise WatermarkError("protected_document", "Macro-enabled Office document")
            for name in names:
                low = name.lower()
                if not (low in {"word/settings.xml", "xl/workbook.xml", "ppt/presentation.xml"}
                        or (low.startswith("xl/worksheets/") and low.endswith(".xml"))):
                    continue
                # XML preflight should not inflate arbitrary package parts without bound.
                if archive.getinfo(name).file_size > 32 * 1024 * 1024:
                    raise WatermarkError("protected_document", "Office protection preflight exceeds limit")
                root = ET.fromstring(archive.read(name))
                for el in root.iter():
                    tag = el.tag.rsplit("}", 1)[-1]
                    if tag not in _PROTECTION:
                        continue
                    attrs = {k.rsplit("}", 1)[-1]: v.lower() for k, v in el.attrib.items()}
                    if tag == "workbookProtection":
                        # openpyxl writes an empty element for an ordinary unprotected workbook.
                        locks = {k for k in attrs if k.startswith("lock")}
                        if not any(attrs[k] in _TRUE for k in locks) and not any(
                                v for k, v in attrs.items() if k not in locks):
                            continue
                    if tag == "sheetProtection" and attrs.get("sheet", "0") not in _TRUE:
                        if not any(v for k, v in attrs.items() if "password" in k.lower() or "hash" in k.lower()):
                            continue
                    if tag == "documentProtection" and attrs.get("enforcement", "0") not in _TRUE:
                        continue
                    if tag == "fileSharing" and set(attrs) <= {"readOnlyRecommended", "userName"}:
                        if attrs.get("readOnlyRecommended", "0") not in _TRUE:
                            continue
                    raise WatermarkError("protected_document", "Office editing protection present")
    except (zipfile.BadZipFile, ET.ParseError, RuntimeError) as exc:
        raise WatermarkError("corrupt", "Invalid Office package") from exc
