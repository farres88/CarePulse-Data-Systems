# SeniorLife — Plataforma Integral (Preguntes 1 a 11)

**Equip:** CarePulse Data Systems (David Carrillo, Aiman El Yahyaoui, Blai Bofill, Carlos Farres)  
**Assignatura:** Enginyeria del Programari · UAB 2026–2027  

## Què inclou l'aplicació (Tota la plataforma P1–P11)
- **4 Rols interactius complets (SQLite persistent + API REST):**
  1. **Tablet Gent Gran (>70 anys, WCAG AAA):** Portada accessible (`<10 s`), botons `A+ Lletra Gran`, `Alt Contrast` i lectura en veu alta; Videotrucada i Missatgeria (`CU-02`, `CU-03`); Xarxa Social amb comptador `/numPersones` (`P8`); Grups d'interès (`CU-04`, `CU-05`); Posologia i Recordatoris amb *Desfer* (`CU-06`, `CU-13`); 6 Constants Vitals incloent **ECG** (`CU-07`); Assistent de Registre Mèdic en 4 passos (`CU-01`) i Control de Privacitat RGPD *anti Gran Hermano* (`CU-08`).
  2. **App Familiar (`CU-09` + Herència `CU-01`):** Seguiment remot amb respecte instantani de mòduls pausats, registre automàtic d'auditoria, xat d'ànim i botó **Assistir Registre Mèdic (CU-01)** (reflectint la generalització d'actors `Familiar --|> Persona gran` de `P5`).
  3. **App Personal Sanitari (`CU-10`, `CU-11`, `P8`, `P9`):** Registre de visites reificades amb `DataLegacyAdapter`, edició de posologia, configuració de llindars i **Simulador IoT en directe** (`Observer` + `Factory Method` creant `AlertaUrgencia`, `AlertaPersonalMedic` 24h i `AlertaCuidador`).
  4. **Panell Direcció / CFO (`CU-14`):** Estadístiques en viu des de SQLite i model de sostenibilitat sense anuncis.

## Requisits i Estructura per Compartir
- Només cal **Python 3** (no requereix `pip install` ni llibreries externes).
- Fitxer llest per enviar al company: [`../SeniorLife_App_per_a_Carlos.zip`](../SeniorLife_App_per_a_Carlos.zip) i guia PDF [`../Manual_App_SeniorLife_per_a_Carlos.pdf`](../Manual_App_SeniorLife_per_a_Carlos.pdf).

## Com executar la Demo en Directe
```powershell
cd "seniorlife_app"
python run_seniorlife.py
```
*(Si `python` no funciona a Windows, executeu `py run_seniorlife.py`. També podeu indicar un port alternatiu amb `--port XXXX`, tot i que si `8095` estigués ocupat el servidor busca automàticament el següent port lliure.)*  
Tot seguit, obriu al navegador: **http://127.0.0.1:8095**

## Com executar tots els Tests (UTs i ITs)
```powershell
cd "seniorlife_app"
python -m unittest discover -s tests -v
```

## Com reiniciar les dades de prova abans de la demo
Atureu el servidor (`Ctrl + C`), esborreu el fitxer `seniorlife.db` dins de `seniorlife_app/` (si existeix) i torneu a executar `python run_seniorlife.py`: la base de dades es regenerarà automàticament amb les dades inicials de demostració.
