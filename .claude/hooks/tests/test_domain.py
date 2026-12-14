"""domain.py: the map of a vault domain is written from the `map:` header and checked (spec 2026-11-24-harness-domaine-design)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "domain.py"
spec = importlib.util.spec_from_file_location("domain", SCRIPT)
domain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(domain)

INDEX = """---
title: homelab
map:
  - topic: Host
    question: Disks and mounts?
    notes: [hp-elite-server, s3-backups]
---

# homelab

Registry text.
"""


def write(vault: Path, rel: str, text: str) -> Path:
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def vault_with(tmp_path: Path, index: str = INDEX) -> Path:
    write(tmp_path, "resources/knowledge/homelab/hosts/hp-elite-server.md", "# server\n")
    write(tmp_path, "resources/knowledge/homelab/hosts/s3-backups.md", "# s3\n")
    write(tmp_path, "resources/knowledge/homelab/index.md", index)
    return tmp_path


def index_text(vault: Path) -> str:
    return (vault / "resources/knowledge/homelab/index.md").read_text(encoding="utf-8")


def map_text(vault: Path) -> str:
    return (vault / "resources/knowledge/homelab/map.md").read_text(encoding="utf-8")


def test_map_writes_one_line_per_topic_to_map_md(tmp_path):
    vault = vault_with(tmp_path)
    assert domain.write_map(vault, "homelab") == 0
    assert "- **Host** : Disks and mounts? → [[hp-elite-server]], [[s3-backups]]\n" in map_text(
        vault
    )
    assert "Ne pas éditer" in map_text(vault)


def test_map_leaves_the_index_untouched(tmp_path):
    vault = vault_with(tmp_path)
    domain.write_map(vault, "homelab")
    assert index_text(vault) == INDEX


def test_check_is_ok_after_map(tmp_path, capsys):
    vault = vault_with(tmp_path)
    domain.write_map(vault, "homelab")
    assert domain.check(vault, "homelab") == 0
    assert "OK homelab: 1 topics" in capsys.readouterr().out


def test_check_fails_without_map_md(tmp_path, capsys):
    vault = vault_with(tmp_path)
    assert domain.check(vault, "homelab") == 1
    assert "no map.md: run domain.py map homelab" in capsys.readouterr().out


def test_check_fails_when_map_md_differs_from_the_header(tmp_path, capsys):
    vault = vault_with(tmp_path)
    domain.write_map(vault, "homelab")
    write(tmp_path, "resources/knowledge/homelab/map.md", map_text(vault) + "- hand edit\n")
    assert domain.check(vault, "homelab") == 1
    assert (
        "map.md differs from the map: header: run domain.py map homelab" in capsys.readouterr().out
    )


def test_check_fails_on_a_map_note_that_is_not_in_the_vault(tmp_path, capsys):
    vault = vault_with(tmp_path, INDEX.replace("s3-backups]", "s3-gone]"))
    domain.write_map(vault, "homelab")
    assert domain.check(vault, "homelab") == 1
    assert "topic 'Host': [[s3-gone]] has no note in the vault" in capsys.readouterr().out


def test_check_ignores_a_note_that_exists_only_in_archive(tmp_path, capsys):
    vault = vault_with(tmp_path, INDEX.replace("s3-backups]", "old-note]"))
    write(tmp_path, "archive/old-note.md", "# old\n")
    domain.write_map(vault, "homelab")
    assert domain.check(vault, "homelab") == 1
    assert "[[old-note]] has no note in the vault" in capsys.readouterr().out


def test_check_fails_on_a_topic_without_notes(tmp_path, capsys):
    vault = vault_with(tmp_path, INDEX.replace("notes: [hp-elite-server, s3-backups]", "notes: []"))
    assert domain.check(vault, "homelab") == 1
    assert "topic 'Host': needs topic, question and at least one note" in capsys.readouterr().out


def test_domains_lists_only_the_indexes_with_a_map(tmp_path):
    vault = vault_with(tmp_path)
    write(tmp_path, "resources/knowledge/patterns/index.md", "---\ntitle: p\n---\n# p\n")
    assert domain.domains(vault) == ["homelab"]
