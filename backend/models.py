"""Models del domini de SeniorLife (Preguntes 8 i 9).

Inclou totes les classes, tipus de dades, enumeracions i restriccions d'integritat
textuals modelades als diagrames de classes UML de P8 (domini social i sanitari)
i P9 (constants vitals, dispositius IoT, llindars i alertes).
"""

from __future__ import annotations

import calendar
import re
from abc import ABC
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class MesLegacy(str, Enum):
    """Mesos representats amb exactament les tres primeres lletres en anglès (P8)."""

    JAN = "Jan"
    FEB = "Feb"
    MAR = "Mar"
    APR = "Apr"
    MAY = "May"
    JUN = "Jun"
    JUL = "Jul"
    AUG = "Aug"
    SEP = "Sep"
    OCT = "Oct"
    NOV = "Nov"
    DEC = "Dec"

    @classmethod
    def from_int(cls, month: int) -> "MesLegacy":
        if not 1 <= month <= 12:
            raise ValueError(f"Mes invàlid: {month}. Ha d'estar entre 1 i 12.")
        return list(cls)[month - 1]

    def to_int(self) -> int:
        return list(MesLegacy).index(self) + 1


class ModalitatVisita(str, Enum):
    """Modalitats possibles d'una visita sanitària (P8)."""

    PRESENCIAL = "presencial"
    VIRTUAL = "virtual"


class NivellRisc(str, Enum):
    """Nivells de risc possibles d'una alerta clínica (P9)."""

    ALT = "alt"
    MITJA = "mitja"
    BAIX = "baix"


@dataclass(frozen=True)
class DataLegacy:
    """Tipus de dada Data compatible amb aplicacions legacy (P8).

    Format: dia (int), mes (Jan..Dec), any (int) i indicatiu de zona horària.
    """

    dia: int
    mes: MesLegacy
    any: int
    zona_horaria: str = "CET"

    def __post_init__(self) -> None:
        if not isinstance(self.dia, int) or not isinstance(self.any, int):
            raise ValueError("El dia i l'any han de ser nombres sencers.")
        if self.any < 1900 or self.any > 2100:
            raise ValueError(f"Any fora de rang raonable: {self.any}")
        if not self.zona_horaria or not self.zona_horaria.strip():
            raise ValueError("La zona horària és obligatòria.")
        max_dia = calendar.monthrange(self.any, self.mes.to_int())[1]
        if not 1 <= self.dia <= max_dia:
            raise ValueError(f"Dia {self.dia} invàlid per al mes {self.mes.value} de {self.any}.")

    def format_text(self) -> str:
        return f"{self.dia:02d}-{self.mes.value}-{self.any} ({self.zona_horaria})"

    def to_tuple(self) -> tuple:
        return (self.any, self.mes.to_int(), self.dia)

    def __lt__(self, other: "DataLegacy") -> bool:
        return self.to_tuple() < other.to_tuple()

    def __le__(self, other: "DataLegacy") -> bool:
        return self.to_tuple() <= other.to_tuple()


@dataclass
class HospitalClinica:
    """Hospital o clínica de referència del personal sanitari (P8)."""

    nom: str

    def __post_init__(self) -> None:
        if not self.nom or not self.nom.strip():
            raise ValueError("El nom de l'hospital o clínica és obligatori.")


@dataclass
class Persona(ABC):
    """Classe abstracta base per a les persones d'una xarxa social (P8)."""

    dni: str
    nom: str
    telefons: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.dni or not self.dni.strip():
            raise ValueError("El DNI de la persona és obligatori.")
        if not self.nom or not self.nom.strip():
            raise ValueError("El nom de la persona és obligatori.")


@dataclass
class Familiar(Persona):
    """Membre familiar vinculat a la xarxa social de l'usuari (P8)."""

    grau_parentiu: str = ""
    genere: str = ""
    direccio: str = ""
    data_naixement: Optional[DataLegacy] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.grau_parentiu.strip():
            raise ValueError("El grau de parentiu és obligatori per a un familiar.")
        if self.data_naixement is None:
            raise ValueError("La data de naixement és obligatòria per a un familiar.")


@dataclass
class Amic(Persona):
    """Amistat de l'usuari amb interessos compartits per combatre la soledat (P8)."""

    direccio: str = ""
    genere: str = ""
    data_naixement: Optional[DataLegacy] = None
    hobbys: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.data_naixement is None:
            raise ValueError("La data de naixement és obligatòria per a un amic.")


