from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.rpc import BackendContext, RpcError, dispatch


class RemoteMidiRpcTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.context = BackendContext(data_root=Path(self.temp_dir.name))
        patcher = mock.patch("backend.artemis_acp_runtime.publish_midi_event")
        self.addCleanup(patcher.stop)
        self.publish = patcher.start()

    def test_program_change_is_published_like_midi_in(self) -> None:
        result = dispatch("runtime.midi.receive", {"bytes": [0xC2, 17]}, self.context)
        self.assertEqual(result, {"accepted": True, "kind": "ProgramChange", "channel": 3})
        event = self.publish.call_args.args[0]
        self.assertEqual(event.kind, "ProgramChange")
        self.assertEqual(event.fields["program"], 17)
        self.assertEqual(event.fields["ch"], 3)
        self.assertEqual(event.data, (0xC2, 17))
        self.assertEqual(event.source, "network")

    def test_control_change_is_published(self) -> None:
        dispatch("runtime.midi.receive", {"bytes": [0xB0, 1, 5]}, self.context)
        event = self.publish.call_args.args[0]
        self.assertEqual((event.kind, event.fields["cc"], event.fields["value"], event.fields["ch"]), ("ControlChange", 1, 5, 1))

    def test_rejects_other_messages(self) -> None:
        for raw in ([0xF8], [0x90, 60, 100], [0xC0], [0xB0, 1], [0xB0, 1, 200], [], "c0 01", [True, 1]):
            with self.subTest(raw=raw), self.assertRaises(RpcError):
                dispatch("runtime.midi.receive", {"bytes": raw}, self.context)
        self.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
