"""Datenschutzpruefung: sucht persoenliche Daten in allen Dateien des Projekts.

    python tools/privacy_check.py                 alle Dateien im Projekt
    python tools/privacy_check.py DATEI ...       nur diese Dateien
    python tools/privacy_check.py --history       zusaetzlich die ganze Git-Historie

Gesucht wird im Klartext und in Hex (beide Byte-Reihenfolgen), Base64,
Prozent-Schreibweise, \\x- und \\u-Folgen, Byte-Listen, geteilten Zeichenketten,
verschachteltem JSON und komprimierten Texten. Lange Zahlen werden immer
gemeldet, wenn sie nicht als erfunden eingetragen sind, egal wie das Feld heisst.
Mit --history auch Commit-Texte, Datei-, Zweig- und Tag-Namen.

Ausgegeben werden nur Datei, Zeile und Art des Fundes, NIE der Wert.
Ende-Code: 0 = nichts gefunden, 1 = Fund, 2 = Pruefung nicht moeglich.

Eigene echte Werte kann man zusaetzlich suchen lassen. Sie stehen in einer
Datei AUSSERHALB des Projekts, je Zeile "art=wert" (pin, serial, latitude,
longitude oder ein beliebiger Name). Den Pfad nennt die Umgebungsvariable
GREENWORKS_PRIVATE_VALUES.

Grenze: Kein Fund beweist nicht, dass eine Datei anonym ist.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Iterator
import html
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import unicodedata
from urllib.parse import unquote
import zlib

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_ENV = "GREENWORKS_PRIVATE_VALUES"
MAX_DEPTH = 3
MAX_UNPACKED = 1_000_000

# --- Erlaubte, erfundene Werte. Neue nur eintragen, wenn sie wirklich erfunden sind. ---
OK_POSITIONS = {(10.0, -30.0), (12.3456789, -34.5678901), (52.0, 8.0)}
OK_PINS = {0, 7, 42, 1234, 4711, 8357, 0x0BAD}
OK_NUMBERS = {0x12345678, 123456789, 987654321, 4711, 400000001, 1579046400}
# Lange Zahlen ohne Bezug zu einem Geraet: Zeitpunkte der Tests, Grenzwerte, Beispiele
OK_LONG = {
    0xFFFFFFFF, 2301020001,
    # Beispieldatei: erfundene Zeitpunkte 2019 bis 2021 (siehe make_sample_mower.py)
    1562483220, 1577836800, 1596874080, 1599642540, 1615788000, 1618042200, 1618928400,
    1619862300, 1620648000, 1621505700, 1621926300, 1622392200, 1622577600, 1622710800,
    # Tests: erfundene Zeitpunkte rund um den 1. Juni 2026, Startgrenze 1.1.2015
    1420070400, 1780077600, 1780314900, 1780317000, 1780383600, 1780470000, 1780569000,
}
# Befehle, die zufaellig nur aus Ziffern bestehen
OK_COMMANDS = {
    "09000900", "39010700", "39010700050601010207", "41010100", "43014700", "51001000",
    "53000100", "57000100", "9000050178002800", "78563412",
}
OK_PIN_TEXTS = {"0000", "0007", "0042"}
OK_SERIALS = {"1", "SN0000001", "SN0815471100", "SN9876543210", *map(str, OK_NUMBERS)}
OK_MAIL = re.compile(r"(?i)^noreply@anthropic\.com$|@users\.noreply\.github\.com$|@(?:[\w-]+\.)*example\.(?:org|com|net|de)$|^(?:t@e\.de|a@b\.de)$")
OK_IP = re.compile(r"^(?:0\.0\.0\.0|127\.|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.)")

# --- Muster im Klartext ------------------------------------------------------------------
MAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")
IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
MAC = re.compile(r"(?i)(?<![0-9a-f:-])[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}(?![0-9a-f:-])")
SIM = re.compile(r"(?<!\d)89\d{17,18}(?!\d)")
IMEI = re.compile(r"(?<!\d)\d{15}(?!\d)")
JWT = re.compile(r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}")
GITHUB = re.compile(r"\b(?:gh[pousr]_\w{30,}|github_pat_\w{30,})")
HIDDEN = re.compile("[\u200b\u200c\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069]")
NUMBER = r"-?(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?)"
# Name = Zahl / "name": "wert" - Name und Wert stehen nebeneinander
FIELD = re.compile(
    r"(?i)[\"']?\b([a-z_]*?(?:serial(?:_?(?:no|number))?|_sn|\bsn|pin(?:_?code)?|loop_code"
    r"|seriennummer|teilenummer|geraetenummer|device_?(?:id|number)|user_?id"
    r"|production(?:_time|_date)?|mower_pn|part_number|iccid|imei|imsi))[\"']?\s*(?::|=(?!=))\s*"
    rf"(?:[\"']([^\"'\n]{{1,60}})[\"']|({NUMBER}))"
)
LAT = re.compile(rf"(?i)[\"']?\b\w*(?:lat(?:itude)?|breitengrad)[\"']?\s*(?::|=(?!=))\s*[\"']?({NUMBER})")
LON = re.compile(rf"(?i)(?<!lat, )[\"']?\b\w*(?:lo?ng?(?:itude)?|laengengrad)[\"']?\s*(?::|=(?!=))\s*[\"']?({NUMBER})")
PAIR = re.compile(r"(?<![\w.])(-?\d{1,2}\.\d{4,})\s*[,;/ ]\s*(-?\d{1,3}\.\d{4,})(?![\w.])")
LONG_NUMBER = re.compile(r"(?<![\w.#/-])\d{8,}(?![\w.-])")
HEX_CONSTANT = re.compile(r"(?<![\w])0[xX]([0-9a-fA-F]{5,16})\b")

# --- Verpackte Daten ---------------------------------------------------------------------
HEX = re.compile(r"(?<![0-9A-Za-z])(?:0[xX])?((?:[0-9a-fA-F]{2}){5,})(?![0-9A-Za-z])")
HEX_SPACED = re.compile(r"(?<![0-9A-Za-z])(?:[0-9a-fA-F]{2}[ :,-]){5,}[0-9a-fA-F]{2}(?![0-9A-Za-z])")
HEX_ESCAPED = re.compile(r"(?:\\x[0-9a-fA-F]{2}){3,}")
BYTE_LIST = re.compile(r"(?:0[xX][0-9a-fA-F]{1,2}\s*,\s*){3,}0[xX][0-9a-fA-F]{1,2}\b")
SHORT_BASE64 = re.compile(r"(?<![\w+/=-])[A-Za-z0-9+/_-]{6,11}={1,2}(?![\w+/=-])")
ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})|\\u\{([0-9a-fA-F]{1,6})\}|\\U([0-9a-fA-F]{8})")
# "0007" "0009" oder "0007" + "0009": geteilte Zeichenketten zusammensetzen
SPLIT = re.compile(r"([\"'])[ \t]*\+?[ \t]*[rbfRBF]{0,2}\1")
SPLIT_LINES = re.compile(r"([\"'])[ \t]*[+\\]?[ \t]*\r?\n[ \t]*\+?[ \t]*[rbfRBF]{0,2}\1")
BASE64 = re.compile(r"(?<![\w+/=-])[A-Za-z0-9+/_-]{12,}={0,2}(?![\w+/=-])")
PERCENT = re.compile(r"(?:%[0-9a-fA-F]{2})")

# Befehle, hinter denen die PIN oder ein Code steht (2 Byte, niedriges zuerst)
PIN_HEADS = ("0c0002", "e400040000", "040004ffff", "280002")
# Antworten/Meldungen mit Position: Kopf -> Abstand bis zur Breite in Byte
POSITION_HEADS = {"5a000919": 4, "5a0009": 3, "09000900": 4}
# Meldungen mit Seriennummer: Kopf -> Abstaende der 4-Byte-Werte
SERIAL_HEADS = {"24010e": (3,), "3d0033": (3, 7)}
# Bekannte Befehle ohne Ort. Nur hier entfaellt die Suche nach zufaelligen
# Koordinatenpaaren, jeder andere Hex-Text wird vollstaendig durchsucht.
HARMLESS_HEADS = (
    "400146", "430147", "8500", "7d0015", "220112", "510010", "52000a", "560016",
    "91001a", "93001a", "95001a", "3b011a", "8b0007", "8d0007", "390107", "45000b", "47000b",
    "4d0104", "8c0104",
)
# Erfundener Produktschluessel der Tests, oeffentliche Firmenkennung der App
OK_HEX = {"00112233445566778899aabbccddeeff", "100fa2b00b622800"}
COMMAND_HEAD = re.compile(r"(?i)^0007[0-9a-f]{12}a0[0-9a-f]{2}", re.ASCII)


def _num(text: str) -> float | None:
    try:
        return float(int(text, 16)) if text.lower().lstrip("-").startswith("0x") else float(text)
    except ValueError:
        return None


def _pin_ok(value: str, quoted: bool) -> bool:
    """Erfundene PIN? Auch fuehrende Nullen, kleine Zahlen und verpackte Werte."""
    value = value.strip()
    parsed = _num(value)
    if parsed is not None:
        if quoted and re.fullmatch(r"0\d+", value):
            return value in OK_PIN_TEXTS
        return int(parsed) in OK_PINS
    if re.fullmatch(r"(?:[0-9a-fA-F]{2}){2,4}", value) and any(c.isdigit() for c in value):
        return int.from_bytes(bytes.fromhex(value), "little") in OK_PINS
    return not SHORT_BASE64.fullmatch(value)


def _position_ok(lat: float, lon: float) -> bool:
    return any(abs(lat - a) < 1e-6 and abs(lon - b) < 1e-6 for a, b in OK_POSITIONS)


def _in_europe(lat: float, lon: float) -> bool:
    return 35 <= lat <= 72 and -11 <= lon <= 32


def _check_bytes(data: bytes) -> Iterator[str]:
    """Binaere Daten: bekannte Befehle genau, sonst nach einem Koordinatenpaar suchen."""
    text = data.hex()
    if text in OK_HEX:
        return
    if COMMAND_HEAD.match(text):
        text = text[20:]
        data = data[10:]
    for head in PIN_HEADS:
        if text.startswith(head) and len(text) >= len(head) + 4:
            value = int.from_bytes(bytes.fromhex(text[len(head):len(head) + 4]), "little")
            if value not in OK_PINS:
                yield "PIN oder Code (Hex)"
    for head, offsets in SERIAL_HEADS.items():
        if text.startswith(head):
            for offset in offsets:
                part = data[offset:offset + 4]
                if len(part) == 4 and int.from_bytes(part, "little") not in OK_NUMBERS:
                    yield "Seriennummer oder Fertigungszeit (Hex)"
    # Kurze Koepfe stecken in laengeren: alle passenden Abstaende ansehen
    offsets = [off for head, off in POSITION_HEADS.items() if text.startswith(head)]
    pairs = [
        tuple(v / 1e7 for v in struct.unpack_from("<ii", data, off))
        for off in offsets
        if len(data) >= off + 8
    ]
    if pairs:
        valid = [(a, b) for a, b in pairs if abs(a) <= 90 and abs(b) <= 180 and (a or b)]
        if valid and not any(_position_ok(a, b) for a, b in valid):
            yield "Position (Hex)"
        return
    if text.startswith(HARMLESS_HEADS):
        return
    # Unbekannter Aufbau: Paare wie 7 Nachkommastellen in beiden Byte-Reihenfolgen,
    # dazu Gleitkommazahlen. Nur Europa, sonst gibt es zu viele Zufallstreffer.
    for offset in range(len(data) - 7):
        for order in "<>":
            lat, lon = (v / 1e7 for v in struct.unpack_from(order + "ii", data, offset))
            if _in_europe(lat, lon) and not _position_ok(lat, lon):
                yield "moegliche Position (Hex)"
                return
    for offset in range(len(data) - 15):
        for order in "<>":
            lat, lon = struct.unpack_from(order + "dd", data, offset)
            if _in_europe(lat, lon) and abs(lon) > 1e-3 and not _position_ok(lat, lon):
                yield "moegliche Position (Hex)"
                return


def _readable(data: bytes) -> str | None:
    """Entpackte Bytes als Text, wenn es wirklich Text ist."""
    if data[:2] == b"\x1f\x8b" or data[:1] == b"\x78":
        try:
            data = zlib.decompressobj(47).decompress(data, MAX_UNPACKED)
        except zlib.error:
            pass
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    good = sum(ch.isprintable() or ch in "\r\n\t" for ch in text)
    return text if len(text) >= 4 and good == len(text) else None


def _check_plain(text: str) -> Iterator[str]:
    for match in MAIL.finditer(text):
        if not OK_MAIL.search(match[0]):
            yield "E-Mail-Adresse"
    for match in IPV4.finditer(text):
        version = re.search(
            r"(?i)(?:version[\"']?\s*[:=]\s*[\"']?|[=<>~]=)$", text[:match.start()]
        )
        if version or any(int(p) > 255 for p in match[0].split(".")) or OK_IP.match(match[0]):
            continue
        yield "IP-Adresse"
    if MAC.search(text):
        yield "MAC-Adresse"
    for match in SIM.finditer(text):
        if match[0][4:].strip("0"):
            yield "SIM-Nummer"
    for match in IMEI.finditer(text):
        digits = [int(c) for c in match[0]]
        total = sum(d if i % 2 == 0 else sum(divmod(2 * d, 10)) for i, d in enumerate(digits))
        if total % 10 == 0 and len(set(digits)) > 2:
            yield "IMEI"
    if JWT.search(text) or GITHUB.search(text):
        yield "Zugangsschluessel"
    if HIDDEN.search(text):
        yield "unsichtbare Zeichen"
    for match in FIELD.finditer(text):
        name, quoted, number = match[1].lower(), match[2], match[3]
        value = quoted if quoted is not None else number
        parsed = _num(value)
        if "pin" in name or "loop_code" in name:
            if not _pin_ok(value, quoted is not None):
                yield "PIN oder Code"
        elif any(ch.isdigit() for ch in value):
            unknown = parsed is None or (parsed >= 1000 and int(parsed) not in OK_NUMBERS)
            if value not in OK_SERIALS and unknown:
                yield "Seriennummer oder Geraetedaten"
    lats = [v for m in LAT.finditer(text) if (v := _num(m[1])) is not None]
    lons = [v for m in LON.finditer(text) if (v := _num(m[1])) is not None]
    for match in LONG_NUMBER.finditer(text):
        # Hex-Befehle aus lauter Ziffern prueft check_text genauer
        if match[0] in OK_COMMANDS or match[0].startswith("0007") or SIM.fullmatch(match[0]) and not match[0][4:].strip("0"):
            continue
        number = int(match[0])
        if number not in OK_NUMBERS and number not in OK_LONG and number % 100_000:
            yield "lange Zahl, nicht als erfunden eingetragen"
    for value in lats:
        if value and abs(value) <= 90 and not any(abs(value - a) < 1e-6 for a, _ in OK_POSITIONS):
            yield "Position"
    for value in lons:
        if value and abs(value) <= 180 and not any(abs(value - b) < 1e-6 for _, b in OK_POSITIONS):
            yield "Position"
    for match in PAIR.finditer(text):
        lat, lon = float(match[1]), float(match[2])
        if abs(lat) <= 90 and abs(lon) <= 180 and not _position_ok(lat, lon):
            yield "Position"


def _unescape(match: re.Match[str]) -> str:
    code = int(match[1] or match[2] or match[3], 16)
    return chr(code) if code <= sys.maxunicode else match[0]


def check_text(text: str, depth: int = 0) -> set[str]:
    """Alle Arten von Funden in einem Text (meist einer Zeile)."""
    found = set(_check_plain(text))
    for match in HEX_CONSTANT.finditer(text):
        value = int(match[1], 16)
        if value not in OK_NUMBERS and value != 0xFFFFFFFF:
            found.add("ungeklaerte Hex-Zahl")
    chunks = [bytes.fromhex(m[1]) for m in HEX.finditer(text)]
    chunks += [bytes.fromhex(re.sub(r"[ :,-]", "", m[0])) for m in HEX_SPACED.finditer(text)]
    chunks += [bytes.fromhex(m[0].replace("\\x", "")) for m in HEX_ESCAPED.finditer(text)]
    chunks += [bytes(int(v, 16) for v in re.findall(r"0[xX]([0-9a-fA-F]{1,2})", m[0]))
               for m in BYTE_LIST.finditer(text)]
    for match in SHORT_BASE64.finditer(text):
        try:
            short = base64.b64decode(match[0].replace("-", "+").replace("_", "/"), validate=True)
        except (binascii.Error, ValueError):
            continue
        if re.fullmatch(rb"\d{4,8}", short) and int(short) not in OK_PINS | OK_NUMBERS:
            found.add("verpackte Zahl")
    for match in BASE64.finditer(text):
        raw = match[0].rstrip("=").replace("-", "+").replace("_", "/")
        if re.fullmatch(r"[0-9a-fA-F]+", raw) or len(raw) % 4 == 1:
            continue
        try:
            data = base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True)
        except (binascii.Error, ValueError):
            continue
        # Nur Text oder ein bekannter Befehl zaehlt: Woerter sehen oft wie Base64 aus
        known = (*PIN_HEADS, *POSITION_HEADS, *SERIAL_HEADS, "0007")
        if _readable(data) is not None or data.hex().startswith(known):
            chunks.append(data)
    for data in chunks:
        found.update(_check_bytes(data))
        if depth < MAX_DEPTH and (inner := _readable(data)) is not None:
            found.update(check_text(inner, depth + 1))
    if depth < MAX_DEPTH:
        plain = text.replace('\\"', '"').replace("\\/", "/")
        if PERCENT.search(plain):
            plain = unquote(plain)
        plain = ESCAPE.sub(_unescape, html.unescape(plain))
        plain = HIDDEN.sub("", unicodedata.normalize("NFKC", plain))
        for variant in {plain, SPLIT.sub("", plain)} - {text}:
            found.update(check_text(variant, depth + 1))
    return found


# --- Eigene echte Werte -------------------------------------------------------------------

def private_patterns(path: Path) -> list[tuple[str, re.Pattern[str]]]:
    """Aus echten Werten alle ueblichen Schreibweisen bilden (bleibt nur im Speicher)."""
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Die Datei mit echten Werten darf nicht im Projekt liegen")
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        kind, _, value = line.strip().partition("=")
        kind, value = kind.strip().lower(), value.strip()
        if not value or kind.startswith("#"):
            continue
        forms: set[str] = set()
        number = _num(value)
        if kind in ("latitude", "longitude") and number is not None:
            # 3 Nachkommastellen sind rund 100 Meter
            forms.add(r"(?<![\d.])" + re.escape(f"{int(number * 1000) / 1000:.3f}"))
            for scale in (1e5, 1e6, 1e7):
                # letzte Stellen duerfen abweichen: nur die oberen 3 Byte vergleichen
                raw = struct.pack(">i", int(number * scale))[:3]
                if scale == 1e7:
                    forms |= {raw.hex(), "[0-9a-f]{2}" + raw[::-1].hex()}
                forms.add(r"(?<!\d)" + str(abs(int(number * scale)))[:-2] + r"\d\d(?!\d)")
        elif kind == "pin" and number is not None:
            low = struct.pack("<H", int(number)).hex()
            forms |= {"(?:" + "|".join(PIN_HEADS) + ")" + low, rf"0x0*{int(number):x}\b",
                      rf"(?<![\w.]){re.escape(value)}(?![\w.])"}
        else:
            forms.add(re.escape(value.lower()))
            digits = re.sub(r"\D", "", value)
            if len(digits) >= 6:
                whole = int(digits)
                size = max(4, (whole.bit_length() + 7) // 8)
                forms |= {digits, whole.to_bytes(size, "little").hex(),
                          whole.to_bytes(size, "big").hex(), rf"0x0*{whole:x}\b"}
        for shift in range(3):
            code = base64.b64encode(b"\0" * shift + value.encode()).decode().rstrip("=")
            core = code[(0, 2, 3)[shift]:-1]
            if len(core) >= 6:
                forms.add(re.escape(core.lower()))
        result.append((f"eigener Wert ({kind})", re.compile("|".join(sorted(forms)))))
    return result


# --- Dateien ------------------------------------------------------------------------------

# EXIF-Angaben, die auf Ort, Geraet, Person oder Zeit hinweisen
EXIF_PRIVATE = {0x8825, 0x010F, 0x0110, 0x0131, 0x0132, 0x013B, 0x9003, 0x9004, 0xA420, 0xA430,
                0xA431, 0xA435}


def _check_exif(data: bytes) -> bool:
    """Steht im ersten Verzeichnis oder im EXIF-Teil etwas Persoenliches?"""
    try:
        order = {b"MM": ">", b"II": "<"}[data[:2]]
        todo, seen = [struct.unpack_from(order + "I", data, 4)[0]], set()
        while todo:
            start = todo.pop()
            if start in seen:
                continue
            seen.add(start)
            for i in range(struct.unpack_from(order + "H", data, start)[0]):
                tag, _, _, value = struct.unpack_from(order + "HHII", data, start + 2 + 12 * i)
                if tag in EXIF_PRIVATE:
                    return True
                if tag == 0x8769:
                    todo.append(value)
    except (KeyError, struct.error):
        return True  # nicht lesbar: lieber melden
    return False


def _check_png(data: bytes) -> set[str]:
    offset, found = 8, set()
    while offset + 8 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        body = data[offset + 8:offset + 8 + size]
        if kind == b"eXIf" and _check_exif(body):
            found.add("persoenliche Zusatzangaben im Bild")
        elif kind == b"zTXt":
            found.add("gepackter Text im Bild")
        elif kind in (b"tEXt", b"iTXt"):
            text = body.decode("utf-8", "replace").replace("\0", "\n")
            found.update(f"{k} (im Bild)" for line in text.splitlines() for k in check_text(line))
        elif kind == b"IEND" and len(data) > offset + size + 12:
            found.add("Daten hinter dem Bildende")
        offset += size + 12
    return found


def check_data(data: bytes, private: list[tuple[str, re.Pattern[str]]] | None = None
               ) -> set[tuple[int, str]]:
    """Inhalt einer Datei pruefen: (Zeile, Art), Zeile 0 = ganze Datei."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {(0, kind) for kind in _check_png(data)}
    for bom, name in ((b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"), (b"\xef\xbb\xbf", "utf-8-sig")):
        if data.startswith(bom):
            break
    else:
        name = "utf-8"
    try:
        text = data.decode(name)
    except UnicodeDecodeError:
        return {(0, "Binaerdatei, nicht pruefbar")}
    if "\0" in text:
        return {(0, "Binaerdatei, nicht pruefbar")}
    found: set[tuple[int, str]] = set()
    for number, line in enumerate(text.splitlines(), 1):
        found |= {(number, kind) for kind in check_text(line)}
        for kind, pattern in private or ():
            if pattern.search(line.lower()):
                found.add((number, kind))
    # Ueber mehrere Zeilen verteilte Zeichenketten: Zeile 0, weil nicht genau zuzuordnen
    joined = SPLIT_LINES.sub("", text)
    if joined != text:
        known = {kind for _, kind in found}
        for line in joined.splitlines():
            kinds = check_text(line) | {k for k, pattern in private or () if pattern.search(line.lower())}
            found |= {(0, kind) for kind in kinds - known}
    return found


def _git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def project_files() -> list[Path]:
    """Versionierte und neue Dateien, ohne das, was .gitignore ausschliesst."""
    try:
        names = _git("ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0")
        return sorted(p for n in set(names) if n and (p := ROOT / n).is_file())
    except (OSError, subprocess.CalledProcessError):
        skip = {".git", "__pycache__", ".venv", "venv"}
        return sorted(p for p in ROOT.rglob("*") if p.is_file() and not skip & set(p.parts))


def history_blobs() -> Iterator[tuple[str, bytes]]:
    seen = set()
    for line in _git("rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines():
        sha, _, name = line.partition(" ")
        if name and sha not in seen and _git("cat-file", "-t", sha).strip() == b"blob":
            seen.add(sha)
            yield f"{name} (Stand {sha[:8]})", _git("cat-file", "blob", sha)


def history_texts() -> Iterator[tuple[str, bytes]]:
    """Commit-Texte, Tag-Texte und alle Namen. Autoren sind nicht enthalten."""
    for sha in _git("rev-list", "--all").decode().split():
        yield f"Commit-Text {sha[:8]}", _git("show", "-s", "--format=%B", sha)
    yield "Namen der Zweige und Tags", _git("for-each-ref", "--format=%(refname)%0a%(contents)")
    names = {line.partition(" ")[2] for line in
             _git("rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines()}
    yield "Dateinamen", "\n".join(sorted(names)).encode()


def main(argv: list[str]) -> int:
    history = "--history" in argv
    paths = [Path(a) for a in argv if a != "--history"]
    private = []
    if os.environ.get(PRIVATE_ENV):
        try:
            private = private_patterns(Path(os.environ[PRIVATE_ENV]))
        except (OSError, ValueError) as err:
            print(f"Pruefung nicht moeglich: {type(err).__name__}")
            return 2
    hits = count = 0

    def report(name: str, data: bytes) -> None:
        nonlocal hits, count
        count += 1
        for line, kind in sorted(check_data(data, private)):
            hits += 1
            print(f"{name}:{line}: {kind}")

    for path in paths or project_files():
        try:
            data = path.read_bytes()
        except OSError as err:
            print(f"Pruefung nicht moeglich: {type(err).__name__}")
            return 2
        name = path.resolve()
        report(str(name.relative_to(ROOT)) if name.is_relative_to(ROOT) else path.name, data)
    if history:
        try:
            for source in (history_blobs, history_texts):
                for name, data in source():
                    report(name, data)
        except (OSError, subprocess.CalledProcessError) as err:
            print(f"Historie nicht pruefbar: {type(err).__name__}")
            return 2
    print(f"{count} Dateien geprueft, {hits} Funde")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
