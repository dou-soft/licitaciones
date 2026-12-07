import os, json, time, smtplib, requests
from datetime import datetime
from email.message import EmailMessage
from html import escape

TICKET = os.environ["MP_TICKET"]
BASE = "https://api.mercadopublico.cl/servicios/v1/publico/licitaciones.json"
PALABRAS = ["servicio técnico", "asistencia técnica", "soporte técnico", "mantención", "mantencion", "mantenimiento", "mantención preventiva", "mantención correctiva", "reparación", "reparacion", "diagnóstico", "diagnostico", "revisión técnica", "instalación", "instalacion", "puesta en marcha", "calibración", "calibracion", "certificación", "repuestos", "insumos", "accesorios", "reposición", "suministro", "adquisición", "adquisicion", "equipamiento", "importación", "importado", "laboratorio", "instrumental", "equipos de laboratorio", "asesoría", "asesoria", "consultoría", "consultoria", "capacitación", "capacitacion", "inteligencia artificial", "XRF", "RXF"]  # [] = todas
ARCHIVO = "docs/data/licitaciones.json"
URL_DETALLE = "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion="


def get(params, intentos=5):
    params["ticket"] = TICKET
    for i in range(intentos):
        r = requests.get(BASE, params=params, timeout=30)
        if r.ok:
            data = r.json()
            if "Listado" in data:
                return data
        time.sleep(3 * (i + 1))
    return {"Listado": []}


def cargar_anteriores():
    """Códigos ya vistos en ejecuciones anteriores."""
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            return {l["CodigoExterno"] for l in json.load(f)["licitaciones"]}
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return None  # primera ejecución


def enviar_correo(nuevas):
    filas = "".join(
        f'<li><a href="{URL_DETALLE}{l["CodigoExterno"]}">{escape(l["Nombre"])}</a>'
        f'<br><small>{l["CodigoExterno"]}</small></li>'
        for l in nuevas
    )
    html = f"<h2>{len(nuevas)} licitaciones nuevas</h2><ul>{filas}</ul>"

    msg = EmailMessage()
    msg["Subject"] = f"🔔 {len(nuevas)} licitaciones nuevas - Mercado Público"
    msg["From"] = os.environ["SMTP_USER"]
    msg["To"] = os.environ["MAIL_TO"]
    msg.set_content(f"{len(nuevas)} licitaciones nuevas. Abre este correo en HTML para ver los enlaces.")
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        s.send_message(msg)


def main():
    listado = get({"estado": "activas"}).get("Listado", [])

    if PALABRAS:
        listado = [l for l in listado
                   if any(p.lower() in l["Nombre"].lower() for p in PALABRAS)]

    anteriores = cargar_anteriores()

    resultado = {
        "actualizado": datetime.utcnow().isoformat() + "Z",
        "total": len(listado),
        "licitaciones": listado,
    }
    os.makedirs("docs/data", exist_ok=True)
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    # En la primera ejecución no se envía nada (todo sería "nuevo")
    if anteriores is None:
        print("Primera ejecución: sin correo.")
        return

    nuevas = [l for l in listado if l["CodigoExterno"] not in anteriores]
    print(f"{len(nuevas)} nuevas")
    if nuevas:
        enviar_correo(nuevas)


if __name__ == "__main__":
    main()
