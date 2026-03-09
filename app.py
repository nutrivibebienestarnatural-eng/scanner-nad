#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema de Escaneo de Despachos - NAD Argentina
El despachante escanea la etiqueta con el celu.
Vos ves todo en tiempo real en el panel web.
"""

from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from datetime import datetime
import json, os, hashlib

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "nadargentina2024")

# Clave de acceso al panel (cambiala en Railway con variable de entorno ADMIN_PASSWORD)
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "nadamin")
# Despachantes habilitados (podés agregar más)
DESPACHANTES = os.environ.get("DESPACHANTES", "Despachante1,Despachante2").split(",")

# Base de datos simple en memoria + archivo JSON
DATA_FILE = "despachos.json"

def cargar_despachos():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return []
    return []

def guardar_despachos(despachos):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(despachos, f, ensure_ascii=False, indent=2)
    except:
        pass

# ─────────────────────────────────────────────
#  RUTAS DESPACHANTE (celular)
# ─────────────────────────────────────────────

@app.route("/")
def index():
    """Página principal para el despachante."""
    return render_template("scanner.html", despachantes=DESPACHANTES)

@app.route("/api/registrar", methods=["POST"])
def registrar_despacho():
    """El celular llama a esto cuando escanea un código."""
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "Sin datos"}), 400

    codigo   = str(data.get("codigo", "")).strip()
    nombre   = str(data.get("despachante", "")).strip()
    n_pedido = str(data.get("n_pedido", "")).strip()

    if not codigo or not nombre:
        return jsonify({"ok": False, "error": "Falta código o despachante"}), 400

    despachos = cargar_despachos()

    # Verificar si ya fue registrado
    ya_registrado = next((d for d in despachos if d["codigo"] == codigo), None)
    if ya_registrado:
        return jsonify({
            "ok": False,
            "duplicado": True,
            "error": f"⚠️ Este código ya fue registrado por {ya_registrado['despachante']} el {ya_registrado['fecha']} a las {ya_registrado['hora']}"
        }), 200

    nuevo = {
        "id":          len(despachos) + 1,
        "codigo":      codigo,
        "n_pedido":    n_pedido,
        "despachante": nombre,
        "fecha":       datetime.now().strftime("%d/%m/%Y"),
        "hora":        datetime.now().strftime("%H:%M:%S"),
        "timestamp":   datetime.now().isoformat(),
        "estado":      "🚚 Enviado"
    }
    despachos.append(nuevo)
    guardar_despachos(despachos)

    return jsonify({"ok": True, "mensaje": f"✅ Despacho registrado correctamente", "despacho": nuevo})

@app.route("/api/despachos")
def api_despachos():
    """El panel web llama a esto para actualizar en tiempo real."""
    # Verificar clave simple
    clave = request.args.get("clave", "")
    if hashlib.md5(clave.encode()).hexdigest() != hashlib.md5(ADMIN_PASSWORD.encode()).hexdigest():
        return jsonify({"ok": False, "error": "No autorizado"}), 403

    despachos   = cargar_despachos()
    desde       = request.args.get("desde", 0, type=int)
    nuevos      = despachos[desde:]
    return jsonify({
        "ok":      True,
        "total":   len(despachos),
        "nuevos":  nuevos,
        "desde":   desde
    })

@app.route("/api/exportar")
def exportar_json():
    """Descarga todos los despachos como JSON (para importar al Gestor V7)."""
    clave = request.args.get("clave", "")
    if hashlib.md5(clave.encode()).hexdigest() != hashlib.md5(ADMIN_PASSWORD.encode()).hexdigest():
        return jsonify({"ok": False, "error": "No autorizado"}), 403
    despachos = cargar_despachos()
    from flask import Response
    return Response(
        json.dumps(despachos, ensure_ascii=False, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=despachos.json"}
    )

# ─────────────────────────────────────────────
#  PANEL ADMIN (vos)
# ─────────────────────────────────────────────

@app.route("/panel")
def panel():
    """Panel de control — requiere contraseña."""
    return render_template("panel.html")

@app.route("/login", methods=["POST"])
def login():
    clave = request.form.get("clave", "")
    if clave == ADMIN_PASSWORD:
        session["admin"] = True
        return redirect(url_for("panel_auth"))
    return render_template("panel.html", error="Contraseña incorrecta")

@app.route("/panel/ver")
def panel_auth():
    if not session.get("admin"):
        return redirect(url_for("panel"))
    return render_template("panel_auth.html",
                           admin_password=ADMIN_PASSWORD,
                           despachantes=DESPACHANTES)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