@dataclass
class PersonalSanitari(Persona, ABC):
    """Personal sanitari abstracte: exigeix almenys un telèfon de contacte obligatori (P8)."""

    hospital: Optional[HospitalClinica] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.telefons or not any(t.strip() for t in self.telefons):
            raise ValueError("El personal sanitari ha de tenir almenys un telèfon de contacte obligatòriament.")
        if self.hospital is None:
            raise ValueError("El personal sanitari ha de tenir un hospital o clínica de referència.")


@dataclass
class PersonalMedic(PersonalSanitari):
    """Metge col·legiat amb especialitat opcional (P8)."""

    num_collegiat: str = ""
    especialitat: Optional[str] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.num_collegiat or not self.num_collegiat.strip():
            raise ValueError("El número de col·legiat és obligatori per al personal mèdic.")


@dataclass
class PersonalInfermeria(PersonalSanitari):
    """Personal d'infermeria amb indicador d'assistència a domicili (P8)."""

    assistencia_domicili: bool = False


@dataclass
class XarxaSocial:
    """Xarxa social de l'usuari; manté emmagatzemat /numPersones sincronitzat (P8)."""

    num_identificacio: int
    titol: str
    data_creacio: DataLegacy
    persones: List[Persona] = field(default_factory=list)
    num_persones: int = 0

    def __post_init__(self) -> None:
        if self.num_identificacio <= 0:
            raise ValueError("El número d'identificació de la xarxa social ha de ser positiu.")
        if not self.titol or not self.titol.strip():
            raise ValueError("El títol de la xarxa social és obligatori.")
        self.recalcular_num_persones()

    def afegir_persona(self, persona: Persona) -> None:
        if all(p.dni != persona.dni for p in self.persones):
            self.persones.append(persona)
        self.recalcular_num_persones()

    def eliminar_persona(self, dni: str) -> None:
        if len(self.persones) <= 1:
            raise ValueError("Una xarxa social ha de contenir com a mínim una persona (1..*).")
        self.persones = [p for p in self.persones if p.dni != dni]
        self.recalcular_num_persones()

    def recalcular_num_persones(self) -> int:
        self.num_persones = len(self.persones)
        return self.num_persones


@dataclass
class Usuari:
    """Usuari principal de SeniorLife (>70 anys), amb id alfanumèric, RGPD i xarxes socials (P8+P9)."""

    id_usuari: str
    nom: str
    data_registre: DataLegacy
    codi_historia_clinica: str
    consentiment_rgpd: bool = False
    perfil_medic_estat: str = "No iniciat"
    xarxes_socials: List[XarxaSocial] = field(default_factory=list)
    permisos_actius: Dict[str, bool] = field(
        default_factory=lambda: {"activitat": True, "son": True, "constants": True}
    )

    _ALPHANUM_RE = re.compile(r"^[A-Za-z0-9]+$")

    def __post_init__(self) -> None:
        if not self.id_usuari or not self._ALPHANUM_RE.match(self.id_usuari):
            raise ValueError("L'identificador d'usuari ha d'estar compost únicament per lletres i dígits.")
        if not self.nom or not self.nom.strip():
            raise ValueError("El nom de l'usuari és obligatori.")
        if not self.codi_historia_clinica or not self.codi_historia_clinica.strip():
            raise ValueError("El codi d'història clínica és obligatori.")

    def total_persones_xarxes(self) -> int:
        """Suma els comptadors emmagatzemats de les seves xarxes sense duplicar el càlcul."""
        return sum(x.num_persones for x in self.xarxes_socials)


@dataclass
class Visita:
    """Classe reificada per a visites sanitàries (permet múltiples visites per parella Usuari-Sanitari)."""

    usuari: Usuari
    personal_sanitari: PersonalSanitari
    data_visita: DataLegacy
    tipus_visita: str
    modalitat: ModalitatVisita
    prescripcio_medicaments: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.tipus_visita or not self.tipus_visita.strip():
            raise ValueError("El tipus de visita és obligatori.")
        if self.data_visita < self.usuari.data_registre:
            raise ValueError("La data de la visita no pot ser anterior a la data de registre de l'usuari.")


@dataclass(frozen=True)
class ConstantVital:
    """Constant vital identificada per nom únic (P9)."""

    nom: str

    def __post_init__(self) -> None:
        if not self.nom or not self.nom.strip():
            raise ValueError("El nom de la constant vital és obligatori.")


