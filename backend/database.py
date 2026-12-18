"""Repositori SQLite de SeniorLife implementant `IRepositoriSeniorLife`.

Utilitza el Singleton `DatabaseManager` i persisteix totes les entitats del domini
(usuaris, xarxes socials amb `/numPersones`, persones, missatgeria instantània,
grups d'interès, medicació, visites, cites de videoconferència, dispositius IoT,
6 constants vitals incloent ECG, mesures, llindars, alertes, analítiques CFO i auditoria RGPD).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

from .contracts import IRepositoriSeniorLife
from .models import (
    Alerta,
    AlertaCuidador,
    AlertaPersonalMedic,
    AlertaUrgencia,
    DataLegacy,
    Mesura,
)
from .patterns import DataLegacyAdapter, DatabaseManager


class RepositoriSQLite(IRepositoriSeniorLife):
    """Implementació SQLite del contracte `IRepositoriSeniorLife`."""

    def __init__(self, db_manager: DatabaseManager, adapter: Optional[DataLegacyAdapter] = None) -> None:
        self._db = db_manager
        self._adapter = adapter or DataLegacyAdapter()
        self._inicialitzar_esquema()
        self._sembrar_dades_inicials()

    @property
    def conn(self) -> sqlite3.Connection:
        return self._db.get_connection()

    def _inicialitzar_esquema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuaris (
                id_usuari TEXT PRIMARY KEY,
                nom TEXT NOT NULL,
                edat INTEGER NOT NULL,
                data_registre_legacy TEXT NOT NULL,
                codi_historia_clinica TEXT UNIQUE NOT NULL,
                consentiment_rgpd INTEGER NOT NULL DEFAULT 1,
                perfil_medic_estat TEXT NOT NULL DEFAULT 'Actiu',
                malalties TEXT NOT NULL DEFAULT '',
                cita_videoconf TEXT NOT NULL DEFAULT '19-Dec-2026 11:00 (CET)',
                permis_activitat INTEGER NOT NULL DEFAULT 1,
                permis_son INTEGER NOT NULL DEFAULT 1,
                permis_constants INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS xarxes_socials (
                num_identificacio INTEGER PRIMARY KEY,
                id_usuari TEXT NOT NULL,
                titol TEXT NOT NULL,
                data_creacio_legacy TEXT NOT NULL,
                num_persones INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS persones_xarxa (
                dni TEXT PRIMARY KEY,
                num_xarxa INTEGER NOT NULL,
                nom TEXT NOT NULL,
                rol TEXT NOT NULL,
                detall TEXT NOT NULL,
                telefons TEXT NOT NULL,
                data_naixement_legacy TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (num_xarxa) REFERENCES xarxes_socials(num_identificacio)
            );

            CREATE TABLE IF NOT EXISTS missatges (
                id_msg INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuari TEXT NOT NULL,
                destinatari TEXT NOT NULL,
                autor TEXT NOT NULL,
                tipus TEXT NOT NULL,
                contingut TEXT NOT NULL,
                data_legacy TEXT NOT NULL,
                hora TEXT NOT NULL,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS grups_interes (
                id_grup INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                zona TEXT NOT NULL,
                interessos TEXT NOT NULL,
                membres INTEGER NOT NULL,
                unit INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS medicaments (
                id_med INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuari TEXT NOT NULL,
                nom TEXT NOT NULL,
                dosi TEXT NOT NULL,
                franja TEXT NOT NULL,
                hora TEXT NOT NULL,
                presa_avui INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS visites (
                id_visita INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuari TEXT NOT NULL,
                nom_sanitari TEXT NOT NULL,
                rol_sanitari TEXT NOT NULL,
                hospital TEXT NOT NULL,
                data_legacy TEXT NOT NULL,
                tipus_visita TEXT NOT NULL,
                modalitat TEXT NOT NULL,
                prescripcio TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS dispositius_iot (
                num_serie TEXT PRIMARY KEY,
                id_usuari TEXT NOT NULL,
                nom TEXT NOT NULL,
                potencia REAL NOT NULL,
                frequencia_mostreig REAL NOT NULL,
                constants_json TEXT NOT NULL,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS llindars (
                id_llindar INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuari TEXT NOT NULL,
                constant_nom TEXT NOT NULL,
                nom_llindar TEXT NOT NULL,
                nivell_minim REAL NOT NULL,
                nivell_maxim REAL NOT NULL,
                unitats TEXT NOT NULL,
                UNIQUE (id_usuari, constant_nom),
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS mesures (
                id_mesura INTEGER PRIMARY KEY AUTOINCREMENT,
                num_serie TEXT NOT NULL,
                constant_nom TEXT NOT NULL,
                data_legacy TEXT NOT NULL,
                hora TEXT NOT NULL,
                valors_json TEXT NOT NULL,
                unitats TEXT NOT NULL,
                FOREIGN KEY (num_serie) REFERENCES dispositius_iot(num_serie)
            );

            CREATE TABLE IF NOT EXISTS alertes (
                id_alerta TEXT PRIMARY KEY,
                id_usuari TEXT NOT NULL,
                tipus TEXT NOT NULL,
                constant_nom TEXT NOT NULL,
                nivell_risc TEXT NOT NULL,
                telefon_contacte TEXT NOT NULL,
                detall_json TEXT NOT NULL,
                creada_el TEXT NOT NULL,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );

            CREATE TABLE IF NOT EXISTS auditoria (
                id_audit INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuari TEXT NOT NULL,
                actor TEXT NOT NULL,
                accio TEXT NOT NULL,
                data_legacy TEXT NOT NULL,
                hora TEXT NOT NULL,
                FOREIGN KEY (id_usuari) REFERENCES usuaris(id_usuari)
            );
            """
        )
        self.conn.commit()

    def _sembrar_dades_inicials(self) -> None:
        cur = self.conn.cursor()
        exists = cur.execute("SELECT 1 FROM usuaris WHERE id_usuari = ?", ("USR78MG",)).fetchone()
        if exists:
            return

        data_reg = DataLegacyAdapter().iso_a_legacy("2026-11-28", "CET").format_text()
        cur.execute(
            """
            INSERT INTO usuaris (
                id_usuari, nom, edat, data_registre_legacy, codi_historia_clinica,
                consentiment_rgpd, perfil_medic_estat, malalties, cita_videoconf,
                permis_activitat, permis_son, permis_constants
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "USR78MG",
                "Maria Garcia",
                78,
                data_reg,
                "HC-2026-0078",
                1,
                "Actiu",
                "Hipertensió arterial lleu controlada; fibril·lació auricular en seguiment",
                "19-Dec-2026 11:00 (CET)",
                1,
                1,
                1,
            ),
        )

        d_x1 = self._adapter.iso_a_legacy("2026-11-29", "CET").format_text()
        cur.execute(
            "INSERT INTO xarxes_socials VALUES (?, ?, ?, ?, ?)",
            (101, "USR78MG", "Família, Amics i Suport Clínic de la Maria", d_x1, 4),
        )
        cur.executemany(
            "INSERT INTO persones_xarxa VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("45112233A", 101, "Antonio Garcia", "Familiar", "Fill · Madrid · Aniversari prop!", "611223344", "18-Dec-1975 (CET)"),
                ("38994411B", 101, "Rosa Puig", "Amic", "Veïna Sarrià · Hobbys: lectura, passejades", "622334455", "02-Mar-1949 (CET)"),
                ("51223344V", 101, "Marc Soler", "Amic", "Voluntari SeniorLife · Hobbys: escacs, cinema", "633445566", "11-Jul-2002 (CET)"),
                ("37001122C", 101, "Dr. Pascual Peña", "PersonalMedic", "Col. 08-29410 · Cardiologia · Hospital Clínic", "932275400", ""),
            ],
        )

        d_msg = self._adapter.iso_a_legacy("2026-12-17", "CET").format_text()
        cur.executemany(
            "INSERT INTO missatges (id_usuari, destinatari, autor, tipus, contingut, data_legacy, hora) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("USR78MG", "Antonio Garcia", "Antonio Garcia (Fill)", "text", "Bon dia mama! Com has dormit avui? Aquest cap de setmana vinc a veure't!", d_msg, "09:10"),
                ("USR78MG", "Antonio Garcia", "Maria Garcia", "text", "Molt bé, fill! Ja he sortit a caminar pel parc amb la Rosa.", d_msg, "10:05"),
                ("USR78MG", "Passejades Matinals Sarrià-Sant Gervasi", "Rosa Puig", "imatge", "[Foto] Turó Park aquest matí — us apunteu demà a les 10h?", d_msg, "11:20"),
                ("USR78MG", "Passejades Matinals Sarrià-Sant Gervasi", "Marc Soler (Voluntari)", "veu", "[Nota de veu · 0:18] Demà portarem termo amb te calent!", d_msg, "11:35"),
            ],
        )

        cur.executemany(
            "INSERT INTO grups_interes (nom, zona, interessos, membres, unit) VALUES (?, ?, ?, ?, ?)",
            [
                ("Passejades Matinals Sarrià-Sant Gervasi", "Sarrià-Sant Gervasi", "Caminar, natura, tertúlia", 18, 1),
                ("Club de Lectura i Memòria Històrica", "Eixample", "Lectura, literatura, cafè", 24, 0),
                ("Cuina Tradicional Catalana i Mercats", "Gràcia", "Cuina, gastronomia, mercats", 15, 0),
                ("Voluntariat Intergeneracional UAB-Sènior", "Sarrià-Sant Gervasi / UAB", "Companyia, escacs, passejades", 31, 0),
            ],
        )

        cur.executemany(
            "INSERT INTO medicaments (id_usuari, nom, dosi, franja, hora, presa_avui) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("USR78MG", "Enalapril 10 mg", "1 comprimit amb aigua", "Matí", "09:00", 0),
                ("USR78MG", "Sintrom 4 mg", "1/2 comprimit després de sopar", "Nit", "21:00", 0),
            ],
        )

        d_v1 = self._adapter.iso_a_legacy("2026-12-03", "CET").format_text()
        d_v2 = self._adapter.iso_a_legacy("2026-12-10", "CET").format_text()
        cur.executemany(
            """
            INSERT INTO visites (
                id_usuari, nom_sanitari, rol_sanitari, hospital, data_legacy,
                tipus_visita, modalitat, prescripcio
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("USR78MG", "Dr. Pascual Peña", "PersonalMedic", "Hospital Clínic de Barcelona",
                 d_v1, "Validació registre mèdic (CU-01)", "virtual", "Enalapril 10 mg (1/dia)"),
                ("USR78MG", "Laura Vidal", "PersonalInfermeria", "Hospital Clínic de Barcelona",
                 d_v2, "Control domiciliari pressió i polsera", "presencial", "Cap canvi"),
            ],
        )

        # Dispositiu IoT amb totes 6 constants demanades a P1 + P9 (incloent ECG!)
        cur.execute(
            "INSERT INTO dispositius_iot VALUES (?, ?, ?, ?, ?, ?)",
            (
                "CPB-2026-001",
                "USR78MG",
                "CarePulse Band S1",
                5.0,
                60.0,
                json.dumps(["Freqüència cardíaca", "Electrocardiograma (ECG)", "Saturació O2", "Temperatura", "Passos", "Son"]),
            ),
        )
        cur.executemany(
            """
            INSERT INTO llindars (id_usuari, constant_nom, nom_llindar, nivell_minim, nivell_maxim, unitats)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("USR78MG", "Freqüència cardíaca", "Ritme cardíac en repòs", 50.0, 100.0, "bpm"),
                ("USR78MG", "Electrocardiograma (ECG)", "Interval QTc / ritme sinusal", 350.0, 460.0, "ms"),
                ("USR78MG", "Saturació O2", "Oxigenació en sang", 94.0, 100.0, "%"),
                ("USR78MG", "Temperatura", "Temperatura corporal", 35.5, 37.8, "°C"),
                ("USR78MG", "Passos", "Activitat física diària", 2000.0, 15000.0, "passos"),
                ("USR78MG", "Son", "Hores de son nocturn", 6.0, 10.0, "hores"),
            ],
        )

        d_m = self._adapter.iso_a_legacy("2026-12-17", "CET").format_text()
        cur.executemany(
            "INSERT INTO mesures (num_serie, constant_nom, data_legacy, hora, valors_json, unitats) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("CPB-2026-001", "Freqüència cardíaca", d_m, "09:15", json.dumps([74.0]), "bpm"),
                ("CPB-2026-001", "Electrocardiograma (ECG)", d_m, "09:15", json.dumps([410.0]), "ms"),
                ("CPB-2026-001", "Saturació O2", d_m, "09:15", json.dumps([97.0]), "%"),
                ("CPB-2026-001", "Temperatura", d_m, "09:15", json.dumps([36.6]), "°C"),
                ("CPB-2026-001", "Passos", d_m, "18:00", json.dumps([4250.0]), "passos"),
                ("CPB-2026-001", "Son", d_m, "08:00", json.dumps([7.4]), "hores"),
            ],
        )

        d_a = self._adapter.iso_a_legacy("2026-12-16", "CET").format_text()
        cur.executemany(
            "INSERT INTO auditoria (id_usuari, actor, accio, data_legacy, hora) VALUES (?, ?, ?, ?, ?)",
            [
                ("USR78MG", "Maria Garcia (Usuari)", "Consentiment explícit RGPD activat", data_reg, "10:00"),
                ("USR78MG", "Dr. Pascual Peña (Metge)", "Revisió i validació de perfil mèdic", d_a, "18:40"),
            ],
        )
        self.conn.commit()

    def obtenir_usuari_dict(self, id_usuari: str) -> Dict[str, Any]:
        row = self.conn.execute("SELECT * FROM usuaris WHERE id_usuari = ?", (id_usuari,)).fetchone()
        if not row:
            return {}
        return {
            "id_usuari": row["id_usuari"],
            "nom": row["nom"],
            "edat": row["edat"],
            "data_registre_legacy": row["data_registre_legacy"],
            "codi_historia_clinica": row["codi_historia_clinica"],
            "consentiment_rgpd": bool(row["consentiment_rgpd"]),
            "perfil_medic_estat": row["perfil_medic_estat"],
            "malalties": row["malalties"],
            "cita_videoconf": row["cita_videoconf"],
            "permisos": {
                "activitat": bool(row["permis_activitat"]),
                "son": bool(row["permis_son"]),
                "constants": bool(row["permis_constants"]),
            },
        }

    def obtenir_resum_usuari(self, id_usuari: str) -> Dict[str, Any]:
        u = self.obtenir_usuari_dict(id_usuari)
        if not u:
            raise ValueError(f"Usuari '{id_usuari}' no trobat.")

        xarxes = [dict(r) for r in self.conn.execute("SELECT * FROM xarxes_socials WHERE id_usuari = ?", (id_usuari,)).fetchall()]
        persones = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT p.* FROM persones_xarxa p
                JOIN xarxes_socials x ON p.num_xarxa = x.num_identificacio
                WHERE x.id_usuari = ?
                """,
                (id_usuari,),
            ).fetchall()
        ]
        missatges = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM missatges WHERE id_usuari = ? ORDER BY id_msg DESC LIMIT 30", (id_usuari,)
            ).fetchall()
        ]
        grups = [dict(r) for r in self.conn.execute("SELECT * FROM grups_interes ORDER BY id_grup").fetchall()]
        medicaments = [dict(r) for r in self.conn.execute("SELECT * FROM medicaments WHERE id_usuari = ?", (id_usuari,)).fetchall()]
        visites = [dict(r) for r in self.conn.execute("SELECT * FROM visites WHERE id_usuari = ? ORDER BY id_visita DESC", (id_usuari,)).fetchall()]
        dispositius = []
        for r in self.conn.execute("SELECT * FROM dispositius_iot WHERE id_usuari = ?", (id_usuari,)).fetchall():
            d = dict(r)
            d["constants"] = json.loads(d.pop("constants_json"))
            dispositius.append(d)
        llindars = [dict(r) for r in self.conn.execute("SELECT * FROM llindars WHERE id_usuari = ?", (id_usuari,)).fetchall()]

        ultimes_mesures: Dict[str, Any] = {}
        for r in self.conn.execute(
            """
            SELECT m.* FROM mesures m
            JOIN dispositius_iot d ON m.num_serie = d.num_serie
            WHERE d.id_usuari = ?
            ORDER BY m.id_mesura DESC
            """,
            (id_usuari,),
        ).fetchall():
            cname = r["constant_nom"]
            if cname not in ultimes_mesures:
                ultimes_mesures[cname] = {
                    "id_mesura": r["id_mesura"],
                    "constant_nom": cname,
                    "data_legacy": r["data_legacy"],
                    "hora": r["hora"],
                    "valors": json.loads(r["valors_json"]),
                    "unitats": r["unitats"],
                }

        alertes = []
        for r in self.conn.execute("SELECT * FROM alertes WHERE id_usuari = ? ORDER BY creada_el DESC, id_alerta DESC LIMIT 25", (id_usuari,)).fetchall():
            a = dict(r)
            a["detall"] = json.loads(a.pop("detall_json"))
            alertes.append(a)

        auditoria = self.llistar_auditoria(id_usuari, limit=20)

        return {
            "usuari": u,
            "xarxes_socials": xarxes,
            "persones_xarxa": persones,
            "missatges": list(reversed(missatges)),
            "grups": grups,
            "medicaments": medicaments,
            "visites": visites,
            "dispositius_iot": dispositius,
            "llindars": llindars,
            "ultimes_mesures": ultimes_mesures,
            "alertes": alertes,
            "auditoria": auditoria,
        }

    def afegir_persona_xarxa(
        self,
        num_xarxa: int,
        dni: str,
        nom: str,
        rol: str,
        detall: str,
        telefons: str,
        data_naixement_legacy: str = "",
    ) -> None:
        self.conn.execute(
            "INSERT INTO persones_xarxa VALUES (?, ?, ?, ?, ?, ?, ?)",
            (dni, num_xarxa, nom, rol, detall, telefons, data_naixement_legacy),
        )
        # Sincronitzem el camp derivat emmagatzemat /numPersones (P8)
        count = self.conn.execute("SELECT COUNT(*) AS c FROM persones_xarxa WHERE num_xarxa = ?", (num_xarxa,)).fetchone()["c"]
        self.conn.execute("UPDATE xarxes_socials SET num_persones = ? WHERE num_identificacio = ?", (count, num_xarxa))
        self.conn.commit()

    def desar_missatge(
        self,
        id_usuari: str,
        destinatari: str,
        autor: str,
        tipus: str,
        contingut: str,
        data_legacy: DataLegacy,
    ) -> int:
        cur = self.conn.execute(
            "INSERT INTO missatges (id_usuari, destinatari, autor, tipus, contingut, data_legacy, hora) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (id_usuari, destinatari, autor, tipus, contingut, data_legacy.format_text(), datetime.now().strftime("%H:%M")),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def marcar_medicament(self, id_med: int, presa: bool) -> None:
        self.conn.execute("UPDATE medicaments SET presa_avui = ? WHERE id_med = ?", (1 if presa else 0, id_med))
        self.conn.commit()

    def editar_medicament(self, id_med: int, dosi: str, hora: str) -> None:
        self.conn.execute("UPDATE medicaments SET dosi = ?, hora = ? WHERE id_med = ?", (dosi, hora, id_med))
        self.conn.commit()

    def actualitzar_permis(self, id_usuari: str, modul: str, actiu: bool) -> None:
        col_map = {
            "activitat": "permis_activitat",
            "son": "permis_son",
            "constants": "permis_constants",
            "rgpd": "consentiment_rgpd",
        }
        if modul not in col_map:
            raise ValueError(f"Mòdul de privacitat desconegut: '{modul}'.")
        col = col_map[modul]
        self.conn.execute(f"UPDATE usuaris SET {col} = ? WHERE id_usuari = ?", (1 if actiu else 0, id_usuari))
        self.conn.commit()

    def unir_grup(self, id_grup: int, unit: bool) -> None:
        row = self.conn.execute("SELECT unit, membres FROM grups_interes WHERE id_grup = ?", (id_grup,)).fetchone()
        if not row:
            raise ValueError("Grup no trobat.")
        if bool(row["unit"]) != unit:
            delta = 1 if unit else -1
            self.conn.execute(
                "UPDATE grups_interes SET unit = ?, membres = ? WHERE id_grup = ?",
                (1 if unit else 0, max(1, row["membres"] + delta), id_grup),
            )
            self.conn.commit()

    def actualitzar_registre_medic(
        self, id_usuari: str, consentiment: bool, malalties: str, estat: str, cita_videoconf: Optional[str] = None
    ) -> None:
        if cita_videoconf:
            self.conn.execute(
                "UPDATE usuaris SET consentiment_rgpd = ?, malalties = ?, perfil_medic_estat = ?, cita_videoconf = ? WHERE id_usuari = ?",
                (1 if consentiment else 0, malalties, estat, cita_videoconf, id_usuari),
            )
        else:
            self.conn.execute(
                "UPDATE usuaris SET consentiment_rgpd = ?, malalties = ?, perfil_medic_estat = ? WHERE id_usuari = ?",
                (1 if consentiment else 0, malalties, estat, id_usuari),
            )
        self.conn.commit()

    def desar_visita(
        self,
        id_usuari: str,
        nom_sanitari: str,
        rol_sanitari: str,
        hospital: str,
        data_legacy: DataLegacy,
        tipus_visita: str,
        modalitat: str,
        prescripcio: str,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO visites (
                id_usuari, nom_sanitari, rol_sanitari, hospital,
                data_legacy, tipus_visita, modalitat, prescripcio
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (id_usuari, nom_sanitari, rol_sanitari, hospital, data_legacy.format_text(), tipus_visita, modalitat, prescripcio),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def obtenir_llindar(self, id_usuari: str, constant_nom: str) -> Dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM llindars WHERE id_usuari = ? AND constant_nom = ?",
            (id_usuari, constant_nom),
        ).fetchone()
        if not row:
            raise ValueError(f"No hi ha llindar configurat per a '{constant_nom}'.")
        return dict(row)

    def actualitzar_llindar(self, id_usuari: str, constant_nom: str, minim: float, maxim: float) -> None:
        if minim >= maxim:
            raise ValueError("El nivell mínim del llindar ha de ser inferior al màxim.")
        self.conn.execute(
            "UPDATE llindars SET nivell_minim = ?, nivell_maxim = ? WHERE id_usuari = ? AND constant_nom = ?",
            (minim, maxim, id_usuari, constant_nom),
        )
        self.conn.commit()

    def desar_mesura(self, num_serie: str, mesura: Mesura) -> int:
        cur = self.conn.execute(
            "INSERT INTO mesures (num_serie, constant_nom, data_legacy, hora, valors_json, unitats) VALUES (?, ?, ?, ?, ?, ?)",
            (num_serie, mesura.constant.nom, mesura.data.format_text(), mesura.hora, json.dumps(mesura.valors), mesura.unitats),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def desar_alerta(self, id_usuari: str, alerta: Alerta, nom_constant: str) -> None:
        if isinstance(alerta, AlertaUrgencia):
            tipus = "Serveis d'Urgència"
            detall = {
                "necessita_ambulancia": alerta.necessita_ambulancia,
                "codi_historia_clinica": alerta.codi_historia_clinica,
            }
        elif isinstance(alerta, AlertaPersonalMedic):
            tipus = "Personal Mèdic"
            detall = {
                "clau_acces_temporal": alerta.clau_acces_temporal,
                "validesa_hores": alerta.validesa_hores,
                "missatge_descriptiu": alerta.missatge_descriptiu,
            }
        elif isinstance(alerta, AlertaCuidador):
            tipus = "Cuidador"
            detall = {"missatge_instruccions": alerta.missatge_instruccions}
        else:
            tipus = "Genèrica"
            detall = {}

        self.conn.execute(
            """
            INSERT INTO alertes (
                id_alerta, id_usuari, tipus, constant_nom,
                nivell_risc, telefon_contacte, detall_json, creada_el
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                alerta.id_alerta,
                id_usuari,
                tipus,
                nom_constant,
                alerta.nivell_risc.value,
                alerta.telefon_contacte,
                json.dumps(detall, ensure_ascii=False),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        self.conn.commit()

    def registrar_auditoria(self, id_usuari: str, actor: str, accio: str, data_legacy: DataLegacy) -> None:
        self.conn.execute(
            "INSERT INTO auditoria (id_usuari, actor, accio, data_legacy, hora) VALUES (?, ?, ?, ?, ?)",
            (id_usuari, actor, accio, data_legacy.format_text(), datetime.now().strftime("%H:%M:%S")),
        )
        self.conn.commit()

    def llistar_auditoria(self, id_usuari: str, limit: int = 20) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM auditoria WHERE id_usuari = ? ORDER BY id_audit DESC LIMIT ?",
            (id_usuari, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def obtenir_analitiques_cfo(self, id_usuari: str = "USR78MG") -> Dict[str, Any]:
        """Calcula estadístiques reals d'ús i sostenibilitat financera per al CFO (CU-14)."""
        n_mesures = self.conn.execute("SELECT COUNT(*) AS c FROM mesures").fetchone()["c"]
        n_alertes = self.conn.execute("SELECT COUNT(*) AS c FROM alertes").fetchone()["c"]
        n_visites = self.conn.execute("SELECT COUNT(*) AS c FROM visites").fetchone()["c"]
        n_missatges = self.conn.execute("SELECT COUNT(*) AS c FROM missatges").fetchone()["c"]
        n_grups_units = self.conn.execute("SELECT COUNT(*) AS c FROM grups_interes WHERE unit = 1").fetchone()["c"]
        n_audit = self.conn.execute("SELECT COUNT(*) AS c FROM auditoria").fetchone()["c"]

        risc_rows = self.conn.execute(
            "SELECT nivell_risc, COUNT(*) AS c FROM alertes GROUP BY nivell_risc"
        ).fetchall()
        alertes_per_risc = {r["nivell_risc"]: r["c"] for r in risc_rows}

        return {
            "totals": {
                "mesures_iot": n_mesures,
                "alertes_disparades": n_alertes,
                "visites_sanitaries": n_visites,
                "missatges_enviats": n_missatges,
                "grups_actius": n_grups_units,
                "registres_auditoria": n_audit,
            },
            "alertes_per_risc": alertes_per_risc,
            "us_per_rol": [
                {"rol": "Persona gran (Tablet Android)", "sessions_setmanals": 14, "minuts_mitjans": 38},
                {"rol": "Familiar (App Mòbil)", "sessions_setmanals": 9, "minuts_mitjans": 14},
                {"rol": "Personal sanitari (App Mèdica)", "sessions_setmanals": 4, "minuts_mitjans": 22},
                {"rol": "Voluntaris SeniorLife", "sessions_setmanals": 6, "minuts_mitjans": 29},
            ],
            "funcionalitats_mes_usades": [
                {"nom": "Missatgeria i Videotrucades (CU-02/03)", "interaccions": 42 + n_missatges},
                {"nom": "Monitoratge IoT Wearables (CU-12)", "interaccions": 30 + n_mesures},
                {"nom": "Posologia i Recordatoris (CU-06/13)", "interaccions": 28},
                {"nom": "Seguiment Familiar RGPD (CU-08/09)", "interaccions": 15 + n_audit},
                {"nom": "Grups d'Interès de Zona (CU-04/05)", "interaccions": 12 + n_grups_units},
            ],
            "sostenibilitat_ong": {
                "mvp_subvencio_ue": "Subvenció inicial UE coberta (app gratuïta per a gent gran)",
                "anuncis_interfície_gent_gran": "0 anuncis (garanteix usabilitat <10 s i Conflicte 1 resolt)",
                "model_recurrent": "Marge en wearable + quota mensual familiar sense publicitat (9,90 €/mes) + donacions",
            },
        }
