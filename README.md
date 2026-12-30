# Galaxy Fit SM-R370 wiederherstellen

**Nur R370XXU0ATD2 → R370XXU0ATI1.** Ein bereits aktualisiertes Band braucht keinen weiteren Flash. Das Verfahren setzt ein startfähiges Band mit erreichbarem Bluetooth-Update-Dienst voraus. Es hilft weder bei ausgefallenem Funk noch bei völlig leerem Akku. Andere Modelle und Firmwarestände sind ausgeschlossen.

Im dokumentierten Fall startete das Band mit Logo und Vibration. Zwei Telefone sahen es, die Kopplung scheiterte. Ein Mac übertrug beide Images per Bluetooth LE. Nach dem Neustart lieferte das Gerät über GATT 2A26 die Version R370XXU0ATI1. Die Funktion wurde anschließend bestätigt.

| Variante | Stand |
|---|---|
| [Swift für macOS](macOS/Transfer.swift) | Erfolgreicher Ablauf auf einem Gerät. Persönliche Kennung durch XXXX ersetzt und Protokollausgabe anonymisiert. |
| [Python mit Bleak](fit.py) | Für Windows, macOS und Linux entwickelt. Vollständige Offline-Simulation mit der Originaldatei unter macOS. Keine Hardwarefreigabe für diesen Port. |

## Vor dem Start

Samsung-Support und reguläres Update bevorzugen. Dieses unabhängige Verfahren kann Daten löschen oder das Band dauerhaft unbrauchbar machen. Vorher sichern, soweit möglich. TI1 entfernt laut Samsung die Widgets für Kalorien und Koffein. Nur am eigenen oder ausdrücklich freigegebenen Gerät arbeiten.

Band voll laden und in der Ladeschale neben dem Rechner lassen. Der Akkustand wird nicht geprüft. Rechner ans Netz anschließen, Ruhezustand abschalten, konkurrierende Apps schließen und Bluetooth an anderen gekoppelten Geräten ausschalten. Nur einen Client starten. Mindestens 30 Minuten einplanen.

## Firmware beschaffen

