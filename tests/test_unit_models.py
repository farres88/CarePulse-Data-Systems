"""Proves unitàries (UT) de les entitats del domini P8 i P9 (T5 UAB).

Cada classe de test cobreix:
- Happy-path (flux principal)
- Non-trivial paths (camins amb dades opcionals / múltiples instàncies)
- Corner cases (violacions de restriccions d'integritat i límits)
"""

import unittest

from backend.models import (
    AlertaCuidador,
    AlertaPersonalMedic,
    AlertaUrgencia,
    Amic,
    ConstantVital,
    DataLegacy,
    DispositiuIoT,
    Familiar,
    HospitalClinica,
    Llindar,
    MesLegacy,
    Mesura,
    ModalitatVisita,
    NivellRisc,
    PersonalInfermeria,
    PersonalMedic,
    Usuari,
    Visita,
    XarxaSocial,
)


class TestDataLegacy(unittest.TestCase):
    def test_happy_path_data_valida(self):
        d = DataLegacy(dia=18, mes=MesLegacy.DEC, any=2026, zona_horaria="CET")
        self.assertEqual(d.format_text(), "18-Dec-2026 (CET)")

    def test_non_trivial_any_de_traspas(self):
        d = DataLegacy(dia=29, mes=MesLegacy.FEB, any=2024, zona_horaria="UTC")
        self.assertEqual(d.dia, 29)

    def test_corner_case_dia_invalid_febrer_no_traspas(self):
        with self.assertRaises(ValueError):
            DataLegacy(dia=29, mes=MesLegacy.FEB, any=2026, zona_horaria="CET")

    def test_corner_case_zona_buida(self):
        with self.assertRaises(ValueError):
            DataLegacy(dia=10, mes=MesLegacy.JAN, any=2026, zona_horaria="")


class TestUsuariIXarxaSocial(unittest.TestCase):
    def setUp(self):
        self.d = DataLegacy(1, MesLegacy.DEC, 2026, "CET")
        self.hosp = HospitalClinica("Hospital Clínic")
        self.fam = Familiar(
            dni="11111111A",
            nom="Antonio Garcia",
            telefons=["600111222"],
            grau_parentiu="Fill",
            genere="Home",
            direccio="Madrid",
            data_naixement=DataLegacy(14, MesLegacy.MAY, 1975, "CET"),
        )
        self.amic = Amic(
            dni="22222222B",
            nom="Rosa Puig",
            telefons=[],
            direccio="Sarrià",
            genere="Dona",
            data_naixement=DataLegacy(2, MesLegacy.MAR, 1949, "CET"),
            hobbys=["Lectura", "Caminar"],
        )

    def test_happy_path_usuari_i_comptador_emmagatzemat(self):
        u = Usuari("USR78MG", "Maria Garcia", self.d, "HC-2026-0078")
        xs = XarxaSocial(1, "Família i Amics", self.d, persones=[self.fam, self.amic])
        u.xarxes_socials.append(xs)
        self.assertEqual(xs.num_persones, 2)
        self.assertEqual(u.total_persones_xarxes(), 2)

    def test_non_trivial_afegir_i_evitar_duplicat_dni(self):
        xs = XarxaSocial(2, "Cercle", self.d, persones=[self.fam])
        xs.afegir_persona(self.amic)
        xs.afegir_persona(self.amic)  # mateix DNI no s'ha de duplicar
        self.assertEqual(xs.num_persones, 2)

    def test_corner_case_id_usuari_no_alfanumeric(self):
        with self.assertRaises(ValueError):
            Usuari("USR-78_MG!", "Maria", self.d, "HC-001")

    def test_corner_case_eliminar_ultima_persona_xarxa(self):
        xs = XarxaSocial(3, "Mínima", self.d, persones=[self.fam])
        with self.assertRaises(ValueError):
            xs.eliminar_persona(self.fam.dni)


