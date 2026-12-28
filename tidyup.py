#!/usr/bin/env python3
"""tidyup - sorts a folder by rules. Nothing moves until you say "y"."""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import termios
import time
import tty
import unicodedata
from pathlib import Path

__version__ = "0.3.0"

RULES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".heic", ".webp"},
    "Documents": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Installers": {".dmg", ".pkg", ".exe", ".msi"},
    "Videos": {".mp4", ".mov", ".mkv", ".avi", ".webm"},
    "Music": {".mp3", ".wav", ".m4a", ".flac", ".aac"},
}
SCREENSHOT_PREFIXES = (
    "screenshot", "screen shot", "cleanshot", "ekran resmi", "ekran görüntüsü",
    "bildschirmfoto", "capture d’écran", "capture d'écran", "captura de pantalla",
)
LOG_NAME = ".tidyup-log.json"
DELAYS = (0, 3600, 86400, 604800)


TEXT = {
    "en": {
        "name": "English",
        "staying": "Staying",
        "more": "+{n} more",
        "summary": "To move: {n}, staying: {s}.",
        "untouched": "No files were touched.",
        "nothing": "Nothing to move.",
        "continue": "Continue?",
        "cancelled": "Cancelled. No files were touched.",
        "link": "{t} is a symlink",
        "move_failed": "Could not move: {name} ({why})",
        "moved": "Files moved: {n}",
        "no_back": "Nothing to undo.",
        "missing": "Not found, skipped: {name}",
        "back_failed": "Could not restore: {name} ({why})",
        "restored": "Files restored: {n}",
        "refused": "launchd rejected the folder",
        "on": "● managed",
        "off": "○ not managed",
        "status": "Status",
        "m_move": "Move now",
        "m_start": "Turn on automatic sorting",
        "m_stop": "Turn off automatic sorting",
        "m_back": "Undo",
        "m_lang": "Language",
        "m_quit": "Quit",
        "enter": "Press Enter to continue",
        "ask_start": "Listed files move now, new files as they arrive. Turn it on?",
        "unsafe": "This folder cannot be managed automatically.",
        "started": "Automatic sorting is on.",
        "stopped": "Automatic sorting is off.",
        "not_managed": "This folder is not managed.",
        "failed": "Failed: {folder} ({why})",
        "bad_log": "Log file is corrupted: {path}",
        "h_folder": "folder (default: current folder)",
        "h_move": "move files once, after asking",
        "h_back": "undo the last move",
        "h_stop": "stop managing the folder",
        "h_lang": "change the language",
        "m_rules": "My rules",
        "m_dupes": "Find duplicates",
        "m_folders": "Managed folders",
        "m_return": "Back",
        "r_title": "Your rules",
        "r_none": "You have no rules of your own yet.",
        "r_add": "Add a rule",
        "r_remove": "Remove a rule",
        "r_folder": "Folder name (e.g. Books)",
        "r_exts": "Extensions (e.g. .epub .mobi)",
        "r_added": "Added: {folder} ← {exts}",
        "r_removed": "Removed: {folder}",
        "r_bad": "Invalid folder name or extension.",
        "r_unknown": "No such rule: {folder}",
        "bad_rules": "Rules file is corrupted: {path}",
        "l_none": "No folders are managed.",
        "l_title": "Managed folders",
        "l_stop": "Select a folder to stop managing it",
        "d_none": "No duplicates found.",
        "d_title": "Identical files (nothing is deleted)",
        "d_searching": "Searching...",
        "notify": "Files sorted: {n}",
        "h_list": "list managed folders",
        "h_add": "add your own rule",
        "h_remove": "remove one of your rules",
        "h_rules": "show your rules",
        "h_dupes": "find identical files",
        "wait_ask": "When should new files move?",
        "wait_0": "Right away",
        "wait_3600": "After 1 hour",
        "wait_86400": "After 1 day",
        "wait_604800": "After 1 week",
        "ask_start_later": "Listed files move now, new files: {delay}. Turn it on?",
    },
    "tr": {
        "name": "Türkçe",
        "staying": "Kalacak",
        "more": "+{n} dosya daha",
        "summary": "{n} dosya taşınacak, {s} dosya yerinde kalacak.",
        "untouched": "Hiçbir dosyaya dokunulmadı.",
        "nothing": "Taşınacak dosya yok.",
        "continue": "Devam edilsin mi?",
        "cancelled": "Vazgeçildi. Hiçbir dosyaya dokunulmadı.",
        "link": "{t} bir kısayol",
        "move_failed": "Taşınamadı: {name} ({why})",
        "moved": "{n} dosya taşındı.",
        "no_back": "Geri alınacak bir şey yok.",
        "missing": "Bulunamadı, atlandı: {name}",
        "back_failed": "Geri alınamadı: {name} ({why})",
        "restored": "{n} dosya geri alındı.",
        "refused": "launchd klasörü kabul etmedi",
        "on": "● yönetiliyor",
        "off": "○ yönetilmiyor",
        "status": "Durum",
        "m_move": "Şimdi taşı",
        "m_start": "Otomatik yönetimi aç",
        "m_stop": "Otomatik yönetimi kapat",
        "m_back": "Geri al",
        "m_lang": "Dil",
        "m_quit": "Çıkış",
        "enter": "Devam için Enter",
        "ask_start": "Listedekiler şimdi, yeni dosyalar geldikçe taşınacak. Açılsın mı?",
        "unsafe": "Bu klasör otomatik yönetime uygun değil.",
        "started": "Otomatik yönetim açıldı.",
        "stopped": "Otomatik yönetim kapatıldı.",
        "not_managed": "Bu klasör zaten yönetilmiyor.",
        "failed": "İşlem yapılamadı: {folder} ({why})",
        "bad_log": "Kayıt dosyası bozuk: {path}",
        "h_folder": "klasör (boşsa bulunduğun klasör)",
        "h_move": "onay alıp dosyaları bir kez taşır",
        "h_back": "son taşımayı geri alır",
        "h_stop": "klasörü yönetmeyi bırakır",
        "h_lang": "dili değiştirir",
        "m_rules": "Kurallarım",
        "m_dupes": "Kopyaları bul",
        "m_folders": "Yönetilen klasörler",
        "m_return": "Geri dön",
        "r_title": "Kendi kuralların",
        "r_none": "Henüz kendi kuralın yok.",
        "r_add": "Kural ekle",
        "r_remove": "Kural sil",
        "r_folder": "Klasör adı (örn. Kitaplar)",
        "r_exts": "Uzantılar (örn. .epub .mobi)",
        "r_added": "Eklendi: {folder} ← {exts}",
        "r_removed": "Silindi: {folder}",
        "r_bad": "Geçersiz klasör adı veya uzantı.",
        "r_unknown": "Böyle bir kural yok: {folder}",
        "bad_rules": "Kural dosyası bozuk: {path}",
        "l_none": "Yönetilen klasör yok.",
        "l_title": "Yönetilen klasörler",
        "l_stop": "Yönetimi kapatmak için bir klasör seç",
        "d_none": "Kopya dosya bulunamadı.",
        "d_title": "Aynı içerikli dosyalar (hiçbiri silinmez)",
        "d_searching": "Aranıyor...",
        "notify": "{n} dosya düzenlendi",
        "h_list": "yönetilen klasörleri listeler",
        "h_add": "kendi kuralını ekler",
        "h_remove": "kendi kuralını siler",
        "h_rules": "kurallarını gösterir",
        "h_dupes": "aynı içerikli dosyaları bulur",
        "wait_ask": "Yeni dosyalar ne zaman taşınsın?",
        "wait_0": "Hemen",
        "wait_3600": "1 saat sonra",
        "wait_86400": "1 gün sonra",
        "wait_604800": "1 hafta sonra",
        "ask_start_later": "Listedekiler şimdi taşınacak, yeni dosyalar: {delay}. Açılsın mı?",
    },
    "de": {
        "name": "Deutsch",
        "staying": "Bleibt",
        "more": "+{n} weitere Dateien",
        "summary": "Zu verschieben: {n}, bleiben: {s}.",
        "untouched": "Keine Datei wurde verändert.",
        "nothing": "Nichts zu verschieben.",
        "continue": "Fortfahren?",
        "cancelled": "Abgebrochen. Keine Datei wurde verändert.",
        "link": "{t} ist eine Verknüpfung",
        "move_failed": "Nicht verschoben: {name} ({why})",
        "moved": "Verschobene Dateien: {n}",
        "no_back": "Nichts rückgängig zu machen.",
        "missing": "Nicht gefunden, übersprungen: {name}",
        "back_failed": "Nicht wiederhergestellt: {name} ({why})",
        "restored": "Wiederhergestellte Dateien: {n}",
        "refused": "launchd hat den Ordner abgelehnt",
        "on": "● wird verwaltet",
        "off": "○ nicht verwaltet",
        "status": "Status",
        "m_move": "Jetzt verschieben",
        "m_start": "Automatisches Sortieren einschalten",
        "m_stop": "Automatisches Sortieren ausschalten",
        "m_back": "Rückgängig",
        "m_lang": "Sprache",
        "m_quit": "Beenden",
        "enter": "Weiter mit Enter",
        "ask_start": "Die aufgelisteten Dateien werden jetzt verschoben, neue bei Eingang. Einschalten?",
        "unsafe": "Dieser Ordner kann nicht automatisch verwaltet werden.",
        "started": "Automatisches Sortieren ist an.",
        "stopped": "Automatisches Sortieren ist aus.",
        "not_managed": "Dieser Ordner wird nicht verwaltet.",
        "failed": "Fehlgeschlagen: {folder} ({why})",
        "bad_log": "Protokolldatei ist beschädigt: {path}",
        "h_folder": "Ordner (Standard: aktueller Ordner)",
        "h_move": "Dateien nach Rückfrage einmal verschieben",
        "h_back": "letzte Verschiebung rückgängig machen",
        "h_stop": "Ordner nicht mehr verwalten",
        "h_lang": "Sprache ändern",
        "m_rules": "Meine Regeln",
        "m_dupes": "Duplikate suchen",
        "m_folders": "Verwaltete Ordner",
        "m_return": "Zurück",
        "r_title": "Deine Regeln",
        "r_none": "Du hast noch keine eigenen Regeln.",
        "r_add": "Regel hinzufügen",
        "r_remove": "Regel entfernen",
        "r_folder": "Ordnername (z. B. Bücher)",
        "r_exts": "Endungen (z. B. .epub .mobi)",
        "r_added": "Hinzugefügt: {folder} ← {exts}",
        "r_removed": "Entfernt: {folder}",
        "r_bad": "Ungültiger Ordnername oder ungültige Endung.",
        "r_unknown": "Keine solche Regel: {folder}",
        "bad_rules": "Regeldatei ist beschädigt: {path}",
        "l_none": "Keine Ordner werden verwaltet.",
        "l_title": "Verwaltete Ordner",
        "l_stop": "Ordner wählen, um die Verwaltung zu beenden",
        "d_none": "Keine Duplikate gefunden.",
        "d_title": "Identische Dateien (nichts wird gelöscht)",
        "d_searching": "Suche läuft...",
        "notify": "Sortierte Dateien: {n}",
        "h_list": "verwaltete Ordner anzeigen",
        "h_add": "eigene Regel hinzufügen",
        "h_remove": "eigene Regel entfernen",
        "h_rules": "eigene Regeln anzeigen",
        "h_dupes": "identische Dateien suchen",
        "wait_ask": "Wann sollen neue Dateien verschoben werden?",
        "wait_0": "Sofort",
        "wait_3600": "Nach 1 Stunde",
        "wait_86400": "Nach 1 Tag",
        "wait_604800": "Nach 1 Woche",
        "ask_start_later": "Die aufgelisteten Dateien werden jetzt verschoben, neue: {delay}. Einschalten?",
    },
    "fr": {
        "name": "Français",
        "staying": "Restent",
        "more": "+{n} autres fichiers",
        "summary": "À déplacer : {n}, à laisser : {s}.",
        "untouched": "Aucun fichier n'a été modifié.",
        "nothing": "Rien à déplacer.",
        "continue": "Continuer ?",
        "cancelled": "Annulé. Aucun fichier n'a été modifié.",
        "link": "{t} est un lien symbolique",
        "move_failed": "Déplacement impossible : {name} ({why})",
        "moved": "Fichiers déplacés : {n}",
        "no_back": "Rien à annuler.",
        "missing": "Introuvable, ignoré : {name}",
        "back_failed": "Restauration impossible : {name} ({why})",
        "restored": "Fichiers restaurés : {n}",
        "refused": "launchd a refusé le dossier",
        "on": "● géré",
        "off": "○ non géré",
        "status": "État",
        "m_move": "Déplacer maintenant",
        "m_start": "Activer le tri automatique",
        "m_stop": "Désactiver le tri automatique",
        "m_back": "Annuler",
        "m_lang": "Langue",
        "m_quit": "Quitter",
        "enter": "Appuyez sur Entrée pour continuer",
        "ask_start": "Les fichiers listés sont déplacés maintenant, les nouveaux à leur arrivée. Activer ?",
        "unsafe": "Ce dossier ne peut pas être géré automatiquement.",
        "started": "Tri automatique activé.",
        "stopped": "Tri automatique désactivé.",
        "not_managed": "Ce dossier n'est pas géré.",
        "failed": "Échec : {folder} ({why})",
        "bad_log": "Le journal est corrompu : {path}",
        "h_folder": "dossier (par défaut : dossier courant)",
        "h_move": "déplacer une fois, après confirmation",
        "h_back": "annuler le dernier déplacement",
        "h_stop": "ne plus gérer le dossier",
        "h_lang": "changer de langue",
        "m_rules": "Mes règles",
        "m_dupes": "Chercher les doublons",
        "m_folders": "Dossiers gérés",
        "m_return": "Retour",
        "r_title": "Vos règles",
        "r_none": "Vous n'avez pas encore de règle.",
        "r_add": "Ajouter une règle",
        "r_remove": "Supprimer une règle",
        "r_folder": "Nom du dossier (ex. Livres)",
        "r_exts": "Extensions (ex. .epub .mobi)",
        "r_added": "Ajouté : {folder} ← {exts}",
        "r_removed": "Supprimé : {folder}",
        "r_bad": "Nom de dossier ou extension non valide.",
        "r_unknown": "Règle introuvable : {folder}",
        "bad_rules": "Le fichier de règles est corrompu : {path}",
        "l_none": "Aucun dossier n'est géré.",
        "l_title": "Dossiers gérés",
        "l_stop": "Choisissez un dossier à ne plus gérer",
        "d_none": "Aucun doublon trouvé.",
        "d_title": "Fichiers identiques (rien n'est supprimé)",
        "d_searching": "Recherche...",
        "notify": "Fichiers triés : {n}",
        "h_list": "lister les dossiers gérés",
        "h_add": "ajouter une règle",
        "h_remove": "supprimer une règle",
        "h_rules": "afficher vos règles",
        "h_dupes": "chercher les fichiers identiques",
        "wait_ask": "Quand déplacer les nouveaux fichiers ?",
        "wait_0": "Tout de suite",
        "wait_3600": "Après 1 heure",
        "wait_86400": "Après 1 jour",
        "wait_604800": "Après 1 semaine",
        "ask_start_later": "Les fichiers listés sont déplacés maintenant, les nouveaux : {delay}. Activer ?",
    },
    "es": {
        "name": "Español",
        "staying": "Se quedan",
        "more": "+{n} archivos más",
        "summary": "Por mover: {n}, se quedan: {s}.",
        "untouched": "No se ha tocado ningún archivo.",
        "nothing": "No hay nada que mover.",
        "continue": "¿Continuar?",
        "cancelled": "Cancelado. No se ha tocado ningún archivo.",
        "link": "{t} es un enlace simbólico",
        "move_failed": "No se pudo mover: {name} ({why})",
        "moved": "Archivos movidos: {n}",
        "no_back": "No hay nada que deshacer.",
        "missing": "No encontrado, omitido: {name}",
        "back_failed": "No se pudo restaurar: {name} ({why})",
        "restored": "Archivos restaurados: {n}",
        "refused": "launchd rechazó la carpeta",
        "on": "● gestionada",
        "off": "○ no gestionada",
        "status": "Estado",
        "m_move": "Mover ahora",
        "m_start": "Activar orden automático",
        "m_stop": "Desactivar orden automático",
        "m_back": "Deshacer",
        "m_lang": "Idioma",
        "m_quit": "Salir",
        "enter": "Pulsa Enter para continuar",
        "ask_start": "Los archivos listados se mueven ahora y los nuevos al llegar. ¿Activar?",
        "unsafe": "Esta carpeta no se puede gestionar automáticamente.",
        "started": "Orden automático activado.",
        "stopped": "Orden automático desactivado.",
        "not_managed": "Esta carpeta no está gestionada.",
        "failed": "Error: {folder} ({why})",
        "bad_log": "El registro está dañado: {path}",
        "h_folder": "carpeta (por defecto: la actual)",
        "h_move": "mover una vez, tras confirmar",
        "h_back": "deshacer el último movimiento",
        "h_stop": "dejar de gestionar la carpeta",
        "h_lang": "cambiar el idioma",
        "m_rules": "Mis reglas",
        "m_dupes": "Buscar duplicados",
        "m_folders": "Carpetas gestionadas",
        "m_return": "Volver",
        "r_title": "Tus reglas",
        "r_none": "Todavía no tienes reglas propias.",
        "r_add": "Añadir regla",
        "r_remove": "Eliminar regla",
        "r_folder": "Nombre de carpeta (p. ej. Libros)",
        "r_exts": "Extensiones (p. ej. .epub .mobi)",
        "r_added": "Añadido: {folder} ← {exts}",
        "r_removed": "Eliminado: {folder}",
        "r_bad": "Nombre de carpeta o extensión no válidos.",
        "r_unknown": "No existe la regla: {folder}",
        "bad_rules": "El archivo de reglas está dañado: {path}",
        "l_none": "No hay carpetas gestionadas.",
        "l_title": "Carpetas gestionadas",
        "l_stop": "Elige una carpeta para dejar de gestionarla",
        "d_none": "No se encontraron duplicados.",
        "d_title": "Archivos idénticos (no se borra nada)",
        "d_searching": "Buscando...",
        "notify": "Archivos ordenados: {n}",
        "h_list": "listar carpetas gestionadas",
        "h_add": "añadir una regla propia",
        "h_remove": "eliminar una regla propia",
        "h_rules": "mostrar tus reglas",
        "h_dupes": "buscar archivos idénticos",
        "wait_ask": "¿Cuándo mover los archivos nuevos?",
        "wait_0": "Enseguida",
        "wait_3600": "Tras 1 hora",
        "wait_86400": "Tras 1 día",
        "wait_604800": "Tras 1 semana",
        "ask_start_later": "Los archivos listados se mueven ahora, los nuevos: {delay}. ¿Activar?",
    },
}
lang = "en"


