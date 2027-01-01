# Tests

Automatische Tests der Integration mit nachgestellten Antworten der Greenworks-Cloud.
Die Beispieldaten in `fixtures/sample_mower.json` sind **komplett erfunden**. Sie werden von
`fixtures/make_sample_mower.py` erzeugt, Klartext und Hex-Rohdaten immer aus demselben Wert.
Nie Antworten der echten Cloud hineinkopieren, auch nicht „anonymisiert“: In den Hex-Feldern
stehen dieselben Angaben noch einmal (Position, PIN, Seriennummer).

Vor jedem Hochladen prüft `python tools/privacy_check.py` alle Dateien auf persönliche Daten,
auch in Hex und Base64. Ausgegeben werden nur Datei, Zeile und Art des Fundes, nie der Wert.
Die Prüfung ist eine Hilfe, kein Beweis.

```bash
pip install pytest-homeassistant-custom-component
python -m pytest -q
```

Auf GitHub laufen die Tests bei jeder Änderung automatisch (siehe `.github/workflows/tests.yaml`).