@dataclass
class Llindar:
    """Llindar mínim i màxim configurable per a una constant vital i usuari (P9)."""

    nom: str
    constant_vital: ConstantVital
    nivell_minim: float
    nivell_maxim: float
    unitats: str

    def __post_init__(self) -> None:
        if not self.nom or not self.nom.strip():
            raise ValueError("El nom del llindar és obligatori.")
        if self.nivell_minim >= self.nivell_maxim:
            raise ValueError("El nivell mínim del llindar ha de ser estrictament inferior al nivell màxim.")
        if not self.unitats or not self.unitats.strip():
            raise ValueError("Les unitats del llindar són obligatòries.")

    def esta_fora_de_llindar(self, valors: List[float]) -> bool:
        return any(v < self.nivell_minim or v > self.nivell_maxim for v in valors)


@dataclass
class DispositiuIoT:
    """Dispositiu wearable IoT que monitoritza 1..* constants vitals (P9)."""

    num_serie: str
    nom: str
    potencia: float
    frequencia_mostreig: float
    constants_monitoritzades: List[ConstantVital] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.num_serie or not self.num_serie.strip():
            raise ValueError("El número de sèrie del dispositiu IoT és obligatori.")
        if self.potencia <= 0 or self.frequencia_mostreig <= 0:
            raise ValueError("La potència i la freqüència de mostreig han de ser positives.")
        if not self.constants_monitoritzades:
            raise ValueError("Un dispositiu IoT ha de monitoritzar almenys una constant vital (1..*).")

    def monitoritza(self, constant: ConstantVital) -> bool:
        return any(c.nom.lower() == constant.nom.lower() for c in self.constants_monitoritzades)


@dataclass
class Mesura:
    """Lectura presa per un dispositiu IoT amb un o diversos valors (P9)."""

    dispositiu: DispositiuIoT
    constant: ConstantVital
    data: DataLegacy
    hora: str
    valors: List[float]
    unitats: str

    def __post_init__(self) -> None:
        if not self.valors:
            raise ValueError("Una mesura ha de contenir almenys un valor (1..*).")
        if not self.hora or not self.hora.strip():
            raise ValueError("L'hora de la mesura és obligatòria.")
        if not self.unitats or not self.unitats.strip():
            raise ValueError("Les unitats de la mesura són obligatòries.")
        if not self.dispositiu.monitoritza(self.constant):
            raise ValueError(
                f"El dispositiu {self.dispositiu.num_serie} no té configurada la constant '{self.constant.nom}'."
            )


@dataclass
class Alerta(ABC):
    """Classe abstracta base per a les alertes generades fora de llindar (P9)."""

    id_alerta: str
    nivell_risc: NivellRisc
    telefon_contacte: str

    def __post_init__(self) -> None:
        if not self.id_alerta or not self.id_alerta.strip():
            raise ValueError("L'identificador de l'alerta és obligatori.")
        if not self.telefon_contacte or not self.telefon_contacte.strip():
            raise ValueError("El telèfon de contacte de l'alerta és obligatori.")


@dataclass
class AlertaUrgencia(Alerta):
    """Alerta a Serveis d'Urgència: sempre té nivell de risc ALT (P9)."""

    necessita_ambulancia: bool = True
    codi_historia_clinica: str = ""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.nivell_risc != NivellRisc.ALT:
            raise ValueError("Una alerta als serveis d'urgència sempre ha de ser de nivell de risc ALT.")
        if not self.codi_historia_clinica or not self.codi_historia_clinica.strip():
            raise ValueError("Cal indicar el codi de la història clínica per als serveis d'urgència.")


@dataclass
class AlertaPersonalMedic(Alerta):
    """Alerta al Personal Mèdic amb clau temporal vàlida exactament 24 hores (P9)."""

    clau_acces_temporal: str = ""
    validesa_hores: int = 24
    missatge_descriptiu: str = ""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.validesa_hores != 24:
            raise ValueError("La clau d'accés temporal per al personal mèdic ha de tenir una validesa de 24 hores.")
        if not self.clau_acces_temporal or not self.clau_acces_temporal.strip():
            raise ValueError("La clau d'accés temporal és obligatòria.")
        if not self.missatge_descriptiu or not self.missatge_descriptiu.strip():
            raise ValueError("El missatge descriptiu de l'alerta mèdica és obligatori.")


@dataclass
class AlertaCuidador(Alerta):
    """Alerta enviada al cuidador designat amb missatge d'instruccions (P9)."""

    missatge_instruccions: str = ""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.missatge_instruccions or not self.missatge_instruccions.strip():
            raise ValueError("El missatge d'instruccions per al cuidador és obligatori.")
