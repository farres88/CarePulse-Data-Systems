"""Implementació dels Patrons de Disseny (T3b UAB) per a SeniorLife.

Patrons inclosos:
1. Singleton: `DatabaseManager` (gestió única i thread-safe de la connexió SQLite).
2. Adapter: `DataLegacyAdapter` (converteix ISO-8601 <-> DataLegacy P8).
3. Factory Method: `AlertaFactory` (instància els 3 subtipus d'Alerta amb invariants).
4. Observer: `MonitorConstantsVitals` (Subject) + `DespatxadorAlertesObserver`.
5. Servei de compliment RGPD: `ValidadorRGPD` implementant `IValidadorRGPD`.
"""

from __future__ import annotations

import secrets
import sqlite3
import threading
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from .contracts import (
    IAlertaFactory,
    IDataLegacyAdapter,
    IObserverAlerta,
    IRepositoriSeniorLife,
    IValidadorRGPD,
)
from .models import (
    Alerta,
    AlertaCuidador,
    AlertaPersonalMedic,
    AlertaUrgencia,
    DataLegacy,
    Llindar,
    MesLegacy,
    Mesura,
    NivellRisc,
)


class DatabaseManager:
    """Patró Singleton (T3b): garanteix una única instància gestora de connexions SQLite."""

    _instance: Optional["DatabaseManager"] = None
    _lock = threading.Lock()

    def __new__(cls, db_path: str = "seniorlife.db") -> "DatabaseManager":
        with cls._lock:
            if cls._instance is None:
                inst = super().__new__(cls)
                inst._db_path = db_path
                inst._conn = None
                inst._conn_lock = threading.Lock()
                cls._instance = inst
        return cls._instance

    @classmethod
    def get_instance(cls, db_path: str = "seniorlife.db") -> "DatabaseManager":
        return cls(db_path=db_path)

    @classmethod
    def reset_for_tests(cls, db_path: str = ":memory:") -> "DatabaseManager":
        """Reinicia la instància Singleton per aïllar proves unitàries/integració."""
        with cls._lock:
            if cls._instance is not None and cls._instance._conn is not None:
                cls._instance._conn.close()
            cls._instance = None
        return cls.get_instance(db_path=db_path)

    def get_connection(self) -> sqlite3.Connection:
        with self._conn_lock:
            if self._conn is None:
                self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
                self._conn.execute("PRAGMA foreign_keys = ON;")
            return self._conn


class DataLegacyAdapter(IDataLegacyAdapter):
    """Patró Adapter (T3b): adapta dates estàndard ISO/datetime al format legacy d'Alejandra."""

    def iso_a_legacy(self, iso_str: str, zona_horaria: str = "CET") -> DataLegacy:
        clean = iso_str.strip().split("T")[0]
        parts = clean.split("-")
        if len(parts) != 3:
            raise ValueError(f"Format ISO invàlid: '{iso_str}'. S'esperava YYYY-MM-DD.")
        any_i, mes_i, dia_i = int(parts[0]), int(parts[1]), int(parts[2])
        return DataLegacy(dia=dia_i, mes=MesLegacy.from_int(mes_i), any=any_i, zona_horaria=zona_horaria)

    def dt_a_legacy(self, dt: datetime, zona_horaria: str = "CET") -> DataLegacy:
        return DataLegacy(
            dia=dt.day,
            mes=MesLegacy.from_int(dt.month),
            any=dt.year,
            zona_horaria=zona_horaria,
        )

    def legacy_a_iso(self, data_legacy: DataLegacy) -> str:
        return f"{data_legacy.any:04d}-{data_legacy.mes.to_int():02d}-{data_legacy.dia:02d}"


class AlertaFactory(IAlertaFactory):
    """Patró Factory Method (T3b): encapsula la creació dels tres tipus d'Alerta de P9."""

    def crear_alerta(
        self,
        tipus: str,
        id_alerta: str,
        nivell_risc: NivellRisc,
        telefon_contacte: str,
        **kwargs: Any,
    ) -> Alerta:
        tipus_norm = tipus.strip().lower()
        if tipus_norm == "urgencia":
            return AlertaUrgencia(
                id_alerta=id_alerta,
                nivell_risc=NivellRisc.ALT,  # Invariant P9: urgències sempre nivell ALT
                telefon_contacte=telefon_contacte,
                necessita_ambulancia=bool(kwargs.get("necessita_ambulancia", True)),
                codi_historia_clinica=str(kwargs.get("codi_historia_clinica", "")),
            )
        if tipus_norm == "medic":
            clau = kwargs.get("clau_acces_temporal") or f"CLAU-24H-{secrets.token_hex(3).upper()}"
            return AlertaPersonalMedic(
                id_alerta=id_alerta,
                nivell_risc=nivell_risc,
                telefon_contacte=telefon_contacte,
                clau_acces_temporal=clau,
                validesa_hores=int(kwargs.get("validesa_hores", 24)),
                missatge_descriptiu=str(kwargs.get("missatge_descriptiu", "")),
            )
        if tipus_norm == "cuidador":
            return AlertaCuidador(
                id_alerta=id_alerta,
                nivell_risc=nivell_risc,
                telefon_contacte=telefon_contacte,
                missatge_instruccions=str(kwargs.get("missatge_instruccions", "")),
            )
        raise ValueError(f"Tipus d'alerta desconegut: '{tipus}'.")