class TestPersonalSanitariIVisita(unittest.TestCase):
    def setUp(self):
        self.d_reg = DataLegacy(1, MesLegacy.DEC, 2026, "CET")
        self.u = Usuari("USR01", "Joan", self.d_reg, "HC-01")
        self.hosp = HospitalClinica("Hospital de Sant Pau")

    def test_happy_path_metge_i_multiples_visites(self):
        metge = PersonalMedic(
            dni="33333333C",
            nom="Dr. Peña",
            telefons=["932275400"],
            hospital=self.hosp,
            num_collegiat="08-12345",
            especialitat="Geriatria",
        )
        v1 = Visita(self.u, metge, DataLegacy(2, MesLegacy.DEC, 2026, "CET"), "Revisió", ModalitatVisita.VIRTUAL)
        v2 = Visita(self.u, metge, DataLegacy(10, MesLegacy.DEC, 2026, "CET"), "Control", ModalitatVisita.PRESENCIAL, ["Enalapril"])
        self.assertEqual(v1.modalitat, ModalitatVisita.VIRTUAL)
        self.assertEqual(len(v2.prescripcio_medicaments), 1)

    def test_non_trivial_infermeria_sense_especialitat(self):
        inf = PersonalInfermeria(
            dni="44444444D",
            nom="Laura",
            telefons=["699000111"],
            hospital=self.hosp,
            assistencia_domicili=True,
        )
        self.assertTrue(inf.assistencia_domicili)

    def test_corner_case_personal_sanitari_sense_telefon(self):
        with self.assertRaises(ValueError):
            PersonalMedic(
                dni="55555555E",
                nom="Dr. Sense Tel",
                telefons=[],
                hospital=self.hosp,
                num_collegiat="08-99999",
            )

    def test_corner_case_visita_anterior_a_registre(self):
        metge = PersonalMedic(
            dni="33333333C",
            nom="Dr. Peña",
            telefons=["932275400"],
            hospital=self.hosp,
            num_collegiat="08-12345",
        )
        with self.assertRaises(ValueError):
            Visita(self.u, metge, DataLegacy(25, MesLegacy.NOV, 2026, "CET"), "Prèvia", ModalitatVisita.PRESENCIAL)


class TestIoTLlindarsIAlertes(unittest.TestCase):
    def setUp(self):
        self.fc = ConstantVital("Freqüència cardíaca")
        self.spo2 = ConstantVital("Saturació O2")
        self.disp = DispositiuIoT("SN-001", "Band S1", 5.0, 60.0, [self.fc])
        self.data = DataLegacy(17, MesLegacy.DEC, 2026, "CET")

    def test_happy_path_mesura_i_llindar(self):
        ll = Llindar("Normal FC", self.fc, 50.0, 100.0, "bpm")
        m = Mesura(self.disp, self.fc, self.data, "10:00", [72.0], "bpm")
        self.assertFalse(ll.esta_fora_de_llindar(m.valors))

    def test_non_trivial_alerta_medica_24h_i_cuidador(self):
        am = AlertaPersonalMedic("AL-1", NivellRisc.MITJA, "932000", "CLAU-24H-ABC", 24, "Taquicàrdia lleu")
        ac = AlertaCuidador("AL-2", NivellRisc.BAIX, "600000", "Truqueu a la Maria")
        self.assertEqual(am.validesa_hores, 24)
        self.assertIn("Truqueu", ac.missatge_instruccions)

    def test_corner_case_alerta_urgencia_risc_no_alt(self):
        with self.assertRaises(ValueError):
            AlertaUrgencia("AL-U1", NivellRisc.MITJA, "112", True, "HC-2026-0078")

    def test_corner_case_alerta_medica_validesa_diferent_24h(self):
        with self.assertRaises(ValueError):
            AlertaPersonalMedic("AL-M1", NivellRisc.ALT, "932000", "CLAU-12H", 12, "Missatge")

    def test_corner_case_mesura_constant_no_monitoritzada(self):
        with self.assertRaises(ValueError):
            Mesura(self.disp, self.spo2, self.data, "10:05", [97.0], "%")

    def test_corner_case_llindar_minim_superior_maxim(self):
        with self.assertRaises(ValueError):
            Llindar("Invertit", self.fc, 120.0, 60.0, "bpm")


if __name__ == "__main__":
    unittest.main()