def t(key: str, **values: object) -> str:
    return TEXT[lang].get(key, TEXT["en"][key]).format(**values)


def config_path() -> Path:
    return Path.home() / ".tidyup" / "config.json"


def saved_lang() -> str | None:
    try:
        value = json.loads(config_path().read_text(encoding="utf-8"))["lang"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return value if value in TEXT else None


def choose_lang() -> None:
    global lang
    if not sys.stdin.isatty():
        return
    codes = list(TEXT)
    names = [TEXT[code]["name"] for code in codes]
    chosen = pick(lambda: print(f"\n  {t('m_lang')}"), names, codes.index(lang))
    if chosen is None:
        return
    lang = codes[chosen]
    config_path().parent.mkdir(exist_ok=True)
    config_path().write_text(json.dumps({"lang": lang}), encoding="utf-8")


BLUE, GREEN, YELLOW, RED, BOLD, DIM = "34", "32", "33", "31", "1", "2"


def color(text: str, code: str, stream=None) -> str:
    stream = stream or sys.stdout
    if not stream.isatty() or "NO_COLOR" in os.environ:
        return text
    return f"\033[{code}m{text}\033[0m"


def clean(name: str) -> str:
    return "".join(c if c.isprintable() else "?" for c in name)


def error(message: str) -> None:
    print(color(clean(message), RED, sys.stderr), file=sys.stderr)


CLEAR = "\033[2J\033[H"


def read_key() -> str:
    keys = os.read(sys.stdin.fileno(), 8).decode(errors="ignore")
    names = {
        "\x1b[A": "up", "\x1bOA": "up", "k": "up",
        "\x1b[B": "down", "\x1bOB": "down", "j": "down",
        "\n": "enter", "\r": "enter",
        "\x1b": "quit", "q": "quit",
    }
    return names.get(keys, keys)


def pick(header, options: list[str], index: int = 0) -> int | None:
    handle = sys.stdin.fileno()
    old = termios.tcgetattr(handle)
    try:
        tty.setcbreak(handle)
        while True:
            print(CLEAR, end="")
            header()
            print()
            for number, label in enumerate(options):
                if number == index:
                    print(f"  {color('❯', GREEN)} {color(label, BOLD)}")
                else:
                    print(f"    {label}")
            print("\n  " + color("↑/↓  Enter  q", DIM), flush=True)
            key = read_key()
            if key == "up":
                index = (index - 1) % len(options)
            elif key == "down":
                index = (index + 1) % len(options)
            elif key == "enter":
                return index
            elif key == "quit":
                return None
    finally:
        termios.tcsetattr(handle, termios.TCSADRAIN, old)


class RulesError(ValueError):
    pass


def rules_path() -> Path:
    return Path.home() / ".tidyup" / "rules.json"


def load_rules() -> dict[str, list[str]]:
    try:
        data = json.loads(rules_path().read_text(encoding="utf-8"))
        if not all(valid_folder(k) and all(isinstance(e, str) for e in v) for k, v in data.items()):
            raise RulesError
    except FileNotFoundError:
        return {}
    except (ValueError, TypeError, AttributeError) as exc:
        raise RulesError from exc
    return data


def save_rules(rules: dict[str, list[str]]) -> None:
    rules_path().parent.mkdir(exist_ok=True)
    temp = rules_path().with_suffix(".tmp")
    temp.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(rules_path())


def valid_folder(name: str) -> bool:
    return bool(name) and "/" not in name and not name.startswith(".") and name.isprintable()


def add_rule(folder: str, extensions: list[str]) -> bool:
    folder = folder.strip()
    exts = ["." + e.strip().lower().lstrip(".") for e in extensions if e.strip(" .,")]
    exts = [e.rstrip(",") for e in exts]
    if not valid_folder(folder) or not exts or any("/" in e or e.count(".") != 1 for e in exts):
        error(t("r_bad"))
        return False
    rules = load_rules()
    rules = {k: [e for e in v if e not in exts] for k, v in rules.items()}
    rules[folder] = sorted(set(rules.get(folder, []) + exts))
    save_rules({k: v for k, v in rules.items() if v})
    print(color(t("r_added", folder=folder, exts=" ".join(exts)), GREEN))
    return True


def remove_rule(folder: str) -> bool:
    rules = load_rules()
    if folder not in rules:
        error(t("r_unknown", folder=folder))
        return False
    del rules[folder]
    save_rules(rules)
    print(color(t("r_removed", folder=folder), GREEN))
    return True


def show_rules() -> None:
    rules = load_rules()
    if not rules:
        print(f"  {t('r_none')}")
    for folder, exts in sorted(rules.items()):
        print(f"  {color(folder, BLUE)}   {' '.join(exts)}")


def target_for(name: str, custom: dict[str, list[str]] | None = None) -> str | None:
    name = unicodedata.normalize("NFC", name)
    suffix = Path(name).suffix.lower()
    for folder, suffixes in (custom or {}).items():
        if suffix in suffixes:
            return folder
    if suffix in RULES["Images"] and name.lower().startswith(SCREENSHOT_PREFIXES):
        return "Screenshots"
    return next((folder for folder, suffixes in RULES.items() if suffix in suffixes), None)


def plan(folder: Path) -> tuple[dict[str, list[str]], list[str]]:
    moves: dict[str, list[str]] = {}
    skipped: list[str] = []
    custom = load_rules()
    for entry in sorted(folder.iterdir()):
        if entry.name.startswith(".") or entry.is_symlink() or not entry.is_file():
            continue
        target = target_for(entry.name, custom)
        if target:
            moves.setdefault(target, []).append(entry.name)
        else:
            skipped.append(entry.name)
    return moves, skipped


def show(moves: dict[str, list[str]], skipped: list[str], limit: int | None = None) -> int:
    rows = [(target, names, BLUE, GREEN) for target, names in sorted(moves.items())]
    if skipped:
        rows.append((t("staying"), skipped, YELLOW, DIM))
    width = max((len(label) for label, *_ in rows), default=0) + 3
    for label, names, label_color, name_color in rows:
        shown = [color(clean(name), name_color) for name in names[:limit]]
        if len(shown) < len(names):
            shown.append(color(t("more", n=len(names) - len(shown)), DIM))
        for index, line in enumerate(shown):
            left = color(label.ljust(width), label_color) if index == 0 else " " * width
            print(f"  {left}{line}")
    count = sum(len(names) for names in moves.values())
    print("\n  " + color(t("summary", n=count, s=len(skipped)), BOLD))
    return count


def free_path(path: Path) -> Path:
    candidate, number = path, 1
    while os.path.lexists(candidate):
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        number += 1
    return candidate


def load_log(folder: Path) -> list[list[dict[str, str]]]:
    try:
        return json.loads((folder / LOG_NAME).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def save_log(folder: Path, log: list[list[dict[str, str]]]) -> None:
    temp = folder / (LOG_NAME + ".tmp")
    temp.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(folder / LOG_NAME)


@contextlib.contextmanager
def locked(folder: Path):
    handle = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        os.close(handle)


def move(folder: Path, moves: dict[str, list[str]], quiet: bool = False) -> int:
    log = load_log(folder)
    batch: list[dict[str, str]] = []
    log.append(batch)
    failed = 0
    for target, names in sorted(moves.items()):
        for name in names:
            try:
                directory = folder / target
                if directory.is_symlink():
                    raise OSError(0, t("link", t=target))
                directory.mkdir(exist_ok=True)
                destination = free_path(directory / name)
                batch.append({"from": name, "to": f"{target}/{destination.name}"})
                save_log(folder, log)
                try:
                    (folder / name).rename(destination)
                except OSError:
                    batch.pop()
                    save_log(folder, log)
                    raise
            except OSError as exc:
                failed += 1
                error(t("move_failed", name=name, why=exc.strerror or exc))
    if not quiet:
        print(color(t("moved", n=len(batch)), GREEN))
    return 1 if failed else 0


def back(folder: Path) -> int:
    log = load_log(folder)
    while log and not log[-1]:
        log.pop()
    if not log:
        print(color(t("no_back"), YELLOW))
        return 0
    remaining: list[dict[str, str]] = []
    restored = failed = 0
    for item in reversed(log[-1]):
        source = folder / item["to"]
        if not os.path.lexists(source):
            failed += 1
            error(t("missing", name=item["to"]))
            continue
        destination = free_path(folder / item["from"])
        try:
            source.rename(destination)
            restored += 1
            print(f"  {clean(item['to'])} -> {color(clean(destination.name), GREEN)}")
        except OSError as exc:
            failed += 1
            remaining.insert(0, item)
            error(t("back_failed", name=item["to"], why=exc.strerror))
    if remaining:
        log[-1] = remaining
    else:
        log.pop()
    save_log(folder, log)
    print(color(t("restored", n=restored), GREEN))
    return 1 if failed else 0


def undo(folder: Path) -> int:
    if stop(folder):
        print(color(t("stopped"), YELLOW))
    with locked(folder):
        return back(folder)


def confirm(question: str) -> bool:
    try:
        return input(f"{question} [y/n] ").strip().lower() == "y"
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def agent(folder: Path) -> tuple[str, Path]:
    label = "com.tidyup." + hashlib.sha1(str(folder).encode()).hexdigest()[:10]
    return label, Path.home() / "Library/LaunchAgents" / f"{label}.plist"


def managed(folder: Path) -> bool:
    return agent(folder)[1].exists()


def launchctl(*args: str) -> bool:
    return subprocess.run(["launchctl", *args], capture_output=True).returncode == 0


LAUNCHER = """
#include <spawn.h>
#include <stdlib.h>
#include <sys/wait.h>
extern char **environ;
int main(int argc, char **argv) {
    char **args = calloc(argc + 2, sizeof(char *));
    args[0] = PYTHON;
    args[1] = SCRIPT;
    for (int i = 1; i < argc; i++) args[i + 1] = argv[i];
    pid_t child;
    int status;
    if (posix_spawn(&child, PYTHON, NULL, NULL, args, environ) != 0) return 127;
    if (waitpid(child, &status, 0) < 0) return 1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
"""


def seen_path(folder: Path) -> Path:
    return Path.home() / ".tidyup" / "seen" / f"{agent(folder)[0]}.json"


def waited_enough(folder: Path, names: list[str], delay: int) -> set[str]:
    path = seen_path(folder)
    try:
        old = dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        old = {}
    now = time.time()
    new = {}
    for name in names:
        inode = (folder / name).stat().st_ino
        entry = old.get(name)
        new[name] = entry if entry and entry[0] == inode else [inode, now]
    if new != old:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    return {name for name, (_, first) in new.items() if now - first >= delay}


def delay_of(folder: Path) -> int:
    try:
        args = plistlib.loads(agent(folder)[1].read_bytes())["ProgramArguments"]
        return int(args[args.index("--delay") + 1])
    except (OSError, ValueError, KeyError, IndexError):
        return 0


def launcher(script: Path) -> list[str]:
    plain = [sys.executable, str(script)]
    app = Path.home() / ".tidyup" / "tidyup.app"
    binary = app / "Contents/MacOS/tidyup"
    stamp = app.parent / "launcher.sha256"
    wanted = hashlib.sha256("\n".join([LAUNCHER, *plain]).encode()).hexdigest()
    if binary.exists() and stamp.exists() and stamp.read_text() == wanted:
        return [str(binary)]
    if subprocess.run(["xcode-select", "-p"], capture_output=True).returncode != 0:
        return plain
    binary.parent.mkdir(parents=True, exist_ok=True)
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps({
        "CFBundleIdentifier": "com.tidyup.agent",
        "CFBundleName": "tidyup",
        "CFBundleExecutable": "tidyup",
        "CFBundlePackageType": "APPL",
        "LSUIElement": True,
    }))
    source = app.parent / "launcher.c"
    source.write_text(LAUNCHER, encoding="utf-8")
    defines = [
        f"-D{name}={json.dumps(value, ensure_ascii=False)}"
        for name, value in zip(("PYTHON", "SCRIPT"), plain)
    ]
    built = (
        subprocess.run(["clang", "-O2", *defines, "-o", str(binary), str(source)], capture_output=True),
        subprocess.run(["codesign", "--force", "--sign", "-", str(app)], capture_output=True),
    )
    if any(step.returncode != 0 for step in built):
        return plain
    stamp.write_text(wanted)
    return [str(binary)]


def start(folder: Path, delay: int = 0) -> None:
    label, plist = agent(folder)
    script = Path.home() / ".tidyup" / "tidyup.py"
    script.parent.mkdir(exist_ok=True)
    if Path(__file__).resolve() != script.resolve():
        shutil.copyfile(__file__, script)
    logfile = Path.home() / "Library/Logs/tidyup.log"
    logfile.parent.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps({
        "Label": label,
        "ProgramArguments": [*launcher(script), "--auto", "--delay", str(delay), "--", str(folder)],
        "AssociatedBundleIdentifiers": ["com.tidyup.agent"],
        "WatchPaths": [str(folder)],
        "StartInterval": 300,
        "RunAtLoad": True,
        "StandardErrorPath": str(logfile),
    }))
    if not launchctl("bootstrap", f"gui/{os.getuid()}", str(plist)):
        plist.unlink()
        raise OSError(0, t("refused"))