class MonitorConstantsVitals:
    """Patró Observer — Subject (T3b): avalua mesures contra llindars i notifica observadors."""

    def __init__(self, factory: IAlertaFactory) -> None:
        self._factory = factory
        self._observers: List[IObserverAlerta] = []

    def attach(self, observer: IObserverAlerta) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: IObserverAlerta) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def _notify(self, alerta: Alerta, mesura: Mesura, llindar: Llindar) -> None:
        for obs in self._observers:
            obs.update(alerta, mesura, llindar)

    def avaluar_mesura(
        self,
        mesura: Mesura,
        llindar: Llindar,
        codi_historia_clinica: str,
        telefon_medic: str,
        telefon_cuidador: str,
        telefon_urgencies: str = "112",
    ) -> List[Alerta]:
        """Avalua una lectura IoT i genera les alertes corresponents si supera el llindar."""
        if not llindar.esta_fora_de_llindar(mesura.valors):
            return []

        val_principal = mesura.valors[0]
        desviacio_baixa = max(0.0, llindar.nivell_minim - val_principal)
        desviacio_alta = max(0.0, val_principal - llindar.nivell_maxim)
        desviacio = max(desviacio_baixa, desviacio_alta)
        rang = max(1.0, llindar.nivell_maxim - llindar.nivell_minim)
        es_critica = (desviacio / rang) >= 0.25 or (
            mesura.constant.nom.lower().startswith("satur") and val_principal <= 89.0
        )

        risc = NivellRisc.ALT if es_critica else NivellRisc.MITJA
        ts_code = secrets.token_hex(2).upper()
        alertes_creades: List[Alerta] = []

        # 1. Alerta al Personal Mèdic (amb clau d'accés temporal 24h)
        alerta_med = self._factory.crear_alerta(
            "medic",
            id_alerta=f"AL-MED-{ts_code}",
            nivell_risc=risc,
            telefon_contacte=telefon_medic,
            missatge_descriptiu=(
                f"{mesura.constant.nom} fora de llindar ({val_principal} {mesura.unitats}; "
                f"rang {llindar.nivell_minim}-{llindar.nivell_maxim} {llindar.unitats})."
            ),
        )
        alertes_creades.append(alerta_med)
        self._notify(alerta_med, mesura, llindar)

        # 2. Alerta al Cuidador designat (amb instruccions clares)
        alerta_cui = self._factory.crear_alerta(
            "cuidador",
            id_alerta=f"AL-CUI-{ts_code}",
            nivell_risc=risc,
            telefon_contacte=telefon_cuidador,
            missatge_instruccions=(
                f"Contacteu amb el vostre familiar per verificar el seu estat: "
                f"{mesura.constant.nom} = {val_principal} {mesura.unitats}."
            ),
        )
        alertes_creades.append(alerta_cui)
        self._notify(alerta_cui, mesura, llindar)

        # 3. Si és crítica, alerta directa als Serveis d'Urgència (nivell ALT + HC)
        if es_critica:
            alerta_urg = self._factory.crear_alerta(
                "urgencia",
                id_alerta=f"AL-URG-{ts_code}",
                nivell_risc=NivellRisc.ALT,
                telefon_contacte=telefon_urgencies,
                necessita_ambulancia=True,
                codi_historia_clinica=codi_historia_clinica,
            )
            alertes_creades.append(alerta_urg)
            self._notify(alerta_urg, mesura, llindar)

        return alertes_creades


class DespatxadorAlertesObserver(IObserverAlerta):
    """Observador concret que persisteix les alertes i en deixa traça a l'auditoria."""

    def __init__(
        self,
        repo: IRepositoriSeniorLife,
        id_usuari: str,
        adapter: IDataLegacyAdapter,
    ) -> None:
        self._repo = repo
        self._id_usuari = id_usuari
        self._adapter = adapter

    def update(self, alerta: Alerta, mesura: Mesura, llindar: Llindar) -> None:
        self._repo.desar_alerta(self._id_usuari, alerta, mesura.constant.nom)
        self._repo.registrar_auditoria(
            self._id_usuari,
            actor="Sistema Alertes IoT",
            accio=f"Alerta {alerta.id_alerta} ({alerta.nivell_risc.value}) per {mesura.constant.nom}",
            data_legacy=mesura.data,
        )


class ValidadorRGPD(IValidadorRGPD):
    """Servei de verificació d'RGPD de nivell alt basat en l'estat de l'usuari."""

    def __init__(self, get_user_fn: Callable[[str], Dict[str, Any]]) -> None:
        self._get_user_fn = get_user_fn

    def verificar_consentiment(self, id_usuari: str, funcionalitat: Optional[str] = None) -> bool:
        user = self._get_user_fn(id_usuari)
        if not user or not user.get("consentiment_rgpd"):
            return False
        if funcionalitat is None:
            return True
        return bool(user.get("permisos", {}).get(funcionalitat, False))

    def exigir_permis(self, id_usuari: str, funcionalitat: Optional[str] = None) -> None:
        user = self._get_user_fn(id_usuari)
        if not user or not user.get("consentiment_rgpd"):
            raise PermissionError("Accés denegat: manca consentiment explícit RGPD de l'usuari.")
        if funcionalitat and not user.get("permisos", {}).get(funcionalitat, False):
            raise PermissionError(f"Funcionalitat '{funcionalitat}' pausada temporalment per l'usuari.")
