"""Controlador MVC principal de la plataforma integral SeniorLife (P1–P11).

Coordina tots els mòduls (Social, Xat/Videotrucada, Salut, Privacitat, IoT i CFO),
aplica els patrons de disseny (Adapter, Factory Method, Observer, Singleton),
valida les restriccions del domini P8/P9 i l'RGPD, i delega la persistència a SQLite.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from .database import RepositoriSQLite
from .models import (
    Amic,
    ConstantVital,
    DispositiuIoT,
    Familiar,
    HospitalClinica,
    Llindar,
    Mesura,
    ModalitatVisita,
    PersonalInfermeria,
    PersonalMedic,
)
from .patterns import (
    AlertaFactory,
    DataLegacyAdapter,
    DespatxadorAlertesObserver,
    MonitorConstantsVitals,
    ValidadorRGPD,
)


class SeniorLifeController:
    """Controlador MVC unificat per a tota la plataforma SeniorLife."""

    DEFAULT_USER_ID = "USR78MG"

    def __init__(self, repo: RepositoriSQLite) -> None:
        self._repo = repo
        self._adapter = DataLegacyAdapter()
        self._factory = AlertaFactory()
        self._validador_rgpd = ValidadorRGPD(self._repo.obtenir_usuari_dict)
        self._monitor = MonitorConstantsVitals(self._factory)
        self._monitor.attach(
            DespatxadorAlertesObserver(self._repo, self.DEFAULT_USER_ID, self._adapter)
        )

    def obtenir_estat_complet(self, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        return self._repo.obtenir_resum_usuari(id_usuari)

    def obtenir_analitiques_cfo(self, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        return self._repo.obtenir_analitiques_cfo(id_usuari)

    def afegir_persona_xarxa(
        self,
        dni: str,
        nom: str,
        rol: str,
        telefon: str,
        extra: str = "",
        data_naix_iso: str = "1980-05-15",
        hospital_nom: str = "Hospital Clínic de Barcelona",
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        """Valida la persona amb les classes del domini P8 i actualitza /numPersones."""
        telefons = [telefon.strip()] if telefon.strip() else []
        data_naix = self._adapter.iso_a_legacy(data_naix_iso, "CET") if data_naix_iso else None
        rol_norm = rol.strip()

        if rol_norm == "Familiar":
            obj = Familiar(
                dni=dni,
                nom=nom,
                telefons=telefons,
                grau_parentiu=extra or "Familiar",
                genere="No especificat",
                direccio="Barcelona",
                data_naixement=data_naix,
            )
            detall = f"{obj.grau_parentiu} · Naixement: {data_naix.format_text()}"
            naix_txt = data_naix.format_text()
        elif rol_norm == "Amic":
            obj = Amic(
                dni=dni,
                nom=nom,
                telefons=telefons,
                direccio="Sarrià",
                genere="No especificat",
                data_naixement=data_naix,
                hobbys=[h.strip() for h in extra.split(",") if h.strip()],
            )
            detall = f"Hobbys: {', '.join(obj.hobbys) or 'Passejar'}"
            naix_txt = data_naix.format_text()
        elif rol_norm == "PersonalMedic":
            obj = PersonalMedic(
                dni=dni,
                nom=nom,
                telefons=telefons,
                hospital=HospitalClinica(hospital_nom),
                num_collegiat=extra or "08-00001",
                especialitat="Medicina Familiar",
            )
            detall = f"Col. {obj.num_collegiat} · {hospital_nom}"
            naix_txt = ""
        elif rol_norm == "PersonalInfermeria":
            obj = PersonalInfermeria(
                dni=dni,
                nom=nom,
                telefons=telefons,
                hospital=HospitalClinica(hospital_nom),
                assistencia_domicili=(extra.lower() in ("si", "sí", "true", "domicili")),
            )
            detall = f"Domicili: {'Sí' if obj.assistencia_domicili else 'No'} · {hospital_nom}"
            naix_txt = ""
        else:
            raise ValueError(f"Rol no vàlid: '{rol}'.")

        self._repo.afegir_persona_xarxa(
            num_xarxa=101,
            dni=obj.dni,
            nom=obj.nom,
            rol=rol_norm,
            detall=detall,
            telefons=", ".join(obj.telefons) or "No indicat",
            data_naixement_legacy=naix_txt,
        )
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.registrar_auditoria(id_usuari, "Maria Garcia (Usuari)", f"Afegit a xarxa social: {obj.nom} ({rol_norm})", ara)
        return self.obtenir_estat_complet(id_usuari)

    def enviar_missatge(
        self,
        destinatari: str,
        autor: str,
        tipus: str,
        contingut: str,
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        """Envia un missatge instantani de text, imatge o veu (CU-03)."""
        tipus_norm = tipus.strip().lower()
        if tipus_norm not in ("text", "imatge", "veu"):
            raise ValueError("El tipus de missatge ha de ser text, imatge o veu.")
        if not contingut or not contingut.strip():
            raise ValueError("El contingut del missatge no pot ser buit.")
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.desar_missatge(id_usuari, destinatari, autor, tipus_norm, contingut.strip(), ara)
        return self.obtenir_estat_complet(id_usuari)

    def marcar_medicacio(self, id_med: int, presa: bool, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        self._repo.marcar_medicament(id_med, presa)
        ara = self._adapter.dt_a_legacy(datetime.now())
        accio = "Presa de medicació confirmada" if presa else "Presa de medicació desfeta (Undo)"
        self._repo.registrar_auditoria(id_usuari, "Maria Garcia (Usuari)", accio, ara)
        return self.obtenir_estat_complet(id_usuari)

    def editar_medicacio(self, id_med: int, dosi: str, hora: str, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        """Permet al personal mèdic modificar la posologia i alertes (CU-10)."""
        if not dosi.strip() or not hora.strip():
            raise ValueError("La dosi i l'hora de medicació són obligatòries.")
        self._repo.editar_medicament(id_med, dosi.strip(), hora.strip())
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.registrar_auditoria(
            id_usuari,
            "Dr. Pascual Peña (CU-10)",
            f"Posologia modificada (med #{id_med}): {dosi.strip()} a les {hora.strip()}",
            ara,
        )
        return self.obtenir_estat_complet(id_usuari)

    def canviar_privacitat(self, modul: str, actiu: bool, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        self._repo.actualitzar_permis(id_usuari, modul, actiu)
        ara = self._adapter.dt_a_legacy(datetime.now())
        estat_txt = "ACTIVAT" if actiu else "PAUSAT"
        self._repo.registrar_auditoria(
            id_usuari,
            "Maria Garcia (Usuari)",
            f"Control privacitat: mòdul '{modul}' {estat_txt}",
            ara,
        )
        return self.obtenir_estat_complet(id_usuari)

    def gestionar_grup(self, id_grup: int, unit: bool, id_usuari: str = DEFAULT_USER_ID) -> Dict[str, Any]:
        self._repo.unir_grup(id_grup, unit)
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.registrar_auditoria(
            id_usuari,
            "Maria Garcia (Usuari)",
            f"{'Adhesió' if unit else 'Baixa'} en grup d'interès #{id_grup}",
            ara,
        )
        return self.obtenir_estat_complet(id_usuari)

    def completar_registre_medic(
        self,
        consentiment: bool,
        malalties: str,
        estat: str = "Actiu",
        cita_videoconf: Optional[str] = None,
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        if not consentiment:
            estat_final = "Cancel·lat (sense RGPD)"
        else:
            estat_final = estat if estat in ("Actiu", "Pendent de validació") else "Actiu"
        self._repo.actualitzar_registre_medic(id_usuari, consentiment, malalties.strip(), estat_final, cita_videoconf)
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.registrar_auditoria(
            id_usuari,
            "Maria / Dr. Peña (CU-01)",
            f"Registre mèdic actualitzat -> Estat: {estat_final}",
            ara,
        )
        return self.obtenir_estat_complet(id_usuari)

    def consultar_com_a_familiar(
        self,
        nom_familiar: str = "Antonio Garcia (Familiar)",
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        """Executa CU-09 respectant estrictament RGPD i mòduls pausats + registra auditoria."""
        resum = self.obtenir_estat_complet(id_usuari)
        u = resum["usuari"]
        ara = self._adapter.dt_a_legacy(datetime.now())

        if not self._validador_rgpd.verificar_consentiment(id_usuari):
            self._repo.registrar_auditoria(id_usuari, nom_familiar, "Intent de consulta DENEGAT (sense RGPD)", ara)
            return {
                "autoritzat": False,
                "motiu": "La persona gran no té activat el consentiment explícit RGPD.",
                "dades": {},
                "pausats": [],
                "auditoria": self._repo.llistar_auditoria(id_usuari),
            }

        mesures = resum["ultimes_mesures"]
        visibles: Dict[str, Any] = {}
        pausats: List[str] = []

        if self._validador_rgpd.verificar_consentiment(id_usuari, "activitat"):
            visibles["Passos"] = mesures.get("Passos")
        else:
            pausats.append("Activitat física (Passos)")

        if self._validador_rgpd.verificar_consentiment(id_usuari, "son"):
            visibles["Son"] = mesures.get("Son")
        else:
            pausats.append("Hores i cicles de Son")

        if self._validador_rgpd.verificar_consentiment(id_usuari, "constants"):
            for k in ("Freqüència cardíaca", "Electrocardiograma (ECG)", "Saturació O2", "Temperatura"):
                if k in mesures:
                    visibles[k] = mesures[k]
        else:
            pausats.append("Constants vitals (Wearable i ECG)")

        self._repo.registrar_auditoria(
            id_usuari,
            nom_familiar,
            "Consulta del panell de salut familiar (CU-09)",
            ara,
        )
        return {
            "autoritzat": True,
            "usuari_nom": u["nom"],
            "perfil_medic_estat": u["perfil_medic_estat"],
            "dades": visibles,
            "pausats": pausats,
            "llindars": resum["llindars"],
            "auditoria": self._repo.llistar_auditoria(id_usuari),
        }

    def registrar_visita_medica(
        self,
        nom_sanitari: str,
        rol_sanitari: str,
        hospital: str,
        data_iso: str,
        tipus_visita: str,
        modalitat: str,
        prescripcio: str,
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        mod_enum = ModalitatVisita(modalitat.strip().lower())
        data_leg = self._adapter.iso_a_legacy(data_iso, "CET")
        self._repo.desar_visita(
            id_usuari, nom_sanitari, rol_sanitari, hospital, data_leg, tipus_visita, mod_enum.value, prescripcio
        )
        self._repo.registrar_auditoria(
            id_usuari,
            nom_sanitari,
            f"Visita {mod_enum.value} registrada ({data_leg.format_text()})",
            data_leg,
        )
        return self.obtenir_estat_complet(id_usuari)

    def actualitzar_llindar(
        self,
        constant_nom: str,
        minim: float,
        maxim: float,
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        self._repo.actualitzar_llindar(id_usuari, constant_nom, float(minim), float(maxim))
        ara = self._adapter.dt_a_legacy(datetime.now())
        self._repo.registrar_auditoria(
            id_usuari,
            "Dr. Pascual Peña (CU-11)",
            f"Llindar actualitzat per '{constant_nom}': [{minim} - {maxim}]",
            ara,
        )
        return self.obtenir_estat_complet(id_usuari)

    def registrar_mesura_iot(
        self,
        constant_nom: str,
        valor: float,
        id_usuari: str = DEFAULT_USER_ID,
    ) -> Dict[str, Any]:
        """Registra una lectura IoT i dispara Observer + Factory Method si supera el llindar."""
        resum = self.obtenir_estat_complet(id_usuari)
        u = resum["usuari"]
        if not resum["dispositius_iot"]:
            raise ValueError("L'usuari no té cap dispositiu IoT vinculat.")
        disp_row = resum["dispositius_iot"][0]
        ll_row = self._repo.obtenir_llindar(id_usuari, constant_nom)

        const = ConstantVital(constant_nom)
        disp = DispositiuIoT(
            num_serie=disp_row["num_serie"],
            nom=disp_row["nom"],
            potencia=float(disp_row["potencia"]),
            frequencia_mostreig=float(disp_row["frequencia_mostreig"]),
            constants_monitoritzades=[ConstantVital(c) for c in disp_row["constants"]],
        )
        llindar = Llindar(
            nom=ll_row["nom_llindar"],
            constant_vital=const,
            nivell_minim=float(ll_row["nivell_minim"]),
            nivell_maxim=float(ll_row["nivell_maxim"]),
            unitats=ll_row["unitats"],
        )
        ara_dt = datetime.now()
        data_leg = self._adapter.dt_a_legacy(ara_dt, "CET")
        mesura = Mesura(
            dispositiu=disp,
            constant=const,
            data=data_leg,
            hora=ara_dt.strftime("%H:%M"),
            valors=[float(valor)],
            unitats=llindar.unitats,
        )
        self._repo.desar_mesura(disp.num_serie, mesura)

        alertes = self._monitor.avaluar_mesura(
            mesura=mesura,
            llindar=llindar,
            codi_historia_clinica=u["codi_historia_clinica"],
            telefon_medic="932275400",
            telefon_cuidador="611223344",
            telefon_urgencies="112",
        )
        return {
            "mesura_desada": {
                "constant": constant_nom,
                "valor": float(valor),
                "unitats": llindar.unitats,
                "data_legacy": data_leg.format_text(),
                "hora": mesura.hora,
            },
            "alertes_generades": [
                {"id": a.id_alerta, "nivell_risc": a.nivell_risc.value, "telefon": a.telefon_contacte}
                for a in alertes
            ],
            "estat": self.obtenir_estat_complet(id_usuari),
        }