def stop(folder: Path) -> bool:
    label, plist = agent(folder)
    seen_path(folder).unlink(missing_ok=True)
    if not plist.exists():
        return False
    launchctl("bootout", f"gui/{os.getuid()}/{label}")
    plist.unlink()
    return True


def managed_folders() -> list[Path]:
    folders = []
    for plist in sorted((Path.home() / "Library/LaunchAgents").glob("com.tidyup.*.plist")):
        try:
            folders.append(Path(plistlib.loads(plist.read_bytes())["ProgramArguments"][-1]))
        except (OSError, ValueError, KeyError, IndexError):
            continue
    return folders


def show_folders() -> None:
    folders = managed_folders()
    if not folders:
        print(t("l_none"))
    for folder in folders:
        print(clean(str(folder)))


def notify(message: str) -> None:
    subprocess.run(
        ["osascript", "-e", "on run argv",
         "-e", 'display notification (item 1 of argv) with title "tidyup"',
         "-e", "end run", message],
        capture_output=True,
    )


def auto(folder: Path, wait: float = 5.0, delay: int = 0) -> int:
    def snapshot() -> dict[str, tuple[int, int]]:
        names = [
            name
            for group in plan(folder)[0].values()
            for name in group
            if not (folder / (name + ".part")).exists()
        ]
        if delay:
            due = waited_enough(folder, names, delay)
            names = [name for name in names if name in due]
        seen = {}
        for name in names:
            info = (folder / name).stat()
            seen[name] = (info.st_size, info.st_mtime_ns)
        return seen

    failed = 0
    before = snapshot()
    while before:
        time.sleep(wait)
        after = snapshot()
        ready = {name for name, state in after.items() if before.get(name) == state}
        if ready:
            with locked(folder):
                moves = {k: [n for n in v if n in ready] for k, v in plan(folder)[0].items()}
                failed |= move(folder, moves, quiet=True)
                sorted_count = sum(not (folder / name).exists() for name in ready)
            if sorted_count:
                notify(f"{folder.name}: {t('notify', n=sorted_count)}")
        before = {name: state for name, state in after.items() if name not in ready}
    return failed


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def duplicates(folder: Path) -> list[list[Path]]:
    by_size: dict[int, list[Path]] = {}
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            path = Path(root) / name
            if name.startswith(".") or path.is_symlink():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size:
                by_size.setdefault(size, []).append(path)
    by_hash: dict[str, list[Path]] = {}
    for paths in by_size.values():
        if len(paths) > 1:
            for path in paths:
                try:
                    by_hash.setdefault(file_hash(path), []).append(path)
                except OSError as exc:
                    error(t("failed", folder=path, why=exc.strerror))
    return sorted(sorted(group) for group in by_hash.values() if len(group) > 1)


