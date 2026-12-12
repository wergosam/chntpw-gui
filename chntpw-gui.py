#!/usr/bin/env python3
# chntpw-gui.py – Windows Passwort Finder mit automatischer Abhängigkeitsinstallation
# Version 1.08 – Mehrsprachig (DE/EN) + verbesserte Menüleiste
#
# Änderungen in 1.08:
#  - Abhängigkeits-Check crasht nicht mehr beim Start ohne Terminal (kein input())
#  - chntpw unterstützt nativ nur das Löschen (Leeren) des Passworts, nicht das
#    Setzen eines beliebigen neuen Passworts -> Passwortfeld entsprechend angepasst,
#    kein Klartext-Passwort mehr als Kommandozeilenargument oder im UI/Log sichtbar
#  - SAM-Datei wird vor jeder Änderung automatisch gesichert (SAM.bak)
#  - Warnung bei erkanntem hiberfil.sys (Ruhezustand/Schnellstart) vor dem Mounten
#  - Mehrfach-Installationsbefehle (z.B. Debian "apt update && apt install") funktionieren jetzt korrekt
#  - PyQt6 wird auf Arch/Manjaro über pacman statt pip installiert
#  - "Partition aushängen"-Button ergänzt
#  - pkexec ist jetzt zwingend für privilegierte Aktionen (kein unzuverlässiger sudo-Fallback ohne Terminal)
#  - "Datei"-Menü: Sprache wird jetzt direkt per Flyout-Untermenü gewählt (kein separates
#    Einstellungen-Fenster mehr); "Beenden" ergänzt
#  - Vier weitere Sprachen ergänzt: Français, Italiano, Español, Português (Brasil) – insgesamt 6 Sprachen

import os
import sys
import shutil
import subprocess
import json
from pathlib import Path

# ─── Konfigurationsverzeichnis ──────────────────────────────────────────
CONFIG_DIR = Path.home() / ".config" / "chntpw-gui"
CONFIG_FILE = CONFIG_DIR / "config.json"

def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            pass
    return {"language": "de"}

