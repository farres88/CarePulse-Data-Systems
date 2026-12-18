"""Proves unitàries (UT) dels Patrons de Disseny P11 (T3b & T5 UAB).

Cobreix Singleton, Adapter, Factory Method, Observer i ValidadorRGPD.
"""

import unittest
from datetime import datetime

from backend.contracts import IObserverAlerta
from backend.models import (
    AlertaCuidador,
    AlertaPersonalMedic,
    AlertaUrgencia,
    ConstantVital,
    DataLegacy,
    DispositiuIoT,
    Llindar,
    MesLegacy,
    Mesura,
    NivellRisc,
)
from backend.patterns import (
    AlertaFactory,
    DataLegacyAdapter,
    DatabaseManager,
    MonitorConstantsVitals,
    ValidadorRGPD,
)


class _SpyObserver(IObserverAlerta):
    def __init__(self):
        self.rebudes = []

    def update(self, alerta, mesura, llindar):
        self.rebudes.append((alerta, mesura, llindar))


class TestSingletonDatabaseManager(unittest.TestCase):
    def tearDown(self):
        DatabaseManager.reset_for_tests(":memory:")

    def test_happy_path_mateixa_instancia(self):
        DatabaseManager.reset_for_tests(":memory:")
        a = DatabaseManager.get_instance(":memory:")
        b = DatabaseManager.get_instance(":memory:")
        self.assertIs(a, b)


class TestDataLegacyAdapter(unittest.TestCase):
    def setUp(self):
        self.adapter = DataLegacyAdapter()

    def test_happy_path_iso_a_legacy_i_invers(self):
        leg = self.adapter.iso_a_legacy("2026-12-18", "CET")
        self.assertEqual(leg, DataLegacy(18, MesLegacy.DEC, 2026, "CET"))
        self.assertEqual(self.adapter.legacy_a_iso(leg), "2026-12-18")

    def test_non_trivial_datetime_amb_hora(self):
        leg = self.adapter.dt_a_legacy(datetime(2026, 1, 5, 14, 30), "UTC")
        self.assertEqual(leg.format_text(), "05-Jan-2026 (UTC)")

    def test_corner_case_iso_invalid(self):
        with self.assertRaises(ValueError):
            self.adapter.iso_a_legacy("18/12/2026")


class TestAlertaFactory(unittest.TestCase):
    def setUp(self):
        self.factory = AlertaFactory()

    def test_happy_path_crea_tres_tipus(self):
        a_urg = self.factory.crear_alerta("urgencia", "U1", NivellRisc.BAIX, "112", codi_historia_clinica="HC-1")
        a_med = self.factory.crear_alerta("medic", "M1", NivellRisc.MITJA, "932", missatge_descriptiu="Pols alt")
        a_cui = self.factory.crear_alerta("cuidador", "C1", NivellRisc.BAIX, "611", missatge_instruccions="Trucar")
        self.assertIsInstance(a_urg, AlertaUrgencia)
        self.assertEqual(a_urg.nivell_risc, NivellRisc.ALT)  # Forçat a ALT per invariant P9
        self.assertIsInstance(a_med, AlertaPersonalMedic)
        self.assertTrue(a_med.clau_acces_temporal.startswith("CLAU-24H-"))
        self.assertIsInstance(a_cui, AlertaCuidador)

    def test_corner_case_tipus_desconegut(self):
        with self.assertRaises(ValueError):
            self.factory.crear_alerta("sms_extern", "X1", NivellRisc.ALT, "000")


class TestObserverMonitorConstants(unittest.TestCase):
    def setUp(self):
        self.factory = AlertaFactory()
        self.monitor = MonitorConstantsVitals(self.factory)
        self.spy = _SpyObserver()
        self.monitor.attach(self.spy)
        self.fc = ConstantVital("Freqüència cardíaca")
        self.disp = DispositiuIoT("SN-1", "Band", 5.0, 60.0, [self.fc])
        self.ll = Llindar("FC Repòs", self.fc, 50.0, 100.0, "bpm")
        self.d = DataLegacy(17, MesLegacy.DEC, 2026, "CET")

    def test_happy_path_lectura_normal_cap_alerta(self):
        m = Mesura(self.disp, self.fc, self.d, "10:00", [75.0], "bpm")
        res = self.monitor.avaluar_mesura(m, self.ll, "HC-78", "932", "611")
        self.assertEqual(len(res), 0)
        self.assertEqual(len(self.spy.rebudes), 0)

    def test_non_trivial_desviacio_mitjana_notifica_metge_i_cuidador(self):
        m = Mesura(self.disp, self.fc, self.d, "10:05", [108.0], "bpm")
        res = self.monitor.avaluar_mesura(m, self.ll, "HC-78", "932", "611")
        self.assertEqual(len(res), 2)
        self.assertEqual(len(self.spy.rebudes), 2)

    def test_corner_case_lectura_critica_dispara_tambe_urgencies(self):
        m = Mesura(self.disp, self.fc, self.d, "10:10", [140.0], "bpm")
        res = self.monitor.avaluar_mesura(m, self.ll, "HC-78", "932", "611")
        self.assertEqual(len(res), 3)
        self.assertTrue(any(isinstance(a, AlertaUrgencia) for a in res))


class TestValidadorRGPD(unittest.TestCase):
    def test_happy_path_i_corner_cases(self):
        users = {
            "U1": {"consentiment_rgpd": True, "permisos": {"son": False, "activitat": True}},
            "U2": {"consentiment_rgpd": False, "permisos": {"activitat": True}},
        }
        v = ValidadorRGPD(lambda uid: users.get(uid, {}))
        self.assertTrue(v.verificar_consentiment("U1", "activitat"))
        self.assertFalse(v.verificar_consentiment("U1", "son"))
        self.assertFalse(v.verificar_consentiment("U2", "activitat"))
        with self.assertRaises(PermissionError):
            v.exigir_permis("U1", "son")
        with self.assertRaises(PermissionError):
            v.exigir_permis("U2")


if __name__ == "__main__":
    unittest.main()
