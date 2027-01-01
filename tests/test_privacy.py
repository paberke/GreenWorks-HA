"""Datenschutz: keine persoenlichen Daten im Projekt, auch nicht verpackt.

Die Suchwerte sind erfunden und werden hier erst zusammengesetzt. Sonst wuerde
die Pruefung diese Datei selbst melden.
"""

import base64
import gzip
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
from urllib.parse import quote
import zlib

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load(ROOT / "tools" / "privacy_check.py")
sample = _load(ROOT / "tests" / "fixtures" / "make_sample_mower.py")

# Erfunden: Punkt mitten in der Nordsee
LAT, LON = 56 + 0.1234567, 3 + 0.7654321
LAT_E7, LON_E7 = round(LAT * 1e7), round(LON * 1e7)
SERIAL = 19 * 10**7 + 876543
PIN = sum((6000, 61))
MAIL = "@".join(("vor.nachname", "anbieter.invalid"))
SIM = "89" + "4902" * 4 + "1"


def _le(fmt: str, *values) -> str:
    return struct.pack("<" + fmt, *values).hex()


POSITION_HEX = "5a" + "0009" + _le("iiB", LAT_E7, LON_E7, 5)


def _kinds(text: str) -> set[str]:
    return {kind for _, kind in check.check_data(text.encode())}


# --- Das Projekt selbst -----------------------------------------------------------------

def test_project_has_no_findings():
    """Nur Datei, Zeile und Art ausgeben, nie den Wert."""
    findings = [
        f"{path.relative_to(ROOT)}:{line}: {kind}"
        for path in check.project_files()
        for line, kind in sorted(check.check_data(path.read_bytes()))
    ]
    assert not findings, "\n".join(findings)


def test_sample_is_exactly_the_generated_one():
    """Von Hand eingefuegte (echte) Werte fallen sofort auf."""
    same = sample.TARGET.read_text(encoding="utf-8") == sample.render()
    assert same, "sample_mower.json neu erzeugen: python tests/fixtures/make_sample_mower.py"


# --- Findet die Pruefung wirklich etwas? --------------------------------------------------

FINDINGS = {
    "position_json": json.dumps({"latitude": LAT, "longitude": LON}),
    "position_python": f"LAT, LON = {LAT:.7f}, {LON:.7f}",
    "position_pair": f"{LAT:.5f}, {LON:.5f}",
    "position_text_number": json.dumps({"latitude": f"{LAT:.6f}"}),
    "position_hex": json.dumps({"request_payload": POSITION_HEX}),
    "position_hex_upper": POSITION_HEX.upper(),
    "position_hex_full_command": "0007000f00106000A0" + "0c" + POSITION_HEX,
    "position_hex_unknown_head": "ab" + "cdef" + _le("ii", LAT_E7, LON_E7),
    "position_hex_big_endian": struct.pack(">ii", LAT_E7, LON_E7).hex(),
    "position_hex_double": _le("dd", LAT, LON),
    "pin_hex_security": "0c" + "0002" + _le("H", PIN),
    "pin_hex_start": "e40004" + "0000" + _le("H", PIN),
    "pin_hex_full_command": "0007000b00016000A005" + "0c" + "0002" + _le("H", PIN),
    "pin_named": f'"pin": "{PIN}"',
    "pin_constant": f"LOOP_CODE = {PIN:#x}",
    "serial_named": f'"serial_number": "{SERIAL}"',
    "serial_short": f'"sn": "AB{SERIAL}"',
    "serial_constant": f"SERIAL_NO = {SERIAL:#x}  # erfunden",
    "serial_hex_constant": f"WERT = {SERIAL:#x}",
    "serial_hex": "24" + "010e" + _le("I", SERIAL) + "640002",
    "production_time": f'"mower_production_time": {1_500_000_000 + 1234567}',
    "mail": f"Kontakt: {MAIL}",
    "sim": f'"230": "SIM {SIM}"',
    "ip": "host = " + ".".join(("192", "168", "77", "5")),
    "mac": ":".join(("a4", "5e", "60", "12", "9f", "0b")),
    "token": "gh" + "p_" + "Ab1" * 12,
    "hidden": "normal" + chr(0x200B) + "text",
}


@pytest.mark.parametrize("text", FINDINGS.values(), ids=FINDINGS.keys())
def test_finds_plain_and_hex(text):
    assert _kinds(text)