def save_config(config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

# ─── Übersetzungen ──────────────────────────────────────────────────────
LANGUAGES = {
    "de": {
        "window_title": "Windows Passwort Finder – {distro}",
        "title_label": "🔐  Windows Passwort Finder",
        "subtitle_label": "Benutzer anzeigen · Passwort zurücksetzen  ·  {distro}",
        "distro_info": "🐧  {name}  ·  chntpw: {chntpw}  ·  udisksctl: {udisksctl}",
        "hint_text": (
            "• Dieses Tool zeigt die Benutzernamen der Windows‑SAM‑Datei an.\n"
            "• Das aktuelle Passwort kann nicht angezeigt werden (es ist gehasht).\n"
            "• Mit 'Passwort zurücksetzen' wird das Passwort des Benutzers geleert (entfernt).\n"
            "• chntpw kann kein beliebiges neues Passwort setzen, nur löschen.\n"
            "• Vor jeder Änderung wird automatisch eine Sicherungskopie der SAM‑Datei angelegt.\n"
            "• Für alle Aktionen werden Administrator‑Rechte benötigt (pkexec)."
        ),
        "section_partitions": "Windows‑Partitionen",
        "btn_refresh": "Partitionen neu scannen",
        "btn_mount": "Ausgewählte Partition mounten & Benutzer anzeigen",
        "btn_reset": "Passwort zurücksetzen",
        "section_log": "Ausgabe",
        "log_placeholder": "Hier erscheint die Ausgabe der Aktionen …",
        "menu_file": "Datei",
        "menu_language": "Sprache",
        "menu_quit": "Beenden",
        "menu_help": "Hilfe",
        "menu_anleitung": "Anleitung",
        "menu_about": "Über",
        "settings_ok": "OK",
        "settings_cancel": "Abbrechen",
        "help_title": "Anleitung",
        "help_text": (
            "<h2>📖 Anleitung – Windows Passwort Finder</h2>"
            "<p>Mit diesem Tool können Sie die Passwörter von lokalen Windows‑Benutzern zurücksetzen oder ändern.</p>"
            "<h3>Schritt für Schritt:</h3>"
            "<ol>"
            "<li><b>Windows‑Partition auswählen:</b> Die Liste zeigt alle erkannten NTFS/FAT‑Partitionen an. "
            "Klicken Sie auf die gewünschte Partition (meist die größte).</li>"
            "<li><b>Mounten (falls nötig):</b> Klicken Sie auf <i>„Ausgewählte Partition mounten & Benutzer anzeigen“</i>. "
            "Sie werden nach Ihrem Administrator‑Passwort gefragt (über pkexec).</li>"
            "<li><b>Benutzerliste anzeigen:</b> Nach erfolgreichem Mount wird die SAM‑Datei ausgelesen und "
            "die Benutzernamen werden angezeigt.</li>"
            "<li><b>Passwort zurücksetzen:</b> Klicken Sie auf <i>„Passwort zurücksetzen“</i> und geben Sie den "
            "Benutzernamen ein. Das Passwort dieses Benutzers wird anschliessend geleert (entfernt). "
            "chntpw kann kein beliebiges neues Passwort setzen, nur löschen – ein eventuell eingegebener "
            "Text im Passwortfeld wird daher ignoriert.</li>"
            "<li><b>Abmelden oder Neustart:</b> Damit die Änderungen wirksam werden, müssen Sie sich abmelden "
            "oder das System neu starten.</li>"
            "</ol>"
            "<h3>Wichtige Hinweise:</h3>"
            "<ul>"
            "<li>Das aktuelle Passwort kann <b>nicht</b> angezeigt werden (es ist gehasht).</li>"
            "<li>Das Tool funktioniert nur für <b>lokale</b> Windows‑Benutzer (keine Domänen‑Benutzer).</li>"
            "<li>Bei <b>BitLocker‑verschlüsselten</b> Partitionen ist die SAM‑Datei nicht lesbar.</li>"
            "<li>Wurde Windows mit aktiviertem <b>Schnellstart</b> heruntergefahren oder befindet sich im "
            "<b>Ruhezustand</b> (hiberfil.sys vorhanden), warnt das Tool vor dem Mounten – bitte Windows "
            "vorher vollständig herunterfahren, um Dateisystemschäden zu vermeiden.</li>"
            "<li>Vor jeder Passwortänderung wird automatisch eine Sicherungskopie <code>SAM.bak</code> "
            "im selben Verzeichnis angelegt.</li>"
            "<li>Alle Aktionen erfordern Administrator‑Rechte (pkexec).</li>"
            "</ul>"
            "<p>Bei Problemen lesen Sie bitte die <a href='https://github.com/yourusername/windows-passwort-finder#readme'>Dokumentation</a>.</p>"
        ),
        "about_title": "Über",
        "about_text": (
            "<h2>Windows Passwort Finder</h2>"
            "<p><b>Version:</b> 1.08</p>"
            "<p>Eine grafische Oberfläche für das Tool <b>chntpw</b>.</p>"
            "<p>Entwickelt mit PyQt6 und der Liebe zur Open‑Source‑Community.</p>"
            "<p>© 2025 – Jürg Rechsteiner</p>"
            "<p><a href='https://github.com/wergosam/chntpw-gui'>GitHub-Repository</a></p>"
        ),
        "pw_dialog_title": "Passwort zurücksetzen",
        "pw_username": "Benutzername:",
        "pw_new_password": "Neues Passwort (wird von chntpw nicht unterstützt – nur Löschen möglich):",
        "pw_hint": "Hinweis: chntpw kann kein beliebiges neues Passwort setzen. Das Passwort des Benutzers wird immer geleert (entfernt), ein hier eingegebener Text wird ignoriert.",
        "err_no_partition": "Keine Windows‑Partitionen gefunden.",
        "err_no_sam": "In {path} wurde keine SAM‑Datei gefunden.\nMöglicherweise ist es keine Windows‑Systempartition.",
        "err_mount_failed": "Mountfehler",
        "err_mount_detail": "Fehler beim Mounten von {device}:\n{error}",
        "err_mount_point": "Mountpunkt konnte nicht ermittelt werden.",
        "err_sam_not_found": "Keine SAM‑Datei gefunden. Bitte zuerst eine Partition auswählen.",
        "err_username_empty": "Der Benutzername darf nicht leer sein.",
        "err_chntpw_failed": "Fehler beim Auslesen",
        "err_reset_failed": "Fehler beim Zurücksetzen",
        "err_pkexec_missing": "pkexec ist nicht installiert. Ohne pkexec können keine privilegierten Aktionen ausgeführt werden.",
        "err_unmount_failed": "Fehler beim Aushängen",
        "title_info": "Hinweis",
        "title_confirm": "Bestätigung",
        "title_success": "Erfolg",
        "title_warning": "Warnung",
        "info_select_partition": "Bitte wählen Sie eine Partition aus.",
        "info_mount_confirm": "Soll die Partition {device} gemountet werden?\nDazu werden Administrator‑Rechte benötigt.",
        "info_reset_confirm": "Das Passwort für Benutzer '{username}' wird geleert (entfernt).\n\nFortfahren?",
        "info_reset_cleared": "✅  Passwort für '{username}' erfolgreich geleert.",
        "info_log_sam": "📂  SAM‑Datei: {path}",
        "info_log_userlist": "📋  Benutzerliste:\n{output}",
        "info_log_reset": "🔄  Lösche Passwort für '{username}' …",
        "info_log_error": "❌  Fehler: {error}",
        "info_backup_created": "💾  Sicherungskopie erstellt: {path}",
        "info_backup_failed": "⚠️  Sicherungskopie konnte nicht erstellt werden – Vorgang wird trotzdem fortgesetzt.",
        "warn_hiberfil_title": "Ruhezustand / Schnellstart erkannt",
        "warn_hiberfil_text": (
            "Auf dieser Partition wurde die Datei hiberfil.sys gefunden. Das deutet darauf hin, "
            "dass Windows im Ruhezustand ist oder mit aktiviertem Schnellstart heruntergefahren wurde.\n\n"
            "Schreibzugriff auf eine solche Partition kann das Dateisystem beschädigen.\n\n"
            "Bitte starten Sie Windows, deaktivieren Sie den Schnellstart und fahren Sie es vollständig "
            "herunter, bevor Sie fortfahren.\n\nTrotzdem fortfahren?"
        ),
        "btn_unmount": "Partition aushängen",
        "info_unmount_confirm": "Soll die Partition {device} ausgehängt werden?",
        "info_unmount_success": "✅  Partition {device} erfolgreich ausgehängt.",
    },
    "en": {
        "window_title": "Windows Password Finder – {distro}",
        "title_label": "🔐  Windows Password Finder",
        "subtitle_label": "Show users · Reset password  ·  {distro}",
        "distro_info": "🐧  {name}  ·  chntpw: {chntpw}  ·  udisksctl: {udisksctl}",
        "hint_text": (
            "• This tool shows the usernames from the Windows SAM file.\n"
            "• The current password cannot be displayed (it is hashed).\n"
            "• 'Reset password' clears (removes) the user's password.\n"
            "• chntpw cannot set an arbitrary new password, only clear it.\n"
            "• A backup of the SAM file is created automatically before any change.\n"
            "• All actions require administrator privileges (pkexec)."
        ),
        "section_partitions": "Windows Partitions",
        "btn_refresh": "Rescan partitions",
        "btn_mount": "Mount selected partition & show users",
        "btn_reset": "Reset password",
        "section_log": "Output",
        "log_placeholder": "Output of actions will appear here …",
        "menu_file": "File",
        "menu_language": "Language",
        "menu_quit": "Quit",
        "menu_help": "Help",
        "menu_anleitung": "Instructions",
        "menu_about": "About",
        "settings_ok": "OK",
        "settings_cancel": "Cancel",
        "help_title": "Instructions",
        "help_text": (
            "<h2>📖 Instructions – Windows Password Finder</h2>"
            "<p>This tool allows you to reset or change passwords of local Windows users.</p>"
            "<h3>Step by step:</h3>"
            "<ol>"
            "<li><b>Select Windows partition:</b> The list shows all detected NTFS/FAT partitions. "
            "Click on the desired partition (usually the largest one).</li>"
            "<li><b>Mount (if needed):</b> Click on <i>„Mount selected partition & show users“</i>. "
            "You will be asked for your administrator password (via pkexec).</li>"
            "<li><b>Show user list:</b> After successful mounting, the SAM file is read and the "
            "usernames are displayed.</li>"
            "<li><b>Reset password:</b> Click on <i>„Reset password“</i> and enter the username. "
            "That user's password will then be cleared (removed). chntpw cannot set an arbitrary "
            "new password, only clear it – any text typed into the password field is ignored.</li>"
            "<li><b>Logout or restart:</b> For the changes to take effect, you must log out "
            "or restart the system.</li>"
            "</ol>"
            "<h3>Important notes:</h3>"
            "<ul>"
            "<li>The current password <b>cannot</b> be displayed (it is hashed).</li>"
            "<li>This tool works only for <b>local</b> Windows users (no domain users).</li>"
            "<li>On <b>BitLocker‑encrypted</b> partitions, the SAM file is not readable.</li>"
            "<li>If Windows was shut down with <b>Fast Startup</b> enabled or is <b>hibernated</b> "
            "(hiberfil.sys present), the tool warns before mounting – please fully shut down Windows "
            "first to avoid filesystem damage.</li>"
            "<li>A backup copy <code>SAM.bak</code> is created automatically in the same directory "
            "before any password change.</li>"
            "<li>All actions require administrator privileges (pkexec).</li>"
            "</ul>"
            "<p>If you encounter issues, please read the <a href='https://github.com/yourusername/windows-passwort-finder#readme'>documentation</a>.</p>"
        ),
        "about_title": "About",
        "about_text": (
            "<h2>Windows Password Finder</h2>"
            "<p><b>Version:</b> 1.08</p>"
            "<p>A graphical interface for the <b>chntpw</b> tool.</p>"
            "<p>Developed with PyQt6 and love for the open‑source community.</p>"
            "<p>© 2025 – Jürg Rechsteiner</p>"
            "<p><a href='https://github.com/wergosam/chntpw-gui'>GitHub Repository</a></p>"
        ),
        "pw_dialog_title": "Reset password",
        "pw_username": "Username:",
        "pw_new_password": "New password (not supported by chntpw – clearing only):",
        "pw_hint": "Hint: chntpw cannot set an arbitrary new password. The user's password is always cleared (removed); any text entered here is ignored.",
        "err_no_partition": "No Windows partitions found.",
        "err_no_sam": "No SAM file found in {path}.\nPossibly not a Windows system partition.",
        "err_mount_failed": "Mount error",
        "err_mount_detail": "Error mounting {device}:\n{error}",
        "err_mount_point": "Could not determine mount point.",
        "err_sam_not_found": "No SAM file found. Please select a partition first.",
        "err_username_empty": "Username cannot be empty.",
        "err_chntpw_failed": "Error reading",
        "err_reset_failed": "Error resetting",
        "err_pkexec_missing": "pkexec is not installed. Privileged actions cannot be performed without pkexec.",
        "err_unmount_failed": "Unmount error",
        "title_info": "Information",
        "title_confirm": "Confirmation",
        "title_success": "Success",
        "title_warning": "Warning",
        "info_select_partition": "Please select a partition.",
        "info_mount_confirm": "Mount partition {device}?\nAdministrator privileges are required.",
        "info_reset_confirm": "The password for user '{username}' will be cleared (removed).\n\nContinue?",
        "info_reset_cleared": "✅  Password for '{username}' successfully cleared.",
        "info_log_sam": "📂  SAM file: {path}",
        "info_log_userlist": "📋  User list:\n{output}",
        "info_log_reset": "🔄  Clearing password for '{username}' …",
        "info_log_error": "❌  Error: {error}",
        "info_backup_created": "💾  Backup created: {path}",
        "info_backup_failed": "⚠️  Could not create a backup – continuing anyway.",
        "warn_hiberfil_title": "Hibernation / Fast Startup detected",
        "warn_hiberfil_text": (
            "A hiberfil.sys file was found on this partition. This indicates Windows is hibernated "
            "or was shut down with Fast Startup enabled.\n\n"
            "Write access to such a partition can damage the filesystem.\n\n"
            "Please boot Windows, disable Fast Startup and fully shut it down before continuing.\n\n"
            "Continue anyway?"
        ),
        "btn_unmount": "Unmount partition",
        "info_unmount_confirm": "Unmount partition {device}?",
        "info_unmount_success": "✅  Partition {device} successfully unmounted.",
    },
    "fr": {
        "window_title": 'Windows Password Finder – {distro}',
        "title_label": '🔐  Windows Password Finder',
        "subtitle_label": 'Afficher les utilisateurs · Réinitialiser le mot de passe  ·  {distro}',
        "distro_info": '🐧  {name}  ·  chntpw : {chntpw}  ·  udisksctl : {udisksctl}',
        "hint_text": "• Cet outil affiche les noms d'utilisateur du fichier SAM de Windows.\n• Le mot de passe actuel ne peut pas être affiché (il est haché).\n• « Réinitialiser le mot de passe » efface (supprime) le mot de passe de l'utilisateur.\n• chntpw ne peut pas définir un nouveau mot de passe arbitraire, seulement l'effacer.\n• Une copie de sauvegarde du fichier SAM est créée automatiquement avant toute modification.\n• Toutes les actions nécessitent des droits d'administrateur (pkexec).",
        "section_partitions": 'Partitions Windows',
        "btn_refresh": 'Analyser à nouveau les partitions',
        "btn_mount": 'Monter la partition sélectionnée et afficher les utilisateurs',
        "btn_reset": 'Réinitialiser le mot de passe',
        "section_log": 'Sortie',
        "log_placeholder": 'La sortie des actions apparaîtra ici …',
        "menu_file": 'Fichier',
        "menu_language": 'Langue',
        "menu_quit": 'Quitter',
        "menu_help": 'Aide',
        "menu_anleitung": 'Instructions',
        "menu_about": 'À propos',
        "settings_ok": 'OK',
        "settings_cancel": 'Annuler',
        "help_title": 'Instructions',
        "help_text": "<h2>📖 Instructions – Windows Password Finder</h2><p>Cet outil vous permet de réinitialiser les mots de passe des utilisateurs Windows locaux.</p><h3>Étape par étape :</h3><ol><li><b>Sélectionner la partition Windows :</b> La liste affiche toutes les partitions NTFS/FAT détectées. Cliquez sur la partition souhaitée (généralement la plus grande).</li><li><b>Monter (si nécessaire) :</b> Cliquez sur <i>« Monter la partition sélectionnée et afficher les utilisateurs »</i>. Votre mot de passe administrateur vous sera demandé (via pkexec).</li><li><b>Afficher la liste des utilisateurs :</b> Une fois le montage réussi, le fichier SAM est lu et les noms d'utilisateur sont affichés.</li><li><b>Réinitialiser le mot de passe :</b> Cliquez sur <i>« Réinitialiser le mot de passe »</i> et saisissez le nom d'utilisateur. Le mot de passe de cet utilisateur sera alors effacé (supprimé). chntpw ne peut pas définir un nouveau mot de passe arbitraire, seulement l'effacer – tout texte éventuellement saisi dans le champ de mot de passe est donc ignoré.</li><li><b>Déconnexion ou redémarrage :</b> Pour que les modifications prennent effet, vous devez vous déconnecter ou redémarrer le système.</li></ol><h3>Remarques importantes :</h3><ul><li>Le mot de passe actuel <b>ne peut pas</b> être affiché (il est haché).</li><li>Cet outil ne fonctionne que pour les utilisateurs Windows <b>locaux</b> (pas les comptes de domaine).</li><li>Sur les partitions chiffrées avec <b>BitLocker</b>, le fichier SAM n'est pas lisible.</li><li>Si Windows a été arrêté avec le <b>démarrage rapide</b> activé ou est en <b>veille prolongée</b> (hiberfil.sys présent), l'outil affiche un avertissement avant le montage – veuillez arrêter complètement Windows au préalable pour éviter d'endommager le système de fichiers.</li><li>Avant chaque modification de mot de passe, une copie de sauvegarde <code>SAM.bak</code> est créée automatiquement dans le même répertoire.</li><li>Toutes les actions nécessitent des droits d'administrateur (pkexec).</li></ul><p>En cas de problème, veuillez consulter la <a href='https://github.com/yourusername/windows-passwort-finder#readme'>documentation</a>.</p>",
        "about_title": 'À propos',
        "about_text": "<h2>Windows Password Finder</h2><p><b>Version :</b> 1.08</p><p>Une interface graphique pour l'outil <b>chntpw</b>.</p><p>Développé avec PyQt6 et l'amour de la communauté open source.</p><p>© 2025 – Jürg Rechsteiner</p><p><a href='https://github.com/wergosam/chntpw-gui'>Dépôt GitHub</a></p>",
        "pw_dialog_title": 'Réinitialiser le mot de passe',
        "pw_username": "Nom d'utilisateur :",
        "pw_new_password": 'Nouveau mot de passe (non pris en charge par chntpw – effacement uniquement) :',
        "pw_hint": "Remarque : chntpw ne peut pas définir un nouveau mot de passe arbitraire. Le mot de passe de l'utilisateur est toujours effacé (supprimé) ; tout texte saisi ici est ignoré.",
        "err_no_partition": 'Aucune partition Windows trouvée.',
        "err_no_sam": "Aucun fichier SAM trouvé dans {path}.\nIl ne s'agit peut-être pas d'une partition système Windows.",
        "err_mount_failed": 'Erreur de montage',
        "err_mount_detail": 'Erreur lors du montage de {device} :\n{error}',
        "err_mount_point": 'Impossible de déterminer le point de montage.',
        "err_sam_not_found": "Aucun fichier SAM trouvé. Veuillez d'abord sélectionner une partition.",
        "err_username_empty": "Le nom d'utilisateur ne peut pas être vide.",
        "err_chntpw_failed": 'Erreur lors de la lecture',
        "err_reset_failed": 'Erreur lors de la réinitialisation',
        "err_pkexec_missing": "pkexec n'est pas installé. Sans pkexec, aucune action privilégiée ne peut être exécutée.",
        "err_unmount_failed": 'Erreur lors du démontage',
        "title_info": 'Information',
        "title_confirm": 'Confirmation',
        "title_success": 'Succès',
        "title_warning": 'Avertissement',
        "info_select_partition": 'Veuillez sélectionner une partition.',
        "info_mount_confirm": "Monter la partition {device} ?\nDes droits d'administrateur sont nécessaires.",
        "info_reset_confirm": "Le mot de passe de l'utilisateur « {username} » sera effacé (supprimé).\n\nContinuer ?",
        "info_reset_cleared": '✅  Mot de passe de « {username} » effacé avec succès.',
        "info_log_sam": '📂  Fichier SAM : {path}',
        "info_log_userlist": '📋  Liste des utilisateurs :\n{output}',
        "info_log_reset": '🔄  Effacement du mot de passe de « {username} » …',
        "info_log_error": '❌  Erreur : {error}',
        "info_backup_created": '💾  Copie de sauvegarde créée : {path}',
        "info_backup_failed": "⚠️  Impossible de créer une copie de sauvegarde – l'opération se poursuit malgré tout.",
        "warn_hiberfil_title": 'Mise en veille prolongée / démarrage rapide détecté',
        "warn_hiberfil_text": "Le fichier hiberfil.sys a été trouvé sur cette partition. Cela indique que Windows est en veille prolongée ou a été arrêté avec le démarrage rapide activé.\n\nL'accès en écriture à une telle partition peut endommager le système de fichiers.\n\nVeuillez démarrer Windows, désactiver le démarrage rapide et l'arrêter complètement avant de continuer.\n\nContinuer quand même ?",
        "btn_unmount": 'Démonter la partition',
        "info_unmount_confirm": 'Démonter la partition {device} ?',
        "info_unmount_success": '✅  Partition {device} démontée avec succès.',
    },
    "it": {
        "window_title": 'Windows Password Finder – {distro}',
        "title_label": '🔐  Windows Password Finder',
        "subtitle_label": 'Mostra utenti · Reimposta password  ·  {distro}',
        "distro_info": '🐧  {name}  ·  chntpw: {chntpw}  ·  udisksctl: {udisksctl}',
        "hint_text": "• Questo strumento mostra i nomi utente del file SAM di Windows.\n• La password attuale non può essere visualizzata (è sottoposta a hash).\n• 'Reimposta password' cancella (rimuove) la password dell'utente.\n• chntpw non può impostare una nuova password a piacere, solo cancellarla.\n• Prima di ogni modifica viene creata automaticamente una copia di backup del file SAM.\n• Tutte le azioni richiedono i privilegi di amministratore (pkexec).",
        "section_partitions": 'Partizioni Windows',
        "btn_refresh": 'Ripeti scansione partizioni',
        "btn_mount": 'Monta la partizione selezionata e mostra gli utenti',
        "btn_reset": 'Reimposta password',
        "section_log": 'Output',
        "log_placeholder": "Qui verrà visualizzato l'output delle azioni …",
        "menu_file": 'File',
        "menu_language": 'Lingua',
        "menu_quit": 'Esci',
        "menu_help": 'Aiuto',
        "menu_anleitung": 'Istruzioni',
        "menu_about": 'Informazioni',
        "settings_ok": 'OK',
        "settings_cancel": 'Annulla',
        "help_title": 'Istruzioni',
        "help_text": "<h2>📖 Istruzioni – Windows Password Finder</h2><p>Questo strumento consente di reimpostare le password degli utenti Windows locali.</p><h3>Passo dopo passo:</h3><ol><li><b>Selezionare la partizione Windows:</b> L'elenco mostra tutte le partizioni NTFS/FAT rilevate. Fare clic sulla partizione desiderata (di solito la più grande).</li><li><b>Montare (se necessario):</b> Fare clic su <i>„Monta la partizione selezionata e mostra gli utenti“</i>. Verrà richiesta la password di amministratore (tramite pkexec).</li><li><b>Visualizzare l'elenco utenti:</b> Dopo il montaggio, il file SAM viene letto e vengono mostrati i nomi utente.</li><li><b>Reimpostare la password:</b> Fare clic su <i>„Reimposta password“</i> e inserire il nome utente. La password di questo utente verrà quindi cancellata (rimossa). chntpw non può impostare una password arbitraria, solo cancellarla – un eventuale testo inserito nel campo password viene quindi ignorato.</li><li><b>Disconnessione o riavvio:</b> Affinché le modifiche abbiano effetto, è necessario disconnettersi o riavviare il sistema.</li></ol><h3>Note importanti:</h3><ul><li>La password attuale <b>non può</b> essere visualizzata (è sottoposta a hash).</li><li>Lo strumento funziona solo per utenti Windows <b>locali</b> (non per utenti di dominio).</li><li>Nelle partizioni crittografate con <b>BitLocker</b>, il file SAM non è leggibile.</li><li>Se Windows è stato arrestato con <b>avvio rapido</b> attivo o è in <b>ibernazione</b> (hiberfil.sys presente), lo strumento avvisa prima del montaggio – arrestare completamente Windows in anticipo per evitare danni al file system.</li><li>Prima di ogni modifica della password viene creata automaticamente una copia di backup <code>SAM.bak</code> nella stessa directory.</li><li>Tutte le azioni richiedono i privilegi di amministratore (pkexec).</li></ul><p>In caso di problemi, consultare la <a href='https://github.com/yourusername/windows-passwort-finder#readme'>documentazione</a>.</p>",
        "about_title": 'Informazioni',
        "about_text": "<h2>Windows Password Finder</h2><p><b>Versione:</b> 1.08</p><p>Un'interfaccia grafica per lo strumento <b>chntpw</b>.</p><p>Sviluppato con PyQt6 e con l'amore per la comunità open source.</p><p>© 2025 – Jürg Rechsteiner</p><p><a href='https://github.com/wergosam/chntpw-gui'>Repository GitHub</a></p>",
        "pw_dialog_title": 'Reimposta password',
        "pw_username": 'Nome utente:',
        "pw_new_password": 'Nuova password (non supportata da chntpw – solo cancellazione possibile):',
        "pw_hint": "Nota: chntpw non può impostare una nuova password a piacere. La password dell'utente viene sempre cancellata (rimossa); qualsiasi testo inserito qui viene ignorato.",
        "err_no_partition": 'Nessuna partizione Windows trovata.',
        "err_no_sam": 'Nessun file SAM trovato in {path}.\nPotrebbe non essere una partizione di sistema Windows.',
        "err_mount_failed": 'Errore di montaggio',
        "err_mount_detail": 'Errore durante il montaggio di {device}:\n{error}',
        "err_mount_point": 'Impossibile determinare il punto di montaggio.',
        "err_sam_not_found": 'Nessun file SAM trovato. Selezionare prima una partizione.',
        "err_username_empty": 'Il nome utente non può essere vuoto.',
        "err_chntpw_failed": 'Errore durante la lettura',
        "err_reset_failed": 'Errore durante il ripristino',
        "err_pkexec_missing": 'pkexec non è installato. Senza pkexec non è possibile eseguire azioni privilegiate.',
        "err_unmount_failed": 'Errore durante lo smontaggio',
        "title_info": 'Informazione',
        "title_confirm": 'Conferma',
        "title_success": 'Operazione riuscita',
        "title_warning": 'Attenzione',
        "info_select_partition": 'Selezionare una partizione.',
        "info_mount_confirm": 'Montare la partizione {device}?\nSono necessari i privilegi di amministratore.',
        "info_reset_confirm": "La password dell'utente '{username}' verrà cancellata (rimossa).\n\nContinuare?",
        "info_reset_cleared": "✅  Password di '{username}' cancellata con successo.",
        "info_log_sam": '📂  File SAM: {path}',
        "info_log_userlist": '📋  Elenco utenti:\n{output}',
        "info_log_reset": "🔄  Cancellazione della password di '{username}' …",
        "info_log_error": '❌  Errore: {error}',
        "info_backup_created": '💾  Backup creato: {path}',
        "info_backup_failed": "⚠️  Impossibile creare un backup – l'operazione continua comunque.",
        "warn_hiberfil_title": 'Rilevata ibernazione / avvio rapido',
        "warn_hiberfil_text": "Su questa partizione è stato trovato il file hiberfil.sys. Ciò indica che Windows è in ibernazione o è stato arrestato con l'avvio rapido attivo.\n\nL'accesso in scrittura a una partizione di questo tipo può danneggiare il file system.\n\nAvviare Windows, disattivare l'avvio rapido e arrestarlo completamente prima di continuare.\n\nContinuare comunque?",
        "btn_unmount": 'Smonta partizione',
        "info_unmount_confirm": 'Smontare la partizione {device}?',
        "info_unmount_success": '✅  Partizione {device} smontata con successo.',
    },
    "es": {
        "window_title": 'Windows Password Finder – {distro}',
        "title_label": '🔐  Windows Password Finder',
        "subtitle_label": 'Mostrar usuarios · Restablecer contraseña  ·  {distro}',
        "distro_info": '🐧  {name}  ·  chntpw: {chntpw}  ·  udisksctl: {udisksctl}',
        "hint_text": "• Esta herramienta muestra los nombres de usuario del archivo SAM de Windows.\n• La contraseña actual no se puede mostrar (está cifrada mediante hash).\n• 'Restablecer contraseña' borra (elimina) la contraseña del usuario.\n• chntpw no puede establecer una nueva contraseña arbitraria, solo borrarla.\n• Antes de cada cambio se crea automáticamente una copia de seguridad del archivo SAM.\n• Todas las acciones requieren privilegios de administrador (pkexec).",
        "section_partitions": 'Particiones de Windows',
        "btn_refresh": 'Volver a escanear particiones',
        "btn_mount": 'Montar partición seleccionada y mostrar usuarios',
        "btn_reset": 'Restablecer contraseña',
        "section_log": 'Salida',
        "log_placeholder": 'Aquí aparecerá la salida de las acciones …',
        "menu_file": 'Archivo',
        "menu_language": 'Idioma',
        "menu_quit": 'Salir',
        "menu_help": 'Ayuda',
        "menu_anleitung": 'Instrucciones',
        "menu_about": 'Acerca de',
        "settings_ok": 'Aceptar',
        "settings_cancel": 'Cancelar',
        "help_title": 'Instrucciones',
        "help_text": "<h2>📖 Instrucciones – Windows Password Finder</h2><p>Esta herramienta le permite restablecer las contraseñas de los usuarios locales de Windows.</p><h3>Paso a paso:</h3><ol><li><b>Seleccionar la partición de Windows:</b> La lista muestra todas las particiones NTFS/FAT detectadas. Haga clic en la partición deseada (normalmente la más grande).</li><li><b>Montar (si es necesario):</b> Haga clic en <i>«Montar partición seleccionada y mostrar usuarios»</i>. Se le pedirá su contraseña de administrador (a través de pkexec).</li><li><b>Mostrar la lista de usuarios:</b> Tras el montaje correcto, se lee el archivo SAM y se muestran los nombres de usuario.</li><li><b>Restablecer la contraseña:</b> Haga clic en <i>«Restablecer contraseña»</i> e introduzca el nombre de usuario. La contraseña de ese usuario se borrará (eliminará) a continuación. chntpw no puede establecer una contraseña arbitraria, solo borrarla, por lo que cualquier texto introducido en el campo de contraseña se ignora.</li><li><b>Cerrar sesión o reiniciar:</b> Para que los cambios surtan efecto, debe cerrar sesión o reiniciar el sistema.</li></ol><h3>Notas importantes:</h3><ul><li>La contraseña actual <b>no</b> se puede mostrar (está cifrada mediante hash).</li><li>Esta herramienta solo funciona con usuarios de Windows <b>locales</b> (no con usuarios de dominio).</li><li>En particiones cifradas con <b>BitLocker</b>, el archivo SAM no se puede leer.</li><li>Si Windows se apagó con el <b>inicio rápido</b> activado o está en <b>hibernación</b> (hiberfil.sys presente), la herramienta avisa antes de montar – apague Windows por completo primero para evitar daños en el sistema de archivos.</li><li>Antes de cada cambio de contraseña se crea automáticamente una copia de seguridad <code>SAM.bak</code> en el mismo directorio.</li><li>Todas las acciones requieren privilegios de administrador (pkexec).</li></ul><p>Si tiene problemas, consulte la <a href='https://github.com/yourusername/windows-passwort-finder#readme'>documentación</a>.</p>",
        "about_title": 'Acerca de',
        "about_text": "<h2>Windows Password Finder</h2><p><b>Versión:</b> 1.08</p><p>Una interfaz gráfica para la herramienta <b>chntpw</b>.</p><p>Desarrollado con PyQt6 y con cariño hacia la comunidad de código abierto.</p><p>© 2025 – Jürg Rechsteiner</p><p><a href='https://github.com/wergosam/chntpw-gui'>Repositorio de GitHub</a></p>",
        "pw_dialog_title": 'Restablecer contraseña',
        "pw_username": 'Nombre de usuario:',
        "pw_new_password": 'Nueva contraseña (no compatible con chntpw – solo se puede borrar):',
        "pw_hint": 'Nota: chntpw no puede establecer una nueva contraseña arbitraria. La contraseña del usuario siempre se borra (elimina); cualquier texto introducido aquí se ignora.',
        "err_no_partition": 'No se encontraron particiones de Windows.',
        "err_no_sam": 'No se encontró ningún archivo SAM en {path}.\nPuede que no sea una partición del sistema Windows.',
        "err_mount_failed": 'Error de montaje',
        "err_mount_detail": 'Error al montar {device}:\n{error}',
        "err_mount_point": 'No se pudo determinar el punto de montaje.',
        "err_sam_not_found": 'No se encontró ningún archivo SAM. Seleccione primero una partición.',
        "err_username_empty": 'El nombre de usuario no puede estar vacío.',
        "err_chntpw_failed": 'Error al leer',
        "err_reset_failed": 'Error al restablecer',
        "err_pkexec_missing": 'pkexec no está instalado. Sin pkexec no se pueden realizar acciones privilegiadas.',
        "err_unmount_failed": 'Error al desmontar',
        "title_info": 'Información',
        "title_confirm": 'Confirmación',
        "title_success": 'Éxito',
        "title_warning": 'Advertencia',
        "info_select_partition": 'Seleccione una partición.',
        "info_mount_confirm": '¿Montar la partición {device}?\nSe requieren privilegios de administrador.',
        "info_reset_confirm": "La contraseña del usuario '{username}' se borrará (eliminará).\n\n¿Continuar?",
        "info_reset_cleared": "✅  Contraseña de '{username}' borrada correctamente.",
        "info_log_sam": '📂  Archivo SAM: {path}',
        "info_log_userlist": '📋  Lista de usuarios:\n{output}',
        "info_log_reset": "🔄  Borrando la contraseña de '{username}' …",
        "info_log_error": '❌  Error: {error}',
        "info_backup_created": '💾  Copia de seguridad creada: {path}',
        "info_backup_failed": '⚠️  No se pudo crear una copia de seguridad – se continúa de todos modos.',
        "warn_hiberfil_title": 'Hibernación / inicio rápido detectado',
        "warn_hiberfil_text": 'Se encontró el archivo hiberfil.sys en esta partición. Esto indica que Windows está hibernado o se apagó con el inicio rápido activado.\n\nEl acceso de escritura a una partición de este tipo puede dañar el sistema de archivos.\n\nInicie Windows, desactive el inicio rápido y apáguelo por completo antes de continuar.\n\n¿Continuar de todos modos?',
        "btn_unmount": 'Desmontar partición',
        "info_unmount_confirm": '¿Desmontar la partición {device}?',
        "info_unmount_success": '✅  Partición {device} desmontada correctamente.',
    },
    "pt_br": {
        "window_title": 'Windows Password Finder – {distro}',
        "title_label": '🔐  Windows Password Finder',
        "subtitle_label": 'Mostrar usuários · Redefinir senha  ·  {distro}',
        "distro_info": '🐧  {name}  ·  chntpw: {chntpw}  ·  udisksctl: {udisksctl}',
        "hint_text": "• Esta ferramenta mostra os nomes de usuário do arquivo SAM do Windows.\n• A senha atual não pode ser exibida (ela está criptografada com hash).\n• 'Redefinir senha' apaga (remove) a senha do usuário.\n• O chntpw não pode definir uma nova senha arbitrária, apenas apagá-la.\n• Antes de cada alteração, uma cópia de backup do arquivo SAM é criada automaticamente.\n• Todas as ações exigem privilégios de administrador (pkexec).",
        "section_partitions": 'Partições do Windows',
        "btn_refresh": 'Reexaminar partições',
        "btn_mount": 'Montar partição selecionada e mostrar usuários',
        "btn_reset": 'Redefinir senha',
        "section_log": 'Saída',
        "log_placeholder": 'A saída das ações aparecerá aqui …',
        "menu_file": 'Arquivo',
        "menu_language": 'Idioma',
        "menu_quit": 'Sair',
        "menu_help": 'Ajuda',
        "menu_anleitung": 'Instruções',
        "menu_about": 'Sobre',
        "settings_ok": 'OK',
        "settings_cancel": 'Cancelar',
        "help_title": 'Instruções',
        "help_text": "<h2>📖 Instruções – Windows Password Finder</h2><p>Esta ferramenta permite redefinir as senhas de usuários locais do Windows.</p><h3>Passo a passo:</h3><ol><li><b>Selecionar a partição do Windows:</b> A lista mostra todas as partições NTFS/FAT detectadas. Clique na partição desejada (geralmente a maior).</li><li><b>Montar (se necessário):</b> Clique em <i>„Montar partição selecionada e mostrar usuários“</i>. Será solicitada sua senha de administrador (via pkexec).</li><li><b>Mostrar a lista de usuários:</b> Após a montagem bem-sucedida, o arquivo SAM é lido e os nomes de usuário são exibidos.</li><li><b>Redefinir a senha:</b> Clique em <i>„Redefinir senha“</i> e digite o nome de usuário. A senha desse usuário será então apagada (removida). O chntpw não pode definir uma senha arbitrária, apenas apagá-la – portanto, qualquer texto digitado no campo de senha é ignorado.</li><li><b>Sair ou reiniciar:</b> Para que as alterações tenham efeito, você precisa sair da conta ou reiniciar o sistema.</li></ol><h3>Observações importantes:</h3><ul><li>A senha atual <b>não pode</b> ser exibida (ela está criptografada com hash).</li><li>Esta ferramenta funciona apenas para usuários <b>locais</b> do Windows (não contas de domínio).</li><li>Em partições criptografadas com <b>BitLocker</b>, o arquivo SAM não pode ser lido.</li><li>Se o Windows foi desligado com a <b>inicialização rápida</b> ativada ou está em <b>hibernação</b> (hiberfil.sys presente), a ferramenta avisa antes de montar – desligue o Windows completamente antes para evitar danos ao sistema de arquivos.</li><li>Antes de cada alteração de senha, uma cópia de backup <code>SAM.bak</code> é criada automaticamente no mesmo diretório.</li><li>Todas as ações exigem privilégios de administrador (pkexec).</li></ul><p>Em caso de problemas, consulte a <a href='https://github.com/yourusername/windows-passwort-finder#readme'>documentação</a>.</p>",
        "about_title": 'Sobre',
        "about_text": "<h2>Windows Password Finder</h2><p><b>Versão:</b> 1.08</p><p>Uma interface gráfica para a ferramenta <b>chntpw</b>.</p><p>Desenvolvido com PyQt6 e com carinho pela comunidade de código aberto.</p><p>© 2025 – Jürg Rechsteiner</p><p><a href='https://github.com/wergosam/chntpw-gui'>Repositório no GitHub</a></p>",
        "pw_dialog_title": 'Redefinir senha',
        "pw_username": 'Nome de usuário:',
        "pw_new_password": 'Nova senha (não suportado pelo chntpw – apenas apagamento é possível):',
        "pw_hint": 'Observação: o chntpw não pode definir uma nova senha arbitrária. A senha do usuário é sempre apagada (removida); qualquer texto digitado aqui é ignorado.',
        "err_no_partition": 'Nenhuma partição do Windows encontrada.',
        "err_no_sam": 'Nenhum arquivo SAM encontrado em {path}.\nPode não ser uma partição de sistema do Windows.',
        "err_mount_failed": 'Erro de montagem',
        "err_mount_detail": 'Erro ao montar {device}:\n{error}',
        "err_mount_point": 'Não foi possível determinar o ponto de montagem.',
        "err_sam_not_found": 'Nenhum arquivo SAM encontrado. Selecione primeiro uma partição.',
        "err_username_empty": 'O nome de usuário não pode estar vazio.',
        "err_chntpw_failed": 'Erro ao ler',
        "err_reset_failed": 'Erro ao redefinir',
        "err_pkexec_missing": 'O pkexec não está instalado. Sem o pkexec, não é possível executar ações privilegiadas.',
        "err_unmount_failed": 'Erro ao desmontar',
        "title_info": 'Informação',
        "title_confirm": 'Confirmação',
        "title_success": 'Sucesso',
        "title_warning": 'Aviso',
        "info_select_partition": 'Selecione uma partição.',
        "info_mount_confirm": 'Montar a partição {device}?\nSão necessários privilégios de administrador.',
        "info_reset_confirm": "A senha do usuário '{username}' será apagada (removida).\n\nContinuar?",
        "info_reset_cleared": "✅  Senha de '{username}' apagada com sucesso.",
        "info_log_sam": '📂  Arquivo SAM: {path}',
        "info_log_userlist": '📋  Lista de usuários:\n{output}',
        "info_log_reset": "🔄  Apagando a senha de '{username}' …",
        "info_log_error": '❌  Erro: {error}',
        "info_backup_created": '💾  Backup criado: {path}',
        "info_backup_failed": '⚠️  Não foi possível criar um backup – a operação continuará mesmo assim.',
        "warn_hiberfil_title": 'Hibernação / inicialização rápida detectada',
        "warn_hiberfil_text": 'O arquivo hiberfil.sys foi encontrado nesta partição. Isso indica que o Windows está hibernado ou foi desligado com a inicialização rápida ativada.\n\nO acesso de gravação a uma partição desse tipo pode danificar o sistema de arquivos.\n\nInicie o Windows, desative a inicialização rápida e desligue-o completamente antes de continuar.\n\nContinuar mesmo assim?',
        "btn_unmount": 'Desmontar partição',
        "info_unmount_confirm": 'Desmontar a partição {device}?',
        "info_unmount_success": '✅  Partição {device} desmontada com sucesso.',
    },
}

# Native Sprachnamen für das "Sprache"-Flyout-Menü (Reihenfolge = Anzeigereihenfolge).
# Sprachnamen werden immer in ihrer eigenen Sprache angezeigt (wie z.B. in Browsern üblich),
# unabhängig von der aktuell eingestellten Oberflächensprache.
LANGUAGE_NAMES = {
    "de": "Deutsch",
    "en": "English",
    "fr": "Français",
    "it": "Italiano",
    "es": "Español",
    "pt_br": "Português (Brasil)",
}

current_lang = "de"

def tr(key, **kwargs):
    text = LANGUAGES.get(current_lang, {}).get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except KeyError:
            return text
    return text

# ─── Distribution erkennen ──────────────────────────────────────────────
def detect_distro():
    info = {}
    for path in ("/etc/os-release", "/usr/lib/os-release"):
        p = Path(path)
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if "=" in line:
                    k, _, v = line.partition("=")
                    info[k.strip()] = v.strip().strip('"')
            break
    return info

def get_distro_family(info):
    ids = set()
    for key in ("ID", "ID_LIKE"):
        ids.update(info.get(key, "").lower().split())
    if ids & {"arch", "manjaro", "endeavouros", "garuda", "cachyos"}:
        return "arch"
    if ids & {"fedora", "rhel", "centos", "nobara"}:
        return "fedora"
    if ids & {"opensuse", "suse", "opensuse-leap", "opensuse-tumbleweed"}:
        return "suse"
    if ids & {"debian", "ubuntu", "linuxmint", "pop", "neon", "zorin", "elementary"}:
        return "debian"
    return "unknown"

DISTRO_INFO   = detect_distro()
DISTRO_FAMILY = get_distro_family(DISTRO_INFO)
DISTRO_NAME   = DISTRO_INFO.get("PRETTY_NAME") or DISTRO_INFO.get("NAME") or "Unbekannte Distribution"

# ─── Systempaket-Installationsbefehle ──────────────────────────────────
def get_system_install_commands():
    distro = DISTRO_INFO.get("ID", "unknown")
    cmds = {
        "arch":      "sudo pacman -S --needed chntpw udisks2",
        "manjaro":   "sudo pacman -S --needed chntpw udisks2",
        "debian":    "sudo apt update && sudo apt install -y chntpw udisks2",
        "ubuntu":    "sudo apt update && sudo apt install -y chntpw udisks2",
        "fedora":    "sudo dnf install -y chntpw udisks2",
        "opensuse":  "sudo zypper install -y chntpw udisks2",
        "opensuse-leap": "sudo zypper install -y chntpw udisks2",
        "opensuse-tumbleweed": "sudo zypper install -y chntpw udisks2",
    }
    return cmds.get(distro, None)

def run_command(cmd, description="Befehl", check=True):
    """Führt einen Befehl aus. Strings mit Shell-Operatoren (&&, |, ;) werden
    über die Shell ausgeführt, einfache Strings wortweise gesplittet, Listen
    direkt als argv übergeben."""
    print(f"▶ {description} …")
    try:
        if isinstance(cmd, str):
            use_shell = any(tok in cmd for tok in ("&&", "||", "|", ";"))
            if use_shell:
                proc = subprocess.run(cmd, shell=True, check=check, capture_output=True, text=True)
            else:
                proc = subprocess.run(cmd.split(), check=check, capture_output=True, text=True)
        else:
            proc = subprocess.run(cmd, check=check, capture_output=True, text=True)
        if proc.stdout:
            print(proc.stdout)
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Fehler bei {description}:", e.stderr or e.stdout or e)
        return False

def install_pyqt6():
    # Auf Arch/Manjaro & Co. ist PyQt6 bereits als Paketabhängigkeit (python-pyqt6)
    # deklariert; pip install --user schlägt dort wegen PEP 668
    # (externally-managed-environment) typischerweise fehl. Daher bevorzugt
    # pacman verwenden, wenn verfügbar.
    if DISTRO_FAMILY == "arch" and shutil.which("pacman"):
        print("📦 Installiere PyQt6 über pacman (python-pyqt6) …")
        return run_command(["sudo", "pacman", "-S", "--needed", "--noconfirm", "python-pyqt6"],
                            "PyQt6 Installation (pacman)")
    pip_cmd = shutil.which("pip") or shutil.which("pip3")
    if not pip_cmd:
        print("⚠ pip nicht gefunden. Versuche python3 -m pip …")
        pip_cmd = "python3 -m pip"
    cmd = [pip_cmd, "install", "--user", "PyQt6"]
    print(f"📦 Installiere PyQt6 via {pip_cmd} …")
    return run_command(cmd, "PyQt6 Installation")

def install_system_packages():
    cmd = get_system_install_commands()
    if not cmd:
        print(f"❌ Kein Installationsbefehl für {DISTRO_NAME} bekannt.")
        print("   Bitte installieren Sie manuell: chntpw und udisks2")
        return False
    print(f"📦 Installiere Systempakete für {DISTRO_NAME} …")
    print(f"   Befehl: {cmd}")
    return run_command(cmd, "Systempaket-Installation")

def ensure_dependencies():
    """Prüft benötigte Abhängigkeiten und bietet ggf. deren Installation an.

    Wichtig: input() funktioniert nur, wenn ein Terminal angehängt ist. Wird
    das Programm über eine .desktop-Datei (Terminal=false) gestartet, gibt es
    kein Terminal, und input() würde mit EOFError abstürzen. In diesem Fall
    wird stattdessen eine Fehlermeldung ausgegeben (und, falls möglich, eine
    Desktop-Benachrichtigung gesendet) und das Programm sauber beendet."""
    missing = []
    try:
        import PyQt6
    except ImportError:
        missing.append("PyQt6")

    if not shutil.which("chntpw"):
        missing.append("chntpw")
    if not shutil.which("udisksctl"):
        missing.append("udisksctl (aus Paket udisks2)")
    if not shutil.which("pkexec"):
        missing.append("pkexec (aus Paket polkit)")

    if not missing:
        print("✅ Alle Abhängigkeiten sind vorhanden.")
        return True

    print("⚠ Folgende Abhängigkeiten fehlen:")
    for pkg in missing:
        print(f"   - {pkg}")
    print()

    if not sys.stdin.isatty():
        # Kein Terminal angehängt -> input() würde abstürzen.
        hint_lines = ["chntpw-gui: Fehlende Abhängigkeiten – siehe Terminal-Ausgabe."]
        cmd = get_system_install_commands()
        if cmd:
            hint_lines.append(f"Bitte manuell installieren: {cmd}")
        if "PyQt6" in missing:
            hint_lines.append("PyQt6 fehlt – bitte über den Paketmanager Ihrer Distribution installieren.")
        for line in hint_lines:
            print(line)
        if shutil.which("notify-send"):
            try:
                subprocess.run(["notify-send", "-u", "critical", "chntpw-gui",
                                 "\n".join(hint_lines)], check=False)
            except Exception:
                pass
        return False

    answer = input("Möchten Sie die fehlenden Pakete installieren? (j/n): ").strip().lower()
    if answer not in ("j", "ja", "y", "yes"):
        print("❌ Installation abgelehnt. Das Programm wird beendet.")
        return False

    success = True
    if "PyQt6" in missing:
        print("\n🔧 Installiere PyQt6 …")
        success &= install_pyqt6()
        if not success:
            print("⚠ PyQt6 konnte nicht installiert werden. Bitte installieren Sie es manuell:")
            print("   pip install --user PyQt6")
            return False

    system_missing = [p for p in missing if p.startswith(("chntpw", "udisksctl", "pkexec"))]
    if system_missing:
        print("\n🔧 Installiere Systempakete …")
        success &= install_system_packages()
        if not success:
            print("❌ Systempakete konnten nicht installiert werden.")
            return False

    if not shutil.which("chntpw") or not shutil.which("udisksctl") or not shutil.which("pkexec"):
        print("⚠ Nach der Installation immer noch nicht gefunden. Bitte manuell nachhelfen.")
        return False

    try:
        import PyQt6
    except ImportError:
        print("⚠ PyQt6 immer noch nicht importierbar. Bitte manuell installieren.")
        return False

    print("\n✅ Alle Abhängigkeiten erfolgreich installiert.")
    return True

# ─── GUI-Code ──────────────────────────────────────────────────────────
def main():
    global current_lang
    config = load_config()
    current_lang = config.get("language", "de")
    if current_lang not in LANGUAGES:
        current_lang = "de"

    if not ensure_dependencies():
        sys.exit(1)

    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QListWidget, QListWidgetItem, QPushButton, QLabel, QTextEdit,
        QFrame, QMessageBox, QDialog, QDialogButtonBox, QLineEdit, QFormLayout,
        QProgressBar
    )
    from PyQt6.QtCore import Qt, QThread, pyqtSignal
    from PyQt6.QtGui import QAction, QActionGroup

    import json

    # ─── Hilfsfunktionen für Windows-Erkennung ──────────────────────
    def get_windows_partitions():
        try:
            output = subprocess.check_output(
                ["lsblk", "-J", "-o", "NAME,TYPE,FSTYPE,LABEL,MOUNTPOINT,SIZE"],
                text=True
            )
            data = json.loads(output)
        except Exception:
            return []

        partitions = []
        def walk(dev):
            if dev.get("type") == "part":
                fstype = dev.get("fstype") or ""
                label = dev.get("label") or ""
                mountpoint = dev.get("mountpoint")
                size = dev.get("size", "0")
                try:
                    if size.endswith("G"):
                        size_gb = float(size[:-1])
                    elif size.endswith("M"):
                        size_gb = float(size[:-1]) / 1024
                    elif size.endswith("T"):
                        size_gb = float(size[:-1]) * 1024
                    else:
                        size_gb = 0
                except:
                    size_gb = 0
                if fstype.lower() in ["ntfs", "fat", "vfat", "exfat"] and size_gb >= 10:
                    partitions.append({
                        "device": f"/dev/{dev['name']}",
                        "label": label,
                        "fstype": fstype,
                        "mountpoint": mountpoint,
                        "size_gb": round(size_gb, 1)
                    })
            for child in dev.get("children", []):
                walk(child)
        for block in data.get("blockdevices", []):
            walk(block)
        return partitions

    def mount_partition(device):
        try:
            proc = subprocess.run(
                ["udisksctl", "mount", "-b", device],
                capture_output=True,
                text=True,
                check=False
            )
            if proc.returncode != 0:
                error = proc.stderr.strip() or proc.stdout.strip()
                return None, f"udisksctl mount fehlgeschlagen:\n{error}"
            output = proc.stdout.strip()
            if " at " in output:
                mount_path = output.split(" at ")[-1].strip()
                if mount_path and Path(mount_path).is_dir():
                    return mount_path, None
            result = subprocess.check_output(
                ["lsblk", "-o", "MOUNTPOINT", device],
                text=True
            )
            lines = result.strip().splitlines()
            if len(lines) > 1:
                mp = lines[1].strip()
                if mp:
                    return mp, None
            return None, "Mountpunkt konnte nicht ermittelt werden."
        except Exception as e:
            return None, str(e)

    def find_sam_file_on_mount(mount_path):
        base = Path(mount_path)
        for win_dir in ["Windows", "WINNT"]:
            sam = base / win_dir / "System32" / "config" / "SAM"
            if sam.is_file():
                return str(sam)
        return None

    def hiberfil_present(mount_path):
        """Prüft, ob die Partition im Ruhezustand ist bzw. mit aktiviertem
        Schnellstart heruntergefahren wurde (hiberfil.sys im Wurzelverzeichnis,
        Gross-/Kleinschreibung je nach Dateisystem unterschiedlich)."""
        base = Path(mount_path)
        for name in ("hiberfil.sys", "Hiberfil.sys", "HIBERFIL.SYS"):
            if (base / name).is_file():
                return True
        return False

    def unmount_partition(device):
        try:
            proc = subprocess.run(
                ["udisksctl", "unmount", "-b", device],
                capture_output=True,
                text=True,
                check=False
            )
            if proc.returncode != 0:
                error = proc.stderr.strip() or proc.stdout.strip()
                return False, error
            return True, None
        except Exception as e:
            return False, str(e)

    def run_chntpw_command(cmd_args):
        """Nicht-interaktive, lesende chntpw-Aufrufe (z.B. -l zum Auflisten)."""
        if not shutil.which("chntpw"):
            return None, "chntpw ist nicht installiert."
        if not shutil.which("pkexec"):
            return None, tr("err_pkexec_missing")
        try:
            output = subprocess.check_output(
                ["pkexec", "chntpw"] + cmd_args,
                stderr=subprocess.STDOUT,
                text=True
            )
            return output, None
        except subprocess.CalledProcessError as e:
            return None, f"Fehler (Code {e.returncode}):\n{e.output}"
        except Exception as e:
            return None, str(e)

    def backup_sam_file(sam_path):
        """Legt vor einer Änderung eine Sicherungskopie SAM.bak an (überschreibt
        keine bereits vorhandene Sicherung). Gibt (erfolgreich, backup_path) zurück."""
        backup_path = sam_path + ".bak"
        if not shutil.which("pkexec"):
            return False, backup_path
        try:
            proc = subprocess.run(
                ["pkexec", "cp", "-n", sam_path, backup_path],
                capture_output=True, text=True, check=False
            )
            return proc.returncode == 0, backup_path
        except Exception:
            return False, backup_path

    def run_chntpw_reset_password(sam_path, username):
        """Löscht (leert) das Passwort eines Benutzers interaktiv über chntpw.

        chntpw unterstützt in der Standardversion kein Setzen eines beliebigen
        neuen Passworts über die Kommandozeile, sondern nur das Löschen über
        das interaktive Benutzermenü (Option '1'). Die Menüauswahl wird daher
        über stdin an den Prozess übergeben; es wird zu keinem Zeitpunkt ein
        Passwort als Kommandozeilenargument übergeben oder geloggt."""
        if not shutil.which("chntpw"):
            return None, "chntpw ist nicht installiert."
        if not shutil.which("pkexec"):
            return None, tr("err_pkexec_missing")
        # Menüfolge: Benutzer ist bereits über -u ausgewählt ->
        # "1" = Passwort löschen, "y" = Bestätigen, "q" = Menü verlassen,
        # "y" = Änderungen in die Hives schreiben
        menu_input = "1\ny\nq\ny\n"
        try:
            proc = subprocess.run(
                ["pkexec", "chntpw", "-u", username, sam_path],
                input=menu_input,
                capture_output=True,
                text=True,
                timeout=30,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            if proc.returncode != 0:
                return None, f"Fehler (Code {proc.returncode}):\n{output}"
            return output, None
        except subprocess.TimeoutExpired:
            return None, "Zeitüberschreitung bei chntpw (dauerte länger als 30 Sekunden)."
        except Exception as e:
            return None, str(e)

    # ─── Worker-Thread ──────────────────────────────────────────────
    class WorkerThread(QThread):
        finished = pyqtSignal(object)
        error = pyqtSignal(str)
        def __init__(self, func, *args, **kwargs):
            super().__init__()
            self.func = func
            self.args = args
            self.kwargs = kwargs
        def run(self):
            try:
                result = self.func(*self.args, **self.kwargs)
                self.finished.emit(result)
            except Exception as e:
                self.error.emit(str(e))

    # ─── Theme-Definitionen ──────────────────────────────────────────
    THEMES = {
        "light": {
            "bg_page": "#f5f4ef", "bg_card": "#ffffff", "bg_header": "#ffffff",
            "bg_distro": "#fef3c7", "bg_log": "#fafaf8", "border_card": "#e5e4de",
            "border_distro": "#fde68a", "border_strong": "#d1d0ca", "divider": "#f0efe9",
            "text_primary": "#1a1a1a", "text_secondary": "#6b7280", "text_hint": "#9ca3af",
            "text_distro": "#92400e", "accent": "#d97706", "accent_hover": "#b45309",
            "accent_press": "#92400e", "accent_light": "#fef3c7", "accent_border": "#fde68a",
            "danger_fg": "#dc2626", "btn_run_fg": "#ffffff", "btn_run_dis_bg": "#e5e4de",
            "btn_run_dis_fg": "#9ca3af", "btn_small_fg": "#6b7280", "btn_session_bg": "#ffffff",
            "btn_logout_fg": "#374151", "btn_reboot_fg": "#d97706", "btn_reboot_hbg": "#fef3c7",
            "btn_reboot_hbd": "#fde68a", "btn_shut_fg": "#dc2626", "btn_shut_hbg": "#fef2f2",
            "btn_shut_hbd": "#fecaca", "log_fg": "#374151", "scroll_bg": "#f5f4ef",
            "scroll_handle": "#d1d0ca", "scroll_hover": "#9ca3af", "cb_border": "#d1d0ca",
            "cb_bg": "#ffffff", "toggle_icon": "🌙", "toggle_tip": "Dunkles Design aktivieren",
        },
        "dark": {
            "bg_page": "#1e1e2e", "bg_card": "#24273a", "bg_header": "#1e1e2e",
            "bg_distro": "#2a2040", "bg_log": "#181825", "border_card": "#363a4f",
            "border_distro": "#494d64", "border_strong": "#494d64", "divider": "#2d3047",
            "text_primary": "#cdd6f4", "text_secondary": "#6e738d", "text_hint": "#494d64",
            "text_distro": "#b8b4e8", "accent": "#8aadf4", "accent_hover": "#a5c0f5",
            "accent_press": "#c6d4f8", "accent_light": "#2a3a5a", "accent_border": "#4a6a9a",
            "danger_fg": "#f38ba8", "btn_run_fg": "#1e1e2e", "btn_run_dis_bg": "#363a4f",
            "btn_run_dis_fg": "#494d64", "btn_small_fg": "#8aadf4", "btn_session_bg": "#313244",
            "btn_logout_fg": "#cdd6f4", "btn_reboot_fg": "#fab387", "btn_reboot_hbg": "#3a2a1a",
            "btn_reboot_hbd": "#6a4a2a", "btn_shut_fg": "#f38ba8", "btn_shut_hbg": "#3a1a1a",
            "btn_shut_hbd": "#6a2a2a", "log_fg": "#a6adc8", "scroll_bg": "#1e1e2e",
            "scroll_handle": "#494d64", "scroll_hover": "#6e738d", "cb_border": "#494d64",
            "cb_bg": "#1e1e2e", "toggle_icon": "☀️", "toggle_tip": "Helles Design aktivieren",
        }
    }

    QSS_TEMPLATE = """
* {{
    font-family: 'Inter', 'Noto Sans', 'Cantarell', 'Segoe UI', sans-serif;
    font-size: 15px;
    color: {text_primary};
}}
QWidget {{ background-color: {bg_page}; }}

/* ─── Menüleiste ─── */
QMenuBar {{
    background-color: {bg_header};
    color: {text_primary};
    font-size: 14px;
    padding: 2px 8px;
    border-bottom: 1px solid {border_card};
}}
QMenuBar::item {{
    background-color: transparent;
    padding: 6px 14px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: {accent_light};
    color: {accent};
}}
QMenuBar::item:pressed {{
    background-color: {accent_light};
}}
QMenu {{
    background-color: {bg_card};
    border: 1px solid {border_card};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    background-color: transparent;
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
    color: {text_primary};
}}
QMenu::item:selected {{
    background-color: {accent_light};
    color: {accent};
}}

/* ─── Übrige Elemente ─── */
QFrame#distroBar {{
    background-color: {bg_distro};
    border: 1px solid {border_distro};
    border-radius: 8px;
}}
QListWidget {{
    background-color: {bg_card};
    border: 1px solid {border_card};
    border-radius: 8px;
    padding: 4px;
    color: {text_primary};
}}
QListWidget::item {{ padding: 6px 8px; }}
QListWidget::item:selected {{
    background-color: {accent_light};
    border: 1px solid {accent_border};
}}
QLabel {{ background: transparent; color: {text_primary}; }}
QLabel#title {{ font-size: 22px; font-weight: 700; color: {text_primary}; }}
QLabel#subtitle {{ font-size: 13px; color: {text_secondary}; }}
QLabel#sectionLabel {{ font-size: 11px; font-weight: 700; color: {text_hint}; letter-spacing: 1px; }}
QLabel#hint {{
    font-size: 14px;
    color: {text_distro};
    background-color: {accent_light};
    border: 1px solid {accent_border};
    border-radius: 6px;
    padding: 10px 14px;
}}
QLabel#distroInfo {{ font-size: 12px; color: {text_distro}; background: transparent; padding: 2px 0; }}
QPushButton#btnSmall {{
    background: transparent;
    color: {btn_small_fg};
    border: 1px solid {border_strong};
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
}}
QPushButton#btnSmall:hover {{ border-color: {accent}; color: {accent}; }}
QPushButton#btnMount {{
    background: transparent;
    color: {text_distro};
    border: 1px solid {border_card};
    border-radius: 8px;
    padding: 10px 20px;
    font-size: 15px;
}}
QPushButton#btnMount:hover {{ background-color: {accent_light}; border-color: {accent_border}; }}
QPushButton#btnReset {{
    background: transparent;
    color: {danger_fg};
    border: 1px solid {border_card};
    border-radius: 8px;
    padding: 10px 20px;
    font-size: 15px;
}}
QPushButton#btnReset:hover {{ background-color: {accent_light}; border-color: {danger_fg}; }}
QPushButton#btnTheme {{
    background: transparent;
    border: 1px solid {border_strong};
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 17px;
    color: {text_primary};
    min-width: 32px;
}}
QPushButton#btnTheme:hover {{ border-color: {accent}; background-color: {accent_light}; }}
QTextEdit {{
    background-color: {bg_log};
    border: 1px solid {border_card};
    border-radius: 8px;
    padding: 8px;
    color: {log_fg};
    font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
    font-size: 13px;
}}
QScrollBar:vertical {{ background: {scroll_bg}; width: 10px; border-radius: 5px; }}
QScrollBar::handle:vertical {{ background: {scroll_handle}; border-radius: 5px; min-height: 20px; }}
QScrollBar::handle:vertical:hover {{ background: {scroll_hover}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QProgressBar {{ background-color: {bg_card}; border: 1px solid {border_card}; border-radius: 6px; height: 20px; }}
QProgressBar::chunk {{ background-color: {accent}; border-radius: 6px; }}
"""

    def build_stylesheet(theme_name):
        return QSS_TEMPLATE.format(**THEMES[theme_name])

    def make_divider(theme_name="light"):
        color = THEMES[theme_name]["divider"]
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"background: {color}; max-height: 1px; border: none;")
        return line

    def make_section_label(text):
        lbl = QLabel(text.upper())
        lbl.setObjectName("sectionLabel")
        return lbl

    def confirm(parent, title, text):
        dlg = QMessageBox(parent)
        dlg.setWindowTitle(title)
        dlg.setIcon(QMessageBox.Icon.Warning)
        dlg.setText(text)
        dlg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        dlg.button(QMessageBox.StandardButton.Yes).setText(tr("settings_ok"))
        dlg.button(QMessageBox.StandardButton.Cancel).setText(tr("settings_cancel"))
        return dlg.exec() == QMessageBox.StandardButton.Yes

    class PasswordDialog(QDialog):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setMinimumWidth(400)
            layout = QVBoxLayout(self)
            form = QFormLayout()
            self.username_label = QLabel(tr("pw_username"))
            self.password_label = QLabel(tr("pw_new_password"))
            self.username_edit = QLineEdit()
            self.password_edit = QLineEdit()
            self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.password_edit.setEnabled(False)
            self.password_edit.setToolTip(tr("pw_hint"))
            form.addRow(self.username_label, self.username_edit)
            form.addRow(self.password_label, self.password_edit)
            layout.addLayout(form)
            self.hint_label = QLabel(tr("pw_hint"))
            self.hint_label.setWordWrap(True)
            self.hint_label.setStyleSheet("color: #6b7280; font-size: 12px;")
            layout.addWidget(self.hint_label)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)
            self.setWindowTitle(tr("pw_dialog_title"))
            self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
            self.cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
            self.ok_button.setText(tr("settings_ok"))
            self.cancel_button.setText(tr("settings_cancel"))

        def retranslate(self):
            self.setWindowTitle(tr("pw_dialog_title"))
            self.username_label.setText(tr("pw_username"))
            self.password_label.setText(tr("pw_new_password"))
            self.hint_label.setText(tr("pw_hint"))
            self.ok_button.setText(tr("settings_ok"))
            self.cancel_button.setText(tr("settings_cancel"))

        def get_data(self):
            return self.username_edit.text().strip(), self.password_edit.text()

    # ─── Hauptfenster ──────────────────────────────────────────────────
    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setMinimumSize(900, 700)
            self.current_sam_path = None
            self.partitions = []
            self._theme_name = "light"
            self._setup_ui()
            self._setup_menu()
            self._apply_theme()
            self.retranslate_ui()
            self.refresh_partitions()

        def _setup_menu(self):
            menubar = self.menuBar()
            self.file_menu = menubar.addMenu(tr("menu_file"))

            # Sprache direkt als Flyout-Untermenü im "Datei"-Menü (kein separates
            # Einstellungen-Fenster mehr) – Auswahl wirkt sofort.
            self.language_menu = self.file_menu.addMenu(tr("menu_language"))
            self.language_group = QActionGroup(self)
            self.language_group.setExclusive(True)
            self.language_actions = {}
            for code, native_name in LANGUAGE_NAMES.items():
                action = QAction(native_name, self, checkable=True)
                action.setChecked(code == current_lang)
                action.triggered.connect(lambda checked, c=code: self.on_language_selected(c))
                self.language_group.addAction(action)
                self.language_menu.addAction(action)
                self.language_actions[code] = action

            self.file_menu.addSeparator()
            self.quit_action = QAction(tr("menu_quit"), self)
            self.quit_action.triggered.connect(self.close)
            self.file_menu.addAction(self.quit_action)

            self.help_menu = menubar.addMenu(tr("menu_help"))
            self.anleitung_action = QAction(tr("menu_anleitung"), self)
            self.anleitung_action.triggered.connect(self.show_help)
            self.help_menu.addAction(self.anleitung_action)
            self.help_menu.addSeparator()
            self.about_action = QAction(tr("menu_about"), self)
            self.about_action.triggered.connect(self.show_about)
            self.help_menu.addAction(self.about_action)

        def retranslate_ui(self):
            self.setWindowTitle(tr("window_title", distro=DISTRO_NAME))
            self.title_label.setText(tr("title_label"))
            self.subtitle_label.setText(tr("subtitle_label", distro=DISTRO_NAME))
            self.distro_label.setText(tr("distro_info",
                                         name=DISTRO_NAME,
                                         chntpw='✔' if shutil.which('chntpw') else '✗',
                                         udisksctl='✔' if shutil.which('udisksctl') else '✗'))
            self.hint_label.setText(tr("hint_text"))
            self.section_partitions_label.setText(tr("section_partitions"))
            self.refresh_btn.setText(tr("btn_refresh"))
            self.mount_btn.setText(tr("btn_mount"))
            self.unmount_btn.setText(tr("btn_unmount"))
            self.reset_btn.setText(tr("btn_reset"))
            self.section_log_label.setText(tr("section_log"))
            self.log.setPlaceholderText(tr("log_placeholder"))
            self.file_menu.setTitle(tr("menu_file"))
            self.language_menu.setTitle(tr("menu_language"))
            self.quit_action.setText(tr("menu_quit"))
            self.help_menu.setTitle(tr("menu_help"))
            self.anleitung_action.setText(tr("menu_anleitung"))
            self.about_action.setText(tr("menu_about"))

        def _setup_ui(self):
            central = QWidget()
            self.setCentralWidget(central)
            root = QVBoxLayout(central)
            root.setContentsMargins(24, 20, 24, 20)
            root.setSpacing(16)

            # Header
            hdr = QHBoxLayout()
            self.title_label = QLabel()
            self.title_label.setObjectName("title")
            self.subtitle_label = QLabel()
            self.subtitle_label.setObjectName("subtitle")
            self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.btn_theme = QPushButton()
            self.btn_theme.setObjectName("btnTheme")
            self.btn_theme.setFixedSize(40, 36)
            self.btn_theme.clicked.connect(self._toggle_theme)
            hdr.addWidget(self.title_label)
            hdr.addStretch()
            hdr.addWidget(self.subtitle_label)
            hdr.addWidget(self.btn_theme)
            root.addLayout(hdr)

            # Distro-Bar
            distro_bar = QFrame()
            distro_bar.setObjectName("distroBar")
            db_layout = QHBoxLayout(distro_bar)
            db_layout.setContentsMargins(12, 8, 12, 8)
            self.distro_label = QLabel()
            self.distro_label.setObjectName("distroInfo")
            db_layout.addWidget(self.distro_label)
            root.addWidget(distro_bar)
            root.addWidget(make_divider(self._theme_name))

            # Hinweis
            self.hint_label = QLabel()
            self.hint_label.setObjectName("hint")
            self.hint_label.setWordWrap(True)
            root.addWidget(self.hint_label)
            root.addWidget(make_divider(self._theme_name))

            # Partitionenliste
            self.section_partitions_label = make_section_label("")
            root.addWidget(self.section_partitions_label)
            self.list_widget = QListWidget()
            self.list_widget.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
            root.addWidget(self.list_widget)
            self.progress = QProgressBar()
            self.progress.setVisible(False)
            root.addWidget(self.progress)

            # Buttons
            btn_row = QHBoxLayout()
            self.refresh_btn = QPushButton()
            self.refresh_btn.setObjectName("btnSmall")
            self.refresh_btn.clicked.connect(self.refresh_partitions)
            self.mount_btn = QPushButton()
            self.mount_btn.setObjectName("btnMount")
            self.mount_btn.setEnabled(False)
            self.mount_btn.clicked.connect(self.on_mount_clicked)
            self.reset_btn = QPushButton()
            self.reset_btn.setObjectName("btnReset")
            self.reset_btn.setEnabled(False)
            self.reset_btn.clicked.connect(self.on_reset_clicked)
            self.unmount_btn = QPushButton()
            self.unmount_btn.setObjectName("btnSmall")
            self.unmount_btn.clicked.connect(self.on_unmount_clicked)
            btn_row.addWidget(self.refresh_btn)
            btn_row.addWidget(self.mount_btn)
            btn_row.addWidget(self.unmount_btn)
            btn_row.addWidget(self.reset_btn)
            root.addLayout(btn_row)
            root.addWidget(make_divider(self._theme_name))

            # Log
            self.section_log_label = make_section_label("")
            root.addWidget(self.section_log_label)
            self.log = QTextEdit()
            self.log.setReadOnly(True)
            self.log.setMinimumHeight(150)
            root.addWidget(self.log)

        def _apply_theme(self):
            t = self._theme_name
            self.setStyleSheet(build_stylesheet(t))
            self.btn_theme.setText(THEMES[t]["toggle_icon"])
            self.btn_theme.setToolTip(THEMES[t]["toggle_tip"])

        def _toggle_theme(self):
            self._theme_name = "dark" if self._theme_name == "light" else "light"
            self._apply_theme()

        # ─── Sprache ───────────────────────────────────────────────────
        def on_language_selected(self, code):
            global current_lang
            if code == current_lang:
                return
            current_lang = code
            save_config({"language": current_lang})
            self.retranslate_ui()

        # ─── Hilfe ─────────────────────────────────────────────────────
        def show_help(self):
            help_text = tr("help_text")
            dlg = QMessageBox(self)
            dlg.setWindowTitle(tr("help_title"))
            dlg.setText("")
            text_edit = QTextEdit()
            text_edit.setHtml(help_text)
            text_edit.setReadOnly(True)
            text_edit.setMinimumSize(600, 400)
            dlg.layout().addWidget(text_edit, 0, 0, 1, dlg.layout().columnCount())
            dlg.exec()

        def show_about(self):
            about_text = tr("about_text")
            dlg = QMessageBox(self)
            dlg.setWindowTitle(tr("about_title"))
            dlg.setIcon(QMessageBox.Icon.Information)
            dlg.setTextFormat(Qt.TextFormat.RichText)
            dlg.setText(f"<div style='font-size:9pt;'>{about_text}</div>")
            dlg.exec()

        # ─── Partitionen laden ─────────────────────────────────────────
        def _worker_busy(self):
            return getattr(self, "worker", None) is not None and self.worker.isRunning()

        def refresh_partitions(self):
            if self._worker_busy():
                return
            self.progress.setVisible(True)
            self.progress.setRange(0, 0)
            self.refresh_btn.setEnabled(False)
            self.mount_btn.setEnabled(False)
            self.reset_btn.setEnabled(False)
            self.log.clear()
            self.worker = WorkerThread(get_windows_partitions)
            self.worker.finished.connect(self.on_partitions_loaded)
            self.worker.error.connect(self.on_worker_error)
            self.worker.start()

        def on_partitions_loaded(self, partitions):
            self.progress.setVisible(False)
            self.refresh_btn.setEnabled(True)
            self.partitions = partitions
            self.list_widget.clear()
            if not partitions:
                self.list_widget.addItem(tr("err_no_partition"))
                self.mount_btn.setEnabled(False)
                self.reset_btn.setEnabled(False)
                return
            for p in partitions:
                status = f"{p['device']}  ({p['fstype']})  {p['size_gb']} GB"
                if p['label']:
                    status += f"  [{p['label']}]"
                if p['mountpoint']:
                    status += f"  eingehängt unter {p['mountpoint']}"
                else:
                    status += "  nicht eingehängt"
                item = QListWidgetItem(status)
                item.setData(Qt.ItemDataRole.UserRole, p)
                self.list_widget.addItem(item)
            self.mount_btn.setEnabled(True)
            self.current_sam_path = None
            self.reset_btn.setEnabled(False)

        def on_worker_error(self, error_msg):
            self.progress.setVisible(False)
            self.refresh_btn.setEnabled(True)
            self.mount_btn.setEnabled(True)
            QMessageBox.critical(self, tr("err_mount_failed"), error_msg)

        # ─── Mount ─────────────────────────────────────────────────────
        def on_mount_clicked(self):
            if self._worker_busy():
                return
            selected = self.list_widget.currentItem()
            if not selected:
                QMessageBox.information(self, tr("title_info"), tr("info_select_partition"))
                return
            part = selected.data(Qt.ItemDataRole.UserRole)
            if not part:
                return
            device = part["device"]
            mountpoint = part["mountpoint"]
            if mountpoint and Path(mountpoint).is_dir():
                if not self._confirm_hiberfil(mountpoint):
                    return
                sam_path = find_sam_file_on_mount(mountpoint)
                if sam_path:
                    self.show_user_list(sam_path)
                    return
                else:
                    QMessageBox.critical(self, tr("err_mount_failed"), tr("err_no_sam", path=mountpoint))
                    return
            reply = QMessageBox.question(self, tr("title_confirm"),
                                         tr("info_mount_confirm", device=device),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return
            self.progress.setVisible(True)
            self.progress.setRange(0, 0)
            self.mount_btn.setEnabled(False)
            self.refresh_btn.setEnabled(False)
            self.worker = WorkerThread(mount_partition, device)
            self.worker.finished.connect(lambda res: self.on_mount_finished(res, device))
            self.worker.error.connect(self.on_worker_error)
            self.worker.start()

        def _confirm_hiberfil(self, mount_path):
            """Warnt, falls die Partition im Ruhezustand/Schnellstart ist.
            Gibt True zurück, wenn fortgefahren werden soll."""
            if not hiberfil_present(mount_path):
                return True
            reply = QMessageBox.warning(self, tr("warn_hiberfil_title"), tr("warn_hiberfil_text"),
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            return reply == QMessageBox.StandardButton.Yes

        def on_mount_finished(self, result, device):
            self.progress.setVisible(False)
            self.mount_btn.setEnabled(True)
            self.refresh_btn.setEnabled(True)
            if result is None:
                return
            mount_path, error = result
            if error:
                QMessageBox.critical(self, tr("err_mount_failed"), tr("err_mount_detail", device=device, error=error))
                return
            if not mount_path:
                QMessageBox.critical(self, tr("err_mount_failed"), tr("err_mount_point"))
                return
            if not self._confirm_hiberfil(mount_path):
                return
            sam_path = find_sam_file_on_mount(mount_path)
            if sam_path:
                self.show_user_list(sam_path)
                self.refresh_partitions()
            else:
                QMessageBox.critical(self, tr("err_mount_failed"), tr("err_no_sam", path=mount_path))

        # ─── Aushängen ──────────────────────────────────────────────────
        def on_unmount_clicked(self):
            selected = self.list_widget.currentItem()
            if not selected:
                QMessageBox.information(self, tr("title_info"), tr("info_select_partition"))
                return
            part = selected.data(Qt.ItemDataRole.UserRole)
            if not part or not part.get("mountpoint"):
                return
            device = part["device"]
            reply = QMessageBox.question(self, tr("title_confirm"),
                                         tr("info_unmount_confirm", device=device),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return
            ok, error = unmount_partition(device)
            if ok:
                self.log.append(tr("info_unmount_success", device=device))
                self.current_sam_path = None
                self.reset_btn.setEnabled(False)
                self.refresh_partitions()
            else:
                QMessageBox.critical(self, tr("err_unmount_failed"), error or "")

        # ─── Benutzerliste ────────────────────────────────────────────
        def show_user_list(self, sam_path):
            self.current_sam_path = sam_path
            self.reset_btn.setEnabled(True)
            self.log.append(tr("info_log_sam", path=sam_path))
            output, error = run_chntpw_command(["-l", sam_path])
            if error:
                QMessageBox.critical(self, tr("err_chntpw_failed"), error)
                return
            self.log.append(tr("info_log_userlist", output=output))
            dialog = QMessageBox(self)
            dialog.setWindowTitle(tr("section_partitions"))
            dialog.setText(tr("info_log_sam", path=sam_path))
            text_edit = QTextEdit()
            text_edit.setPlainText(output)
            text_edit.setReadOnly(True)
            dialog.layout().addWidget(text_edit, 0, 0, 1, dialog.layout().columnCount())
            dialog.exec()

        # ─── Passwort zurücksetzen ────────────────────────────────────
        def on_reset_clicked(self):
            if not self.current_sam_path:
                QMessageBox.critical(self, tr("title_warning"), tr("err_sam_not_found"))
                return
            dialog = PasswordDialog(self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            username, _ignored_password = dialog.get_data()
            if not username:
                QMessageBox.warning(self, tr("title_warning"), tr("err_username_empty"))
                return
            reply = QMessageBox.question(self, tr("title_confirm"),
                                         tr("info_reset_confirm", username=username),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return

            backup_ok, backup_path = backup_sam_file(self.current_sam_path)
            if backup_ok:
                self.log.append(tr("info_backup_created", path=backup_path))
            else:
                self.log.append(tr("info_backup_failed"))

            self.log.append(tr("info_log_reset", username=username))
            output, error = run_chntpw_reset_password(self.current_sam_path, username)
            if error:
                QMessageBox.critical(self, tr("err_reset_failed"), error)
                self.log.append(tr("info_log_error", error=error))
            else:
                self.log.append(tr("info_reset_cleared", username=username))
                QMessageBox.information(self, tr("title_success"),
                                        tr("info_reset_cleared", username=username))

    # ─── App starten ──────────────────────────────────────────────────
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()