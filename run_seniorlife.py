"""Punt d'entrada de l'aplicació web i API REST de SeniorLife (CarePulse Data Systems).

Executar amb:
    python run_seniorlife.py [--port 8095] [--db seniorlife.db]
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict
from urllib.parse import urlparse

from backend.controllers import SeniorLifeController
from backend.database import RepositoriSQLite
from backend.patterns import DatabaseManager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")


def make_handler(controller: SeniorLifeController):
    class SeniorLifeHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            body = self.rfile.read(length).decode("utf-8")
            return json.loads(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/overview":
                self._send_json(controller.obtenir_estat_complet())
                return
            if parsed.path == "/api/family/view":
                self._send_json(controller.consultar_com_a_familiar())
                return
            if parsed.path == "/api/analytics":
                self._send_json(controller.obtenir_analitiques_cfo())
                return
            if parsed.path == "/":
                self.path = "/index.html"
            else:
                self.path = posixpath.normpath(parsed.path)
            super().do_GET()

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                data = self._read_json()
                if parsed.path == "/api/medication/take":
                    res = controller.marcar_medicacio(int(data["id_med"]), bool(data["presa"]))
                    self._send_json(res)
                elif parsed.path == "/api/medication/edit":
                    res = controller.editar_medicacio(int(data["id_med"]), str(data["dosi"]), str(data["hora"]))
                    self._send_json(res)
                elif parsed.path == "/api/privacy/toggle":
                    res = controller.canviar_privacitat(str(data["modul"]), bool(data["actiu"]))
                    self._send_json(res)
                elif parsed.path == "/api/groups/join":
                    res = controller.gestionar_grup(int(data["id_grup"]), bool(data["unit"]))
                    self._send_json(res)
                elif parsed.path == "/api/messages":
                    res = controller.enviar_missatge(
                        destinatari=str(data["destinatari"]),
                        autor=str(data["autor"]),
                        tipus=str(data.get("tipus", "text")),
                        contingut=str(data["contingut"]),
                    )
                    self._send_json(res)
                elif parsed.path == "/api/network/add-person":
                    res = controller.afegir_persona_xarxa(
                        dni=str(data["dni"]),
                        nom=str(data["nom"]),
                        rol=str(data["rol"]),
                        telefon=str(data.get("telefon", "")),
                        extra=str(data.get("extra", "")),
                        data_naix_iso=str(data.get("data_naix_iso", "1980-05-15")),
                        hospital_nom=str(data.get("hospital_nom", "Hospital Clínic de Barcelona")),
                    )
                    self._send_json(res)
                elif parsed.path == "/api/medical/register":
                    res = controller.completar_registre_medic(
                        consentiment=bool(data["consentiment"]),
                        malalties=str(data.get("malalties", "")),
                        estat=str(data.get("estat", "Actiu")),
                        cita_videoconf=data.get("cita_videoconf"),
                    )
                    self._send_json(res)
                elif parsed.path == "/api/visits":
                    res = controller.registrar_visita_medica(
                        nom_sanitari=str(data["nom_sanitari"]),
                        rol_sanitari=str(data.get("rol_sanitari", "PersonalMedic")),
                        hospital=str(data.get("hospital", "Hospital Clínic de Barcelona")),
                        data_iso=str(data["data_iso"]),
                        tipus_visita=str(data["tipus_visita"]),
                        modalitat=str(data["modalitat"]),
                        prescripcio=str(data.get("prescripcio", "")),
                    )
                    self._send_json(res)
                elif parsed.path == "/api/thresholds":
                    res = controller.actualitzar_llindar(
                        constant_nom=str(data["constant_nom"]),
                        minim=float(data["minim"]),
                        maxim=float(data["maxim"]),
                    )
                    self._send_json(res)
                elif parsed.path == "/api/iot/measure":
                    res = controller.registrar_mesura_iot(
                        constant_nom=str(data["constant_nom"]),
                        valor=float(data["valor"]),
                    )
                    self._send_json(res)
                else:
                    self._send_json({"error": "Ruta API no trobada"}, status=404)
            except (ValueError, KeyError, PermissionError) as exc:
                self._send_json({"error": str(exc)}, status=400)

    return SeniorLifeHandler


def create_server(host: str = "127.0.0.1", port: int = 8095, db_path: str = os.path.join(BASE_DIR, "seniorlife.db")) -> ThreadingHTTPServer:
    db = DatabaseManager.get_instance(db_path=db_path)
    repo = RepositoriSQLite(db)
    controller = SeniorLifeController(repo)
    return ThreadingHTTPServer((host, port), make_handler(controller))


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor web i API de SeniorLife (CarePulse Data Systems)")
    parser.add_argument("--port", type=int, default=8095)
    parser.add_argument("--db", type=str, default=os.path.join(BASE_DIR, "seniorlife.db"))
    args = parser.parse_args()

    server = None
    bound_port = args.port
    last_err: OSError | None = None
    for candidate in range(args.port, args.port + 16):
        try:
            server = create_server(port=candidate, db_path=args.db)
            bound_port = candidate
            break
        except OSError as exc:
            last_err = exc
    if server is None:
        raise last_err if last_err else RuntimeError("No s'ha pogut obrir cap port lliure.")

    if bound_port != args.port:
        print(f"Avis: port {args.port} ocupat, usant port alternatiu {bound_port}.", flush=True)
    print(f"SeniorLife en marxa a http://127.0.0.1:{bound_port} (Prem Ctrl+C per aturar)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAturant servidor SeniorLife...", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
