"""
Configuration management for Obsidian Bridge.

Handles vault path detection, validation, and persistent configuration.
"""

import json
import os
import platform
from pathlib import Path

CONFIG_FILE = "vault_config.json"
DEFAULT_CONFIG = {
    "vault_path": "",
    "excluded_folders": [".obsidian", ".trash", ".git"],
    "index_attachments": False,
    "supported_extensions": [".md"],
}


def get_default_vault_locations():
    """Return common default Obsidian vault locations by platform."""
    home = Path.home()
    system = platform.system()

    locations = []
    if system == "Darwin":
        locations = [
            home / "Documents",
            home / "Obsidian",
            home / "Library" / "Mobile Documents" / "iCloud~md~obsidian" / "Documents",
        ]
    elif system == "Linux":
        locations = [
            home / "Documents",
            home / "Obsidian",
            home,
        ]
    elif system == "Windows":
        locations = [
            home / "Documents",
            home / "Obsidian",
            home / "OneDrive" / "Documents",
        ]

    return locations


def find_vaults_in_directory(directory):
    """Find Obsidian vaults (directories containing .obsidian/) in a directory."""
    vaults = []
    directory = Path(directory)
    if not directory.exists():
        return vaults

    for item in directory.iterdir():
        if item.is_dir() and (item / ".obsidian").is_dir():
            vaults.append(str(item))

    return vaults


def auto_detect_vaults():
    """Scan common locations and return a list of detected Obsidian vaults."""
    all_vaults = []
    for location in get_default_vault_locations():
        all_vaults.extend(find_vaults_in_directory(location))
    return sorted(set(all_vaults))


def validate_vault_path(path):
    """Check if a path is a valid Obsidian vault."""
    vault = Path(path)
    if not vault.exists():
        return False, f"Path does not exist: {path}"
    if not vault.is_dir():
        return False, f"Path is not a directory: {path}"
    if not (vault / ".obsidian").is_dir():
        return False, f"No .obsidian folder found — not an Obsidian vault: {path}"
    return True, "Valid Obsidian vault"


def load_config(config_path=None):
    """Load configuration from disk, or return defaults."""
    if config_path is None:
        config_path = Path(__file__).parent.parent / CONFIG_FILE

    config_path = Path(config_path)
    if config_path.exists():
        with open(config_path, "r") as f:
            stored = json.load(f)
        # Merge with defaults so new keys are always present
        merged = {**DEFAULT_CONFIG, **stored}
        return merged

    return dict(DEFAULT_CONFIG)


def save_config(config, config_path=None):
    """Persist configuration to disk."""
    if config_path is None:
        config_path = Path(__file__).parent.parent / CONFIG_FILE

    config_path = Path(config_path)
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)
    return str(config_path)


def setup_vault(vault_path=None):
    """
    Interactive-friendly setup: validate or auto-detect a vault, then save config.

    Returns (config_dict, message_string).
    """
    config = load_config()

    if vault_path:
        valid, msg = validate_vault_path(vault_path)
        if not valid:
            return None, msg
        config["vault_path"] = str(Path(vault_path).resolve())
        saved = save_config(config)
        return config, f"Vault configured: {config['vault_path']} (saved to {saved})"

    # Try auto-detection
    vaults = auto_detect_vaults()
    if vaults:
        config["vault_path"] = vaults[0]
        saved = save_config(config)
        return config, (
            f"Auto-detected vault: {config['vault_path']} (saved to {saved})\n"
            f"All detected vaults: {vaults}"
        )

    return None, (
        "No Obsidian vault found automatically.\n"
        "Please provide the path to your vault:\n"
        "  python -m obsidian_bridge setup /path/to/your/vault"
    )