def show_duplicates(folder: Path) -> None:
    os.listdir(folder)
    print(color(t("d_searching"), DIM), flush=True)
    groups = duplicates(folder)
    if not groups:
        print(t("d_none"))
        return
    print(color(t("d_title"), BOLD))
    for group in groups:
        print()
        for path in group:
            print(f"  {clean(str(path.relative_to(folder)))}")


def enable(folder: Path) -> bool:
    if folder in (Path.home().resolve(), Path(folder.anchor)) or (folder / ".git").exists():
        print(color(t("unsafe"), YELLOW))
        return False
    chosen = pick(lambda: print(f"\n  {t('wait_ask')}"), [t(f"wait_{d}") for d in DELAYS])
    if chosen is None:
        print(t("untouched"))
        return False
    delay = DELAYS[chosen]
    question = t("ask_start_later", delay=t(f"wait_{delay}")) if delay else t("ask_start")
    print()
    if not confirm(question):
        print(t("untouched"))
        return False
    with locked(folder):
        moves = plan(folder)[0]
        if moves:
            move(folder, moves)
    start(folder, delay)
    print(color(t("started"), GREEN))
    return True


def move_now(folder: Path, moves: dict[str, list[str]]) -> int:
    if not moves:
        print(color(t("nothing"), YELLOW))
        return 0
    if not confirm(t("continue")):
        print(t("cancelled"))
        return 0
    with locked(folder):
        return move(folder, moves)


