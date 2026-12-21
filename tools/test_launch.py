import unittest
from unittest.mock import patch
import launch


class Controller(unittest.TestCase):
    @patch.object(launch,"run")
    def test_remote(self, run):
        launch.remote("owner@lab",["check"])
        self.assertIn("StrictHostKeyChecking=yes",run.call_args.args)
        self.assertIn("python3 -B tools/launch.py check",run.call_args.args[-1])
        for bad in ["-V","test;exit","user@-host","x y"]:
            with self.assertRaises(SystemExit):
                launch.remote(bad,["check"])
        launch.remote("lab",["install","foo;exit"])
        self.assertIn("'foo;exit'",run.call_args.args[-1])

    @patch.object(launch,"run")
    def test_clone(self,run):
        launch.remote("lab",["clone"])
        self.assertIn("git clone -- https://github.com/",run.call_args.args[-1])


    def test_staging_is_model_free(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            state=root/"state"
            with patch.multiple(launch,ROOT=root,HOME=root,UNIT=root/"worker.service",STATE=state,ENV=state/"worker.env"),patch.object(launch,"run") as run,patch.object(launch,"need"),patch.object(launch,"free"):
                if launch.sys.platform!="linux":
                    self.skipTest("Linux service target")
                launch.execute("stage","demo")
                self.assertFalse(any(c.args[0]=="ollama" for c in run.call_args_list))
                helper=root/"ai-platform/ingestion/ingest_meetings.py"
                helper.parent.mkdir(parents=True)
                helper.touch()
                with patch.object(launch,"health",return_value=b'{"ok":true,"worker_alive":true,"text_enabled":true}'):
                    launch.execute("start")
                (root/"ai-platform/meetings").mkdir()
                with self.assertRaises(SystemExit):
                    launch.execute("start")

    def test_config(self):
        data=launch.settings("model:tag","dummy")
        self.assertIn("SMARTINIS_TEXT_ENABLED=1",data)
        self.assertIn("MEETING_BIND=127.0.0.1",data)
        with self.assertRaises(SystemExit):
            launch.settings("bad\nINJECT=1","dummy")

    def test_install(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            state=root/"state"
            with patch.multiple(launch,ROOT=root,HOME=root,UNIT=root/"worker.service",STATE=state,ENV=state/"worker.env"),patch.object(launch,"run"),patch.object(launch,"need"),patch.object(launch,"free"):
                if launch.sys.platform=="linux":
                    launch.execute("install","demo")
                    self.assertIn("UMask=0077",launch.UNIT.read_text())
                    self.assertIn("MEETING_API_KEY=",launch.ENV.read_text())
                else:
                    with self.assertRaises(SystemExit):
                        launch.execute("install","demo")
                with self.assertRaises(SystemExit):
                    launch.execute("proxy","nginx:latest")


if __name__=="__main__":
    unittest.main()
