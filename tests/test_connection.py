# -*- coding: utf-8 -*-
"""connection 模块测试：连接配置规整与 URI 构建。"""
from airpicker.connection import (
    DEFAULT_CONNECTION,
    build_uri,
    normalize,
)


class TestNormalize:
    def test_none_returns_defaults(self):
        assert normalize(None) == DEFAULT_CONNECTION

    def test_invalid_types_fall_back(self):
        cfg = normalize({"adb_host": 123, "adb_port": "bad", "serial": 5})
        assert cfg["adb_host"] == DEFAULT_CONNECTION["adb_host"]
        assert cfg["adb_port"] == DEFAULT_CONNECTION["adb_port"]
        assert cfg["serial"] == ""

    def test_valid_fields_kept(self):
        cfg = normalize({
            "adb_host": " 10.0.0.2 ",
            "adb_port": 5555,
            "serial": " emu-5554 ",
            "adb_path": " /custom/adb.exe ",
            "cap_method": "ADBCAP",
        })
        assert cfg["adb_host"] == "10.0.0.2"
        assert cfg["adb_port"] == 5555
        assert cfg["serial"] == "emu-5554"
        assert cfg["adb_path"] == "/custom/adb.exe"
        assert "cap_method" not in cfg

    def test_port_out_of_range(self):
        assert normalize({"adb_port": 0})["adb_port"] == 5037
        assert normalize({"adb_port": 65536})["adb_port"] == 5037

    def test_does_not_mutate_input(self):
        data = {"adb_host": "h"}
        normalize(data)
        assert data == {"adb_host": "h"}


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