Das Repository enthält keine Samsung-Dateien. Die eigene rechtmäßig bezogene Sicherung verwenden oder die [Samsung-Versionsliste](https://wsu-dms.samsungdm.com/common/support/firmware/downloadUrlList.do?prd_mdl_name=OFFICIAL-SM-R370-FW&loc=global) prüfen. Der [damalige Samsung-Download](https://wsu-dms.samsungdm.com/file/download?XmlIdx=210&file=OFFICIAL-SM-R370-TI1-FW.zip) kann sich ändern oder entfallen. ZIP unverändert unter dem Originalnamen bereithalten. Keine Ersatzdatei durch Ändern der Prüfsummen zulassen.

SHA-256 des archivierten ZIP mit 22.544.933 Bytes

```text
d9ef7fab70e1efc5d3da35502d0b9908943f3b09d20e2af7bef5cc0727d11aab
```

Der lokal ermittelte Vergleichswert prüft Übereinstimmung mit dem verwendeten Download. Er ersetzt keine Herstellersignatur.

## Python ab 3.11

Im Projektordner eine virtuelle Umgebung einrichten. Für die Beispiele das ZIP hierhin kopieren. Der Dateipfad darf auch außerhalb des Projekts liegen.

macOS und Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Falls die Aktivierung gesperrt ist, direkt `.\.venv\Scripts\python.exe` anstelle von `python` verwenden. Bluetooth LE und GATT werden benötigt. Unter macOS dem Terminal Bluetooth erlauben, unter Linux aktuelles BlueZ mit D-Bus verwenden, unter Windows den Bluetooth-Adapter aktivieren.

### 1. Dateien und Gerät prüfen

```sh
python fit.py verify --zip OFFICIAL-SM-R370-TI1-FW.zip
python fit.py check --id ABCD
```

ABCD überall durch die vier Hex-Zeichen des eigenen Bandes ersetzen. Die Zeichen in Klammern im Bluetooth-Namen dienen zur Auswahl. Sie authentifizieren kein Gerät. Bei unklarer Zuordnung abbrechen. **verify** läuft offline ohne Bleak. **check** liest Modell und Version. Bei TI1 hier aufhören. Nur bei eindeutigem SM-R370 mit ATD2 fortfahren.

### 2. Bewusst freigeben

```sh
python fit.py flash --id ABCD --zip OFFICIAL-SM-R370-TI1-FW.zip
```

Erst nach Prüfung der Risiken `FLASH ABCD` mit eigener Kennung eingeben. Das Programm prüft zusätzlich Signalstärke, Dienst, GATT-Eigenschaften, Status, Paketgröße und erneut die Version. Ab jetzt Verbindung und Stromversorgung aufrechterhalten. Fortschrittswerte zählen bestätigte Blöcke.

### 3. Ergebnis nach Neustart lesen

```sh
python fit.py check --id ABCD
```

Erfolg erst bei **R370XXU0ATI1** und funktionierendem Band annehmen. Beim abschließenden Neustart kann Bluetooth abbrechen. Bei einem früheren Abbruch Band weiter versorgen, Status und letzte Bestätigung lokal festhalten und nur lesend prüfen. Kein automatischer Wiederholungsversuch. Bei unklarem Zwischenstand Samsung-Service kontaktieren. Bei zu kleiner Paketgröße anderen BLE-Adapter oder Treiber prüfen. Keine Grenzwerte herabsetzen.

## Referenzlauf und Tests

| Reihenfolge | Bytes inkl. XOR | Blöcke | Pakete | Bestätigung nach Start |
|---|---:|---:|---:|---:|
| Ressourcen | 20.889.822 | 4.281 | 85.615 | 939,22 s |
| Programm | 1.654.849 | 340 | 6.783 | 1.001,95 s |

Der Swift-Lauf forderte nach 1.005,11 Sekunden den Neustart an. Das entspricht insgesamt rund 22,4 kB/s. Der Port erwartet beim Start jedes Images den beobachteten Status 0x10. Das Original akzeptiert zusätzlich 0x01. Der Port wartet nach jeweils bis zu 20 Paketen à 244 Bytes auf Status 0x02 und prüft auch den Imageabschluss. Fehlende Bestätigung führt zum Zeitlimit.

```sh
python -m unittest -v
```

Für den vollständigen vierten Test vorher unter macOS/Linux `export FIT_ARCHIVE=OFFICIAL-SM-R370-TI1-FW.zip` oder unter PowerShell `$env:FIT_ARCHIVE="OFFICIAL-SM-R370-TI1-FW.zip"` setzen. Das simulierte Band prüft Paketgrenzen, Befehlsfolge und die Hashwerte beider empfangenen Datenströme. Es simuliert weder Funkstörungen noch die Flusskontrolle des Betriebssystems.

Die Python-Version verwendet Speicheransichten für die Pakete und vorberechnete XOR-Bytes für exakt diese Images. SHA-256 prüft beide fertigen Datenströme. Lokaler Vergleich mit CPython 3.14 unter macOS, Median aus drei Läufen mit warmem Dateicache, für `fit.load(path)` rund 18 ms, mit zusätzlichem `functools.reduce(operator.xor, image, 0)` je Image rund 188 ms. Daraus lässt sich keine kürzere Funkdauer ableiten.

## Swift-Referenz auf dem Mac

Mit Xcode Command Line Tools in einer separaten Arbeitskopie alle XXXX in macOS/Transfer.swift durch die eigene vierstellige Kennung ersetzen. Diese Änderung lokal halten. ZIP vorher mit verify prüfen. Im Projektordner ausführen.

```sh
mkdir -p Transfer.app/Contents/MacOS
cp macOS/Info.plist Transfer.app/Contents/
swiftc -O macOS/Transfer.swift -o Transfer.app/Contents/MacOS/Transfer
codesign --force --sign - Transfer.app
unzip OFFICIAL-SM-R370-TI1-FW.zip '*.img'
open -n Transfer.app --args --check-link
```

Beide IMG-Dateien müssen direkt neben Transfer.app liegen. In transfer.log auf erfolgreiche Prüfungen bis „notification enabled“ und Ende des Testlaufs warten. Der Test aktiviert Meldungen, sendet keine Images und endet per Timer. Protokoll vor jedem neuen Start sichern. Nur nach bewusster Freigabe und mit der eingesetzten Kennung statt ABCD den echten Transfer über `open -n Transfer.app --args --apply-ABCD-TI1` auslösen. Nach Neustart mit dem Python-Befehl check kontrollieren. Swift erwartet beim Start immer ATD2.

## Quellen und Rechte

- [Samsung-Modellseite](https://www.samsung.com/de/support/model/SM-R370NZSADBT/) und oben verlinktes Firmwaremanifest für Modell und Herstellerdatei.
- [Samsung Galaxy Fit Plugin](https://play.google.com/store/apps/details?id=com.samsung.android.modenplugin), Version 2.2.06.24022741N, zur Interoperabilität untersucht. Die konkreten Transferwerte stammen aus der Untersuchung und dem eigenen Referenzlauf. Weder Plugin noch dekompilierter Quelltext werden mitgeliefert.
- [Dialog zur Galaxy Fit](https://www.renesas.com/en/about/newsroom/dialog-semiconductor-adds-bluetooth-low-energy-connectivity-samsung-galaxy-fit) und [Renesas zu SUOTA](https://lpccs-docs.renesas.com/um-b-092-da1469x_software_platform_reference/User_guides/User_guides.html#software-upgrade-over-the-air-suota) für technischen Hintergrund. [Bleak Client](https://bleak.readthedocs.io/en/latest/api/client.html) für die portable Schnittstelle.

Unabhängiges Projekt ohne Verbindung zu Samsung. Marken und Drittsoftware bleiben bei ihren Rechteinhabern. Ein erreichbarer Download oder privates Repository begründet keine Weiterverbreitungsrechte. Firmware, APKs, fremden Quelltext, private Logs, Gerätekennungen und persönliche Builds aus Git und Issues heraushalten. Die Zulässigkeit von Sicherungskopien und Interoperabilitätsanalysen hängt vom anwendbaren Recht und den konkreten Voraussetzungen ab. Siehe [EU-Richtlinie 2009/24/EG, Art. 4–6](https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX%3A32009L0024). Vor Weitergabe Rechte prüfen. Keine Rechtsberatung. Für den Projektcode wird hier keine ausdrückliche Weiterverbreitungslizenz erteilt.
