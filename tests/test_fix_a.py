import http.client
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from grin import markers, review, store


class ReviewFixes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = mock.patch.dict(os.environ, GRIN_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.video = Path(temp.name) / "cut.mp4"
        self.video.touch()
        with mock.patch.object(review, "probe", return_value={}):
            self.r = review.Review(self.video)
        self.r.start()

    def test_stop_retry(self):
        self.r.audio(b"voice")
        payload = dict(track=[], typed=[dict(t=1, text="note\ud800")])
        with mock.patch.object(review, "has_whisper", return_value=True):
            with mock.patch.object(store, "write", side_effect=PermissionError), self.assertRaises(PermissionError):
                self.r.stop(payload)
            self.assertEqual(self.r.state, "recording")
            with mock.patch.object(threading.Thread, "start") as start:
                self.r.stop(payload)
                start.assert_called_once()
            self.assertEqual(self.r.state, "transcribing")
            self.assertIn("note", store.read(self.r.folder / "session.json")["typed"][0]["text"])

    def test_program_paths_and_deadline(self):
        programs = [str(self.video.with_suffix(ext)) for ext in (".probe.exe", ".ffmpeg.exe")]
        with mock.patch.object(review.safety, "find_program", side_effect=programs) as find, \
                mock.patch.object(review.subprocess, "run") as run, \
                mock.patch.object(review.time, "monotonic", side_effect=[0, 58, 61]):
            run.return_value.stdout = b"{}"
            review.probe(self.video)
            self.r.pictures([dict(t=1), dict(t=2)])
        self.assertEqual(find.call_args_list, [mock.call("ffprobe"), mock.call("ffmpeg")])
        self.assertEqual([call.args[0][0] for call in run.call_args_list], programs)
        self.assertEqual(run.call_args.kwargs["timeout"], 2)

    def test_markers(self):
        notes = [dict(t=600, text="a\x01b\ufffe\uffff\ud800")]
        xml = ET.fromstring(markers.premiere_xml(notes, 30.12, self.video, 601))
        self.assertEqual(xml.findtext(".//marker/in"), "18000")
        self.assertIn("00:00:00:00", markers.edl(notes, 30.12, "23:50:00:00"))
        with self.assertRaises(ValueError):
            markers.start_frames("24:00:00:00", 24)

    def test_save_allows_status_and_blocks_mutations(self):
        self.r.stop(dict(track=[], typed=[]))
        data = dict(fps=24, start="00:00:00:00", notes=[])
        def pictures(notes):
            done = threading.Event()
            worker = threading.Thread(target=lambda: (self.r.describe(), done.set()))
            worker.start()
            self.assertTrue(done.wait(2))
            worker.join()
            with self.assertRaises(ValueError):
                self.r.start()
            with self.assertRaises(ValueError):
                self.r.save(data)
            raise OSError
        with mock.patch.object(self.r, "pictures", pictures), self.assertRaises(OSError):
            self.r.save(data)
        self.assertEqual(self.r.state, "edit")

    def test_latest_rejects_external_paths_before_read(self):
        for folder in (r"/\host\share", str(store.home()), str(self.r.folder.parent / "..")):
            with mock.patch.object(store, "read", return_value={"folder": folder}) as read:
                self.assertIsNone(review.latest())
                read.assert_called_once()

    def test_server_limit_bad_input_and_denial(self):
        with mock.patch.object(review, "probe", return_value={}):
            server = review.serve(self.video, open_browser=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        self.addCleanup(conn.close)
        for route, body in (("/save", b'{"fps":24,"start":5,"notes":[]}'),
                            ("/stop", b'{"track":[],"typed":[null]}')):
            conn.request("POST", route, body, {"X-Grin-Key": server.key})
            response = conn.getresponse()
            self.assertEqual(response.status, 400)
            response.read()
        conn.request("GET", "/status")
        response = conn.getresponse()
        self.assertEqual(response.status, 403)
        response.read()
        self.assertTrue(response.will_close)

    def test_slow_connections_fill_and_release_slots(self):
        with mock.patch.object(review, "probe", return_value={}):
            server = review.serve(self.video, open_browser=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def status():
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
            self.addCleanup(conn.close)
            conn.request("GET", "/status", headers={"X-Grin-Key": server.key})
            response = conn.getresponse()
            response.read()
            self.assertEqual(response.status, 200)
            return conn

        # Each successful request has its own live worker waiting for the next header.
        clients = [status() for _ in range(16)]
        with self.assertRaises((ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                                http.client.RemoteDisconnected)):
            status()
        released = threading.Event()
        original = server.slots.release

        def release():
            original()
            released.set()

        with mock.patch.object(server.slots, "release", release):
            clients.pop().close()
            self.assertTrue(released.wait(4))
        status()