def pause() -> None:
    input(color(f"\n  {t('enter')}", DIM))


def rules_menu() -> None:
    while True:
        def header() -> None:
            print(f"\n  {color(t('r_title'), BOLD)}\n")
            show_rules()

        choice = pick(header, [t("r_add"), t("r_remove"), t("m_return")])
        if choice == 0:
            print()
            name = input(f"  {t('r_folder')}: ")
            add_rule(name, input(f"  {t('r_exts')}: ").split())
            pause()
        elif choice == 1:
            names = sorted(load_rules())
            if not names:
                continue
            chosen = pick(header, names + [t("m_return")])
            if chosen is not None and chosen < len(names):
                remove_rule(names[chosen])
                pause()
        else:
            return


def folders_menu() -> None:
    while True:
        folders = managed_folders()

        def header() -> None:
            print(f"\n  {color(t('l_title'), BOLD)}\n")
            print(f"  {t('l_stop') if folders else t('l_none')}")

        chosen = pick(header, [clean(str(f)) for f in folders] + [t("m_return")])
        if chosen is None or chosen >= len(folders):
            return
        print()
        stop(folders[chosen])
        print(color(t("stopped"), GREEN))
        pause()


def menu(folder: Path) -> int:
    index = 0
    while True:
        moves, skipped = plan(folder)
        on = managed(folder)

        delay = delay_of(folder) if on else 0

        def header() -> None:
            print(f"\n  {color('tidyup', BOLD)}  ·  {clean(str(folder))}")
            state = color(t("on"), GREEN) if on else color(t("off"), DIM)
            if delay:
                state += f" · {t(f'wait_{delay}')}"
            print(f"  {t('status')}: {state}\n")
            show(moves, skipped, limit=8)

        actions = ["move", "toggle", "back", "rules", "dupes", "folders", "lang", "quit"]
        labels = {
            "move": "m_move", "toggle": "m_stop" if on else "m_start", "back": "m_back",
            "rules": "m_rules", "dupes": "m_dupes", "folders": "m_folders",
            "lang": "m_lang", "quit": "m_quit",
        }
        choice = pick(header, [t(labels[a]) for a in actions], index)
        if choice is None or actions[choice] == "quit":
            return 0
        index = choice
        action = actions[choice]
        if action == "rules":
            rules_menu()
        elif action == "folders":
            folders_menu()
        elif action == "lang":
            choose_lang()
        else:
            print()
            if action == "move":
                move_now(folder, moves)
            elif action == "back":
                undo(folder)
            elif action == "dupes":
                show_duplicates(folder)
            elif on:
                stop(folder)
                print(color(t("stopped"), GREEN))
            elif enable(folder):
                return 0
            pause()