PACKED = {
    "base64": lambda t: base64.b64encode(t.encode()).decode(),
    "base64_url": lambda t: base64.urlsafe_b64encode(t.encode()).decode(),
    "base64_twice": lambda t: base64.b64encode(base64.b64encode(t.encode())).decode(),
    "hex_text": lambda t: t.encode().hex(),
    "gzip_base64": lambda t: base64.b64encode(gzip.compress(t.encode())).decode(),
    "zlib_hex": lambda t: zlib.compress(t.encode()).hex(),
    "percent": lambda t: quote(t, safe=""),
    "escaped": lambda t: "".join(f"\\x{b:02x}" for b in t.encode()),
    "json_in_json": lambda t: json.dumps({"34": json.dumps({"request": t})}),
}


@pytest.mark.parametrize("pack", PACKED.values(), ids=PACKED.keys())
@pytest.mark.parametrize("name", ["position_json", "position_hex", "pin_named", "serial_named", "mail"])
def test_finds_packed(pack, name):
    assert _kinds(f'wert = "{pack(FINDINGS[name])}"')


@pytest.mark.parametrize("sep", [" ", ":", "-"])
def test_finds_hex_with_separators(sep):
    assert _kinds(sep.join(POSITION_HEX[i:i + 2] for i in range(0, len(POSITION_HEX), 2)))


def test_finds_every_position_after_known_head():
    """Auch wenn die Breite zufaellig wie ein Teil des Kopfes anfaengt (0x19)."""
    lat = (LAT_E7 & ~0xFF) | 0x19
    assert _kinds("5a" + "0009" + _le("iiB", lat, LON_E7, 5)) == {"Position (Hex)"}


def test_finds_raw_command_in_base64():
    assert _kinds(base64.b64encode(bytes.fromhex(POSITION_HEX)).decode())


def test_finds_replaced_plain_value_with_real_hex():
    """Der Fehler bis 0.6.10: Klartext ersetzt, Hex daneben vergessen."""
    data = sample.build()
    data["datapoints"]["34"]["request"]["request_payload"] = POSITION_HEX
    assert _kinds(json.dumps(data, indent=1)) == {"Position (Hex)"}


# --- Keine Fehlalarme, keine Ausgabe von Werten ---------------------------------------------

@pytest.mark.parametrize("text", [
    sample.render(),
    'version = "0.6.10"  # getestet mit 2026.12.3',
    "ERROR_WRONG_PASSWORD = 4001007",
    '"requirements": ["GreenWorks==0.0.2.2"]',
    "PIN = 1234",
    "test@example.org 192.0.2.17",
    "0007000d003a6000A007e4000400000000",
    "https://github.com/example/example/issues/1#issuecomment-1234567890",
])
def test_allowed(text):
    assert _kinds(text) == set()


HEX_COMMAND = "5a000919" + _le("ii", LAT_E7, LON_E7)
TRICKS = {
    "two_literals": f'x = "{HEX_COMMAND[:10]}" "{HEX_COMMAND[10:]}"',
    "plus": f"x = '{HEX_COMMAND[:10]}' + '{HEX_COMMAND[10:]}'",
    "two_lines": f'x = ("{HEX_COMMAND[:10]}"\n     "{HEX_COMMAND[10:]}")',
    "byte_list": "x = [" + ", ".join(f"0x{b:02x}" for b in bytes.fromhex(HEX_COMMAND)) + "]",
    "unicode_escape": '{"pi' + "\\u006e" + f'": {PIN}}}',
    "unicode_braces": "pi" + "\\u{6e}" + ": " + str(PIN),
    "html": "pi&#110;: " + str(PIN),
    "wide_digits": "pin: " + "".join(chr(0xFF10 + int(c)) for c in str(PIN)),
    "hidden_inside": "pi" + chr(0x200B) + f"n: {PIN}",
    "leading_zero": "pin = " + '"{:04d}"'.format(PIN % 100),
    "small": "pin = " + str(PIN % 100),
    "pin_short_hex": 'pin = "' + _le("H", PIN) + '"',
    "pin_short_base64": "x = " + base64.b64encode(str(PIN).encode()).decode(),
    "unknown_field": f'"foo_bar": {SERIAL}',
    "german_field": f"Seriennummer: {SERIAL}",
}


