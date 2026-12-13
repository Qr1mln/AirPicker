# -*- coding: utf-8 -*-
"""scene.actions 测试：动作解析与设备下发。"""
from airpicker.scene.actions import Action, dispatch_command, execute_actions, parse_actions


class TestParseActions:
    def test_touch(self):
        actions, errors = parse_actions("touch((540, 1200))")
        assert errors == []
        assert actions == [Action("touch", (540, 1200), raw="touch((540, 1200))", line=1)]

    def test_touch_with_comment(self):
        actions, errors = parse_actions("touch((540, 1200))  # 点击领取")
        assert errors == [] and actions[0].kind == "touch"

    def test_swipe_with_duration(self):
        actions, errors = parse_actions("swipe((540, 1500), (540, 600), duration=0.5)")
        assert errors == []
        assert actions[0].kind == "swipe"
        assert actions[0].end == (540, 600)
        assert actions[0].duration == 0.5

    def test_swipe_default_duration(self):
        actions, _ = parse_actions("swipe((1, 2), (3, 4))")
        assert actions[0].duration == 0.3

    def test_keyevent_quoted(self):
        actions, errors = parse_actions('keyevent("HOME")')
        assert errors == []
        assert actions[0].kind == "keyevent" and actions[0].key == "HOME"

    def test_keyevent_bare(self):
        actions, _ = parse_actions("keyevent(BACK)")
        assert actions[0].key == "BACK"

    def test_comments_and_blank_lines_skipped(self):
        actions, errors = parse_actions("# 注释\n\ntouch((1, 2))")
        assert errors == [] and len(actions) == 1

    def test_invalid_line_reported_with_lineno(self):
        actions, errors = parse_actions("touch(1, 2)\nfoo")
        assert actions == []
        assert len(errors) == 2
        assert errors[0].startswith("第 1 行")


class TestExecuteActions:
    def make_device(self):
        calls = []

        class FakeDevice:
            def touch(self, pos):
                calls.append(("touch", pos))

            def swipe(self, start, end, duration):
                calls.append(("swipe", start, end, duration))

            def keyevent(self, key):
                calls.append(("keyevent", key))

        return FakeDevice(), calls

    def test_execution_order(self):
        device, calls = self.make_device()
        actions, _ = parse_actions(
            'touch((1, 2))\nswipe((3, 4), (5, 6), duration=0.1)\nkeyevent("HOME")'
        )
        executed = execute_actions(actions, device, delay=0)
        assert executed == 3
        assert [c[0] for c in calls] == ["touch", "swipe", "keyevent"]

    def test_callbacks_fired(self):
        device, _ = self.make_device()
        actions, _ = parse_actions("touch((1, 2))")
        dispatched, stepped = [], []
        execute_actions(actions, device, delay=0,
                        on_dispatch=lambda i, n, a: dispatched.append(i),
                        on_step=lambda i, n, a: stepped.append(i))
        assert dispatched == [1] and stepped == [1]


class TestDispatchCommand:
    def test_touch(self):
        assert dispatch_command(Action("touch", (540, 1200))) == "device.touch((540, 1200))"

    def test_keyevent(self):
        assert dispatch_command(Action("keyevent", key="HOME")) == "device.keyevent('HOME')"
