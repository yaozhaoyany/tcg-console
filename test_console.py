import asyncio, unittest, sys, tempfile
from pathlib import Path
from unittest.mock import patch, Mock
import server, worker
from fastapi import HTTPException


class ConsoleTests(unittest.IsolatedAsyncioTestCase):
    async def test_simulation_cannot_be_confirmed(self):
        job = server.Job(mode="execute", key="a", confirmation="old")
        snap = {"complete": True}
        with (
            patch.object(server, "snapshot", return_value=snap),
            patch.dict(server.cfg, warehouse="w", customer="c"),
        ):
            for mode, token, data in [
                ("simulate", "old", snap),
                ("preview", "new", snap),
                ("preview", "old", {}),
            ]:
                proposal = dict(
                    key="a", display=dict(mode=mode, id=token), data=data, bills=[{}]
                )
                with patch.object(server, "preview", proposal):
                    with self.assertRaises(HTTPException):
                        await server.start(job)

    def test_no_write_on_changed_payload_or_simulation(self):
        sys.path.insert(0, str(server.erp))
        import gjp_updater.outbound as out
        import gjp_updater.__main__ as cli

        job = dict(
            mode="execute",
            snapshot={},
            confirmed=[{"number": "different"}],
            warehouse="W",
            customer="C",
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cli, "load_client", return_value=Mock()),
            patch.object(out, "reconcile") as rec,
            patch.object(out, "payload", return_value={"number": "JHS1"}),
            patch.object(out, "submit") as submit,
        ):
            bill = dict(reference="1", blocked=[])
            rec.return_value = dict(orders=[bill], stats=dict(matched=1, lines=1))
            with self.assertRaises(ValueError):
                worker.run(Path(tmp), job, lambda msg: None)
            bill["blocked"] = ["status or refund"]
            job["mode"] = "simulate"
            self.assertEqual(
                len(worker.run(Path(tmp), job, lambda msg: None)["bills"]), 1
            )
            submit.assert_not_called()
            bill["blocked"] = ["status or refund", "SKU review"]
            self.assertFalse(worker.run(Path(tmp), job, lambda msg: None)["bills"])
