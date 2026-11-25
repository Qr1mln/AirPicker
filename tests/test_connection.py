# -*- coding: utf-8 -*-
"""connection 模块测试：连接配置规整、预设匹配与 URI 构建。"""
from airpicker.connection import (
    DEFAULT_CONNECTION,
    build_uri,
    match_preset,
    normalize,
)


class TestNormalize:
    def test_none_returns_defaults(self):
        assert normalize(None) == DEFAULT_CONNECTION

    def test_invalid_types_fall_back(self):
        cfg = normalize({"adb_host": 123, "adb_port": "bad", "cap_method": "XXX"})
        assert cfg["adb_host"] == DEFAULT_CONNECTION["adb_host"]
        assert cfg["adb_port"] == DEFAULT_CONNECTION["adb_port"]
        assert cfg["cap_method"] == "MINICAP"

    def test_valid_fields_kept(self):
        cfg = normalize({
            "adb_host": " 10.0.0.2 ",
            "adb_port": 5555,
            "serial": " emu-5554 ",
            "cap_method": "javacap",
            "touch_method": "ADBTOUCH",
            "display_id": "1",
        })
        assert cfg["adb_host"] == "10.0.0.2"
        assert cfg["adb_port"] == 5555
        assert cfg["serial"] == "emu-5554"
        assert cfg["cap_method"] == "JAVACAP"
        assert cfg["touch_method"] == "ADBTOUCH"
        assert cfg["display_id"] == "1"

    def test_port_out_of_range(self):
        assert normalize({"adb_port": 0})["adb_port"] == 5037
        assert normalize({"adb_port": 65536})["adb_port"] == 5037

    def test_does_not_mutate_input(self):
        data = {"adb_host": "h"}
        normalize(data)
        assert data == {"adb_host": "h"}


class TestMatchPreset:
    def test_recommended(self):
        assert match_preset({}) == "recommended"

    def test_compatible(self):
        assert match_preset({
            "cap_method": "JAVACAP",
            "touch_method": "ADBTOUCH",
            "ime_method": "ADBIME",
            "ori_method": "ADBORI",
        }) == "compatible"

    def test_custom_when_partial(self):
        assert match_preset({"cap_method": "ADBCAP"}) == "custom"


class TestBuildUri:
    def test_defaults(self):
        uri = build_uri({})
        assert uri.startswith("Android://127.0.0.1:5037/")
        assert "cap_method=MINICAP" in uri
        assert "touch_method=MINITOUCH" in uri

    def test_no_empty_params(self):
        uri = build_uri({})
        assert "display_id=" not in uri
        assert "input_event=" not in uri

    def test_with_serial(self):
        uri = build_uri({"serial": "emu-5554", "display_id": "1"})
        assert "/emu-5554?" in uri
        assert "display_id=1" in uri

    def test_empty_host_falls_back_to_default(self):
        uri = build_uri({"adb_host": "", "serial": "s"})
        assert uri.startswith("Android://127.0.0.1:5037/s")