def main(argv: list[str] | None = None) -> int:
    global lang
    argv = sys.argv[1:] if argv is None else argv
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    lang = saved_lang() or "en"
    folder = Path(".")

    try:
        parser = argparse.ArgumentParser(prog="tidyup", description=__doc__)
        parser.add_argument("--version", action="version", version=f"tidyup {__version__}")
        parser.add_argument("folder", nargs="?", default=".", help=t("h_folder"))
        action = parser.add_mutually_exclusive_group()
        action.add_argument("--move", action="store_true", help=t("h_move"))
        action.add_argument("--back", action="store_true", help=t("h_back"))
        action.add_argument("--stop", action="store_true", help=t("h_stop"))
        action.add_argument("--lang", action="store_true", help=t("h_lang"))
        action.add_argument("--list", action="store_true", help=t("h_list"))
        action.add_argument("--dupes", action="store_true", help=t("h_dupes"))
        action.add_argument("--rules", action="store_true", help=t("h_rules"))
        action.add_argument("--add", nargs="+", metavar=("FOLDER", "EXT"), help=t("h_add"))
        action.add_argument("--remove", metavar="FOLDER", help=t("h_remove"))
        action.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
        parser.add_argument("--delay", type=int, default=0, help=argparse.SUPPRESS)
        args = parser.parse_args(argv)
        folder = Path(args.folder).expanduser().resolve()

        if args.lang:
            choose_lang()
            return 0
        if args.list:
            show_folders()
            return 0
        if args.rules:
            show_rules()
            return 0
        if args.add:
            return 0 if add_rule(args.add[0], args.add[1:]) else 1
        if args.remove:
            return 0 if remove_rule(args.remove) else 1
        if args.dupes:
            show_duplicates(folder)
            return 0
        if args.stop:
            print(t("stopped") if stop(folder) else t("not_managed"))
            return 0
        if args.auto:
            return auto(folder, delay=args.delay)
        if args.back:
            return undo(folder)
        if args.move:
            moves, skipped = plan(folder)
            show(moves, skipped)
            return move_now(folder, moves)
        if interactive:
            return menu(folder)
        show(*plan(folder))
        print(t("untouched"))
        return 0
    except (EOFError, KeyboardInterrupt):
        print()
        return 0
    except OSError as exc:
        error(t("failed", folder=folder, why=exc.strerror))
        return 1
    except RulesError:
        error(t("bad_rules", path=rules_path()))
        return 1
    except ValueError:
        error(t("bad_log", path=folder / LOG_NAME))
        return 1


if __name__ == "__main__":
    sys.exit(main())
