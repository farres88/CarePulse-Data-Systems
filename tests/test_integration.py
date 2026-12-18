"""Proves d'integració (IT) del flux complet MVC + SQLite + Servidor HTTP REST (T5 UAB)."""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import ProxyHandler, Request, build_opener

from backend.controllers import SeniorLifeController
from backend.database import RepositoriSQLite
from backend.patterns import DatabaseManager
from run_seniorlife import make_handler


class TestIntegracioControllerISQLite(unittest.TestCase):
    def setUp(self):
        self.db = DatabaseManager.reset_for_tests(":memory:")
        self.repo = RepositoriSQLite(self.db)
        self.ctrl = SeniorLifeController(self.repo)

    def tearDown(self):
        DatabaseManager.reset_for_tests(":memory:")

    def test_it_flux_privacitat_i_consulta_familiar_cu08_cu09(self):
        self.ctrl.canviar_privacitat("son", False)
        fam = self.ctrl.consultar_com_a_familiar("Antonio Garcia (Test)")
        self.assertTrue(fam["autoritzat"])
        self.assertNotIn("Son", fam["dades"])
        self.assertIn("Hores i cicles de Son", fam["pausats"])
        self.assertTrue(any("Antonio Garcia (Test)" in a["actor"] for a in fam["auditoria"]))

    def test_it_flux_iot_critic_persisteix_tres_alertes_i_auditoria(self):
        res = self.ctrl.registrar_mesura_iot("Freqüència cardíaca", 142.0)
        self.assertEqual(len(res["alertes_generades"]), 3)
        alertes_db = res["estat"]["alertes"]
        tipus = {a["tipus"] for a in alertes_db}
        self.assertEqual(tipus, {"Personal Mèdic", "Cuidador", "Serveis d'Urgència"})

    def test_it_flux_visita_amb_adapter_legacy(self):
        res = self.ctrl.registrar_visita_medica(
            nom_sanitari="Dr. Pascual Peña",
            rol_sanitari="PersonalMedic",
            hospital="Hospital Clínic",
            data_iso="2026-12-18",
            tipus_visita="Control anual",
            modalitat="presencial",
            prescripcio="Vitamina D",
        )
        self.assertIn("18-Dec-2026 (CET)", res["visites"][0]["data_legacy"])

    def test_it_flux_xarxa_social_afegir_persona_i_comptador(self):
        abans = self.ctrl.obtenir_estat_complet()["xarxes_socials"][0]["num_persones"]
        res = self.ctrl.afegir_persona_xarxa(
            dni="49887766K",
            nom="Elena Valls",
            rol="Amic",
            telefon="655443322",
            extra="Jardineria, lectura",
            data_naix_iso="1952-04-12",
        )
        self.assertEqual(res["xarxes_socials"][0]["num_persones"], abans + 1)

    def test_it_flux_sanitari_sense_telefon_rebutjat(self):
        with self.assertRaises(ValueError):
            self.ctrl.afegir_persona_xarxa(
                dni="99887766Z",
                nom="Dr. Sense Telefon",
                rol="PersonalMedic",
                telefon="",
                extra="08-55555",
            )

    def test_it_flux_missatgeria_medicacio_llindars_i_cfo(self):
        res_msg = self.ctrl.enviar_missatge("Antonio Garcia", "Maria Garcia", "veu", "[Nota de veu] Bona nit!")
        self.assertTrue(any("Bona nit!" in m["contingut"] for m in res_msg["missatges"]))
        res_med = self.ctrl.editar_medicacio(1, "1 comprimit i mig", "08:30")
        self.assertEqual(res_med["medicaments"][0]["hora"], "08:30")
        res_ll = self.ctrl.actualitzar_llindar("Electrocardiograma (ECG)", 360.0, 450.0)
        ecg_ll = [l for l in res_ll["llindars"] if l["constant_nom"] == "Electrocardiograma (ECG)"][0]
        self.assertEqual(ecg_ll["nivell_minim"], 360.0)
        cfo = self.ctrl.obtenir_analitiques_cfo()
        self.assertIn("sostenibilitat_ong", cfo)
        self.assertGreaterEqual(cfo["totals"]["mesures_iot"], 6)


class TestIntegracioAPIREST(unittest.TestCase):
    def setUp(self):
        self.db = DatabaseManager.reset_for_tests(":memory:")
        self.repo = RepositoriSQLite(self.db)
        self.ctrl = SeniorLifeController(self.repo)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.ctrl))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        DatabaseManager.reset_for_tests(":memory:")

    def test_it_api_end_to_end(self):
        opener = build_opener(ProxyHandler({}))
        base = f"http://127.0.0.1:{self.port}"
        with opener.open(f"{base}/api/overview") as resp:
            self.assertEqual(resp.status, 200)
            ov = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(ov["usuari"]["id_usuari"], "USR78MG")
            self.assertIn("Electrocardiograma (ECG)", ov["ultimes_mesures"])

        req = Request(
            f"{base}/api/iot/measure",
            data=json.dumps({"constant_nom": "Saturació O2", "valor": 86}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req) as resp:
            self.assertEqual(resp.status, 200)
            out = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(out["alertes_generades"]), 3)

        with opener.open(f"{base}/api/analytics") as resp:
            self.assertEqual(resp.status, 200)
            cfo = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(cfo["totals"]["alertes_disparades"], 3)


if __name__ == "__main__":
    unittest.main()
