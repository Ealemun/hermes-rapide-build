"""What served profiles share at gateway start is keyed by content: never stale, never lent to another home."""

import json
import os
import sys
import types
from pathlib import Path

from hermes_cli import catalog_platforms, plugin_catalog, plugins_discovery, plugins_loader, plugins_manifest


def _document(home: Path, *removed: str) -> Path:
    path = home / "cache" / "plugin-catalog.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"entries": [], "removed": [{"name": name} for name in removed]}), encoding="utf-8")
    return path


def test_a_plugin_file_replaced_at_the_same_size_and_time_runs_its_new_code(tmp_path):
    plugin = tmp_path / "demo"
    plugin.mkdir()
    init = plugin / "__init__.py"
    init.write_text("VALUE = 1\n", encoding="utf-8")
    stat = init.stat()
    first = plugins_loader.load_package(plugin, "shared_reads_a.demo")
    second = plugins_loader.load_package(plugin, "shared_reads_b.demo")
    assert (first.VALUE, second.VALUE) == (1, 1) and first is not second
    init.write_text("VALUE = 2\n", encoding="utf-8")
    os.utime(init, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert plugins_loader.load_package(plugin, "shared_reads_a.demo").VALUE == 2


def test_two_profiles_never_share_a_manifests_lists(tmp_path):
    (tmp_path / "plugin.yaml").write_text("name: demo\nversion: 1.10\nprovides_tools: [a]\n", encoding="utf-8")

    def read():
        return plugins_manifest.parse_manifest_file(tmp_path / "plugin.yaml", tmp_path, "user", "")
    first = read()
    first.provides_tools.append("mine")
    assert read().provides_tools == ["a"] and read().version == "1.10"


def test_the_kill_list_follows_the_bound_homes_document(tmp_path, monkeypatch):
    monkeypatch.setattr(plugin_catalog, "load_removed_list", lambda *_a: [])
    current = _document(tmp_path / "one", "old")
    monkeypatch.setattr(plugin_catalog, "_live_cache_path", lambda: current)

    def names():
        return [entry.name for entry in plugin_catalog.cached_removed_entries()]
    assert names() == ["old"]
    _document(tmp_path / "one", "old", "recalled-since")
    assert names() == ["old", "recalled-since"]
    current = _document(tmp_path / "two", "other")
    assert names() == ["other"]
    current.unlink()
    assert names() == []


def test_homes_with_one_document_merge_it_once_and_another_document_is_read(tmp_path, monkeypatch):
    merged = []

    def load():
        merged.append(current)
        return [types.SimpleNamespace(name=current.parent.parent.name, category=kind) for kind in ("platform", "web")]
    monkeypatch.setattr(plugin_catalog, "load_catalog_live", load)
    monkeypatch.setattr(plugin_catalog, "_live_cache_path", lambda: current)
    monkeypatch.setattr(catalog_platforms, "_shared_platforms", None)

    def platforms():
        return [entry.name for entry in catalog_platforms._catalog_entries(allow_network=True)]
    current = _document(tmp_path / "one", "x")
    assert platforms() == ["one"]
    current = _document(tmp_path / "copy", "x")
    assert platforms() == ["one"] and len(merged) == 1
    current = _document(tmp_path / "two", "y")
    assert platforms() == ["two"] and len(merged) == 2


def test_entry_points_are_scanned_again_once_a_package_is_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])
    monkeypatch.setattr(plugins_discovery, "_entry_points_seen", None)

    def names():
        return {manifest.name for manifest in plugins_discovery.discover_entrypoint_manifests()}
    before = names()
    assert plugins_discovery._installed_entry_points() is plugins_discovery._installed_entry_points()
    info = tmp_path / "late-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: late\nVersion: 1.0\n", encoding="utf-8")
    (info / "entry_points.txt").write_text("[hermes_agent.plugins]\nlate-plugin = late.mod\n", encoding="utf-8")
    assert names() - before == {"late-plugin"}


def test_the_shipped_catalog_reads_the_same_from_its_disk_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    root = tmp_path / "catalog"
    root.mkdir()
    entry = {"name": "demo", "repo": "https://example.invalid/demo", "sha": "a" * 40, "platforms": ["linux"],
             "capabilities": {"provides_tools": ["t"]},
             "reviewed_scan_findings": [{"pattern_id": "p", "file": "x.py", "lines": [3, 4], "reason": "ok"}]}
    (root / "demo.yaml").write_text(json.dumps(entry), encoding="utf-8")
    fresh = plugin_catalog.load_catalog(root)
    monkeypatch.setattr(plugin_catalog, "_read_yaml", lambda _path: (_ for _ in ()).throw(AssertionError("read again")))
    cached = plugin_catalog.load_catalog(root)
    assert cached == fresh and cached[0].reviewed_scan_findings[0].lines == (3, 4)
