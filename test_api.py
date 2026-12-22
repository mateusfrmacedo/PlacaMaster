"""Simulações locais. Nenhuma requisição externa nem chave real."""

import io
import json
import queue
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import app
from core import History, lookup


class EndOfJobs(Exception):
    pass


class Jobs(queue.Queue):
    def get(self):
        if self.empty():
            raise EndOfJobs()
        return super().get()


class TestAPI(unittest.TestCase):
    def test_response(self):
        payload = {
            "basico": {"modelo": "Exemplo", "anoModelo": 2022},
            "fipe": {"dados": [{"valor": "R$ 50.000,00", "mesReferencia": "12/2026"}]},
        }
        with patch(
            "urllib.request.urlopen",
            return_value=io.BytesIO(json.dumps(payload).encode()),
        ) as send:
            info = lookup("ABC1D23", "fake")
        req = send.call_args.args[0]
        self.assertEqual(req.full_url, "https://wdapi2.com.br/v3/basico-fipe/ABC1D23")
        self.assertEqual(req.get_header("Authorization"), "Bearer fake")
        self.assertEqual(info[0], "Exemplo")
        self.assertEqual(info[4:], ["2022", "R$ 50.000,00", "12/2026"])

    def test_monthly_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "cache.db"
            h = History(db)
            h.add(datetime.now(), "Entrada", "ABC1234", 0.95)
            ui = SimpleNamespace(jobs=Jobs(), q=queue.Queue())
            for _ in range(2):
                ui.jobs.put(("ABC1234", "fake", True))
            with patch.object(app, "History", return_value=h), patch.object(
                app, "lookup", return_value=["Exemplo"] + [""] * 6
            ) as send:
                with self.assertRaises(EndOfJobs):
                    app.App.enrich(ui)
                send.assert_called_once()
            self.assertEqual(next(h.rows())[7], "Exemplo")
            h.db.close()
