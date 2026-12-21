# Aareon Mieterportal für Home Assistant

Diese Community-Integration ruft monatliche Verbrauchswerte aus Aareon-CRM-Mieterportalen ab. Je aktivem Vertrag gibt es Sensoren für **Heizung** und **Warmwasser** in kWh. Das Attribut `billing_month` zeigt den Abrechnungsmonat im Format `JJJJ-MM`.

## Installation

- **HACS** → **Integrationen** → Menü **Benutzerdefinierte Repositories**. Füge `https://github.com/MartinMirwald/ha-aareon` als **Integration** hinzu und installiere **Aareon Mieterportal**.
- **Manuell** kannst du den Ordner `custom_components/aareon` in den gleichnamigen Ordner deiner Home-Assistant-Konfiguration kopieren.

Starte Home Assistant neu. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **Aareon Mieterportal**. Gib deinen Portal-Link, deine E-Mail-Adresse und dein Passwort ein. Du kannst einen App-Link oder den Aareon-Anmeldelink des Portals verwenden.

Home Assistant ruft die Daten bei der Einrichtung und anschließend alle sechs Stunden ab. Läuft die Sitzung ab, erneuert die Integration sie automatisch. Bei einem geänderten Passwort fordert Home Assistant zur erneuten Anmeldung auf.

## Kompatibilität und Daten

Unterstützt werden Aareon-CRM-Portale mit Standard-Keycloak-Anmeldung auf derselben Domain und der EED-Verbrauchsansicht. Externe Anmeldedienste und mehrstufige Login-Verfahren sind derzeit nicht unterstützt. Fehlende kWh-Werte erscheinen als unbekannt. Monatswerte sind einzelne Abrechnungswerte und werden deshalb im Energie-Dashboard nicht als fortlaufender Zähler angeboten.

Home Assistant speichert die Portal-Zugangsdaten in seinem lokalen Konfigurationseintrag. Die Integration sendet sie ausschließlich per HTTPS an das konfigurierte Portal. Schütze deine Home-Assistant-Konfiguration und ihre Backups.

Version 0.1.0 ist ein Vorabstand. Der vollständige Test mit einem angemeldeten Konto in Home Assistant steht noch aus.
