"""Contractes (interfícies formals) de la plataforma SeniorLife.

Defineix els contractes orientats a objectes mitjançant classes abstractes (`abc.ABC`)
per desacoblar les capes MVC, els patrons de disseny i la persistència.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from .models import Alerta, ConstantVital, DataLegacy, Llindar, Mesura, NivellRisc


class IDataLegacyAdapter(ABC):
    """Contracte del patró Adapter per a compatibilitat amb dates legacy (P8)."""

    @abstractmethod
    def iso_a_legacy(self, iso_str: str, zona_horaria: str = "CET") -> "DataLegacy":
        """Converteix una data ISO-8601 (YYYY-MM-DD...) al format legacy (dia, Mes3Lletres, any, zona)."""

    @abstractmethod
    def dt_a_legacy(self, dt: datetime, zona_horaria: str = "CET") -> "DataLegacy":
        """Converteix un objecte datetime al format DataLegacy."""

    @abstractmethod
    def legacy_a_iso(self, data_legacy: "DataLegacy") -> str:
        """Converteix una DataLegacy a cadena ISO YYYY-MM-DD."""


class IValidadorRGPD(ABC):
    """Contracte per a verificació d'autoritzacions i consentiment explícit RGPD nivell alt."""

    @abstractmethod
    def verificar_consentiment(self, id_usuari: str, funcionalitat: Optional[str] = None) -> bool:
        """Comprova si l'usuari té consentiment actiu i la funcionalitat habilitada."""

    @abstractmethod
    def exigir_permis(self, id_usuari: str, funcionalitat: Optional[str] = None) -> None:
        """Llança PermissionError si no existeix consentiment o està pausada la funcionalitat."""


class IAlertaFactory(ABC):
    """Contracte del patró Factory Method per a la creació tipada d'alertes (P9)."""

    @abstractmethod
    def crear_alerta(
        self,
        tipus: str,
        id_alerta: str,
        nivell_risc: "NivellRisc",
        telefon_contacte: str,
        **kwargs: Any,
    ) -> "Alerta":
        """Instancia el subtipus concret d'Alerta aplicant les seves restriccions d'integritat."""


class IObserverAlerta(ABC):
    """Contracte del patró Observer per rebre notificacions quan una mesura supera un llindar."""

    @abstractmethod
    def update(self, alerta: "Alerta", mesura: "Mesura", llindar: "Llindar") -> None:
        """Processa una nova alerta generada davant una lectura fora de llindar."""


class IRepositoriSeniorLife(ABC):
    """Contracte del repositori de persistència per desacoblar el controlador de SQLite."""

    @abstractmethod
    def obtenir_resum_usuari(self, id_usuari: str) -> Dict[str, Any]:
        """Retorna totes les dades principals de l'usuari, xarxa, medicació, wearables i alertes."""

    @abstractmethod
    def desar_mesura(self, num_serie: str, mesura: "Mesura") -> int:
        """Persisteix una lectura IoT i retorna el seu identificador."""

    @abstractmethod
    def desar_alerta(self, id_usuari: str, alerta: "Alerta", nom_constant: str) -> None:
        """Persisteix una alerta generada."""

    @abstractmethod
    def registrar_auditoria(self, id_usuari: str, actor: str, accio: str, data_legacy: "DataLegacy") -> None:
        """Enregistra un accés o canvi sensible per a transparència RGPD."""

    @abstractmethod
    def llistar_auditoria(self, id_usuari: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retorna l'historial d'accessos i accions auditades."""