@pytest.mark.parametrize("text", TRICKS.values(), ids=TRICKS.keys())
def test_finds_split_and_escaped(text):
    assert check.check_data(text.encode())


def test_history_checks_texts_and_names(tmp_path, monkeypatch, capsys):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c",
                        "user.email=t@example.org", "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "a.txt").write_text("harmlos", encoding="utf-8")
    git("add", "a.txt")
    git("commit", "-q", "-m", "erster Stand")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.main(["--history"]) == 0
    git("commit", "-q", "--allow-empty", "-m", "pin" + ": " + str(PIN))
    capsys.readouterr()
    assert check.main(["--history"]) == 1
    output = capsys.readouterr().out
    assert "Commit-Text" in output and str(PIN) not in output


def test_output_never_contains_the_value(tmp_path, capsys):
    target = tmp_path / "fund.txt"
    target.write_text("\n".join(FINDINGS.values()), encoding="utf-8")
    assert check.main([str(target)]) == 1
    out = capsys.readouterr().out
    for value in (str(SERIAL), str(PIN), MAIL, SIM, POSITION_HEX, f"{LAT:.5f}", f"{LON:.5f}",
                  f"{SERIAL:x}", str(tmp_path)):
        assert (value in out) is False, "Ausgabe enthaelt einen Suchwert"
    assert "fund.txt:1: Position" in out


def test_exit_codes(tmp_path, capsys):
    clean = tmp_path / "sauber.txt"
    clean.write_text("nichts", encoding="utf-8")
    assert check.main([str(clean)]) == 0
    assert check.main([str(tmp_path / "fehlt.txt")]) == 2
    assert "fehlt" not in capsys.readouterr().out


# --- Eigene echte Werte (Datei ausserhalb des Projekts) ---------------------------------------

def test_private_values(tmp_path, monkeypatch, capsys):
    secret = tmp_path / "werte.txt"
    secret.write_text(f"# Kommentar\nlatitude={LAT:.7f}\nlongitude={LON:.7f}\npin={PIN}\n"
                      f"serial={SERIAL}\nname=Testname Lang\n", encoding="utf-8")
    monkeypatch.setenv(check.PRIVATE_ENV, str(secret))
    name = "Testname Lang"
    texts = [
        f"x = {LAT:.4f}", _le("i", LAT_E7), struct.pack(">i", LON_E7).hex(), f"{PIN:#x}",
        "0c" + "0002" + _le("H", PIN), str(SERIAL), _le("I", SERIAL), f"{SERIAL:#x}",
        name, base64.b64encode(f"ab{name}cd".encode()).decode(),
    ]
    for number, text in enumerate(texts):
        target = tmp_path / f"{number}.txt"
        target.write_text(text, encoding="utf-8")
        assert check.main([str(target)]) == 1, number
        assert "eigener Wert" in capsys.readouterr().out, number


def test_private_values_must_stay_outside(monkeypatch, capsys):
    monkeypatch.setenv(check.PRIVATE_ENV, str(ROOT / "README.md"))
    assert check.main([]) == 2
    assert "ValueError" in capsys.readouterr().out


# --- Bilder und andere Dateien ------------------------------------------------------------

def _png(*chunks: tuple[bytes, bytes]) -> bytes:
    data = b"\x89PNG\r\n\x1a\n"
    for kind, body in (*chunks, (b"IEND", b"")):
        data += struct.pack(">I4s", len(body), kind) + body + b"\0\0\0\0"
    return data


def test_images_and_binaries():
    exif = b"II*\0" + struct.pack("<IHHHII", 8, 1, 0x8825, 4, 1, 26)
    harmless = b"II*\0" + struct.pack("<IHHHII", 8, 1, 0x0112, 3, 1, 1)
    assert check.check_data(_png((b"eXIf", harmless))) == set()
    assert check.check_data(_png((b"eXIf", exif)))
    assert check.check_data(_png((b"eXIf", b"kaputt")))
    assert check.check_data(_png((b"tEXt", f"Comment\0{MAIL}".encode())))
    assert check.check_data(_png((b"zTXt", b"x")))
    assert check.check_data(_png() + b"versteckt")
    assert check.check_data(b"\0\x01\x02\xff")
    assert check.check_data(b"PK\x03\x04\0\0\0\0")
