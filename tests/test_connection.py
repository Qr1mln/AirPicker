# -*- coding: utf-8 -*-
"""connection 模块测试：默认值合并与 URI 构建。"""
from airpicker.core.connection import (
    DEFAULT_CONNECTION,
    build_uri,
    merge_defaults,
)


class TestMergeDefaults:
    def test_none_yields_defaults(self):
        assert merge_defaults(None) == DEFAULT_CONNECTION

    def test_merges_missing_fields(self):
        cfg = merge_defaults({"serial": "s"})
        assert cfg == {**DEFAULT_CONNECTION, "serial": "s"}

    def test_keeps_extra_keys(self):
        cfg = merge_defaults({"serial": "s", "cap_method": "ADBCAP"})
        assert cfg["cap_method"] == "ADBCAP"
        assert cfg["adb_host"] == DEFAULT_CONNECTION["adb_host"]

    def test_returns_new_dict(self):
        data = {"serial": "s"}
        cfg = merge_defaults(data)
        cfg["serial"] = "x"
        assert data["serial"] == "s"
        assert "serial" not in DEFAULT_CONNECTION or DEFAULT_CONNECTION["serial"] == ""


class TestBuildUri:
    def test_default_connection(self):
        assert build_uri(dict(DEFAULT_CONNECTION)) == "Android://127.0.0.1:5037/"

    def test_ignores_method_fields(self):
        uri = build_uri({**DEFAULT_CONNECTION, "cap_method": "ADBCAP"})
        assert "?" not in uri

    def test_with_serial(self):
        cfg = {**DEFAULT_CONNECTION, "serial": "emu-5554"}
        assert build_uri(cfg) == "Android://127.0.0.1:5037/emu-5554"

    def test_empty_host_means_no_netloc(self):
        cfg = {"adb_host": "", "adb_port": 5037, "serial": "s"}
        assert build_uri(cfg) == "Android:///s"

    def test_none_input_yields_bare_uri(self):
        assert build_uri(None) == "Android:///"
