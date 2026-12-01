"""Boletim de urna: relatório anonimizado das ações do sistema."""
import csv
import hashlib
import io
import time

from . import draw, participants, storage
from .dispatch import AUDIT_FILE, LOG_FILE, now
from .whatsapp.client import FAILED  # noqa: F401  (status compartilhados)

STATUS_LABEL = {
    "sent": "ENVIADA", "uncertain": "INCERTA (envio não confirmado pelo sistema)",
    "failed": "FALHOU", "no_whatsapp": "NÚMERO SEM WHATSAPP",
    "login_required": "SESSÃO PERDIDA", "blocked": "BLOQUEIO DETECTADO",
}
LINE = "-" * 78
DOUBLE = "=" * 78


def br(value):
    d, _, t = (value or "").partition(" ")
    parts = d.split("-")
    return "{}/{}/{} {}".format(parts[2], parts[1], parts[0], t).strip() if len(parts) == 3 else value or ""


def collect():
    """Lista cronológica de registros: dict(at, kind, who, phone, status, text)."""
    people = {p["name"]: p["phone"] for p in participants.load()}
    rows = []
    for e in storage.read_json(LOG_FILE, []):
        phone = e.get("phone") or (participants.mask_phone(people[e["participant"]]) if e.get("participant") in people else "—")
        if e.get("status") != "sent" or "deleted" not in e:
            exclusao = ""
        elif e.get("kept"):
            exclusao = "MANTIDA no WhatsApp do operador (destinatário é o próprio operador; não apagada de propósito)"
        elif e["deleted"]:
            exclusao = "APAGADA do WhatsApp do remetente (apagar para mim) em " + br(e.get("deleted_at", ""))
        elif e["deleted"] is False:
            exclusao = "ATENÇÃO: NÃO APAGADA — " + (e.get("delete_reason") or "motivo não informado")
        else:
            exclusao = "exclusão não realizada (" + (e.get("delete_reason") or "desativada") + ")"
        rows.append({"at": e.get("at", ""), "kind": "ENVIO", "who": e.get("participant", ""), "phone": phone,
                     "status": STATUS_LABEL.get(e.get("status"), str(e.get("status", "")).upper()),
                     "text": e.get("reason", ""), "delete": exclusao})
    for e in storage.read_json(AUDIT_FILE, []):
        rows.append({"at": e.get("at", ""), "kind": "EVENTO", "who": "", "phone": "", "status": "", "delete": "",
                     "text": e.get("action", "") + (" — " + e["detail"] if e.get("detail") else "")})
    rows.sort(key=lambda r: r["at"])
    return rows


def snapshot():
    rows = collect()
    drawn = draw.load()
    sends = [r for r in rows if r["kind"] == "ENVIO"]
    count = lambda label: sum(1 for r in sends if r["status"].startswith(label))
    return {
        "emitted": br(now()), "tz": time.strftime("%Z (UTC%z)"),
        "people": len(participants.load()),
        "draw_at": br(drawn["generated_at"]) if drawn else "não realizado",
        "draw_name": draw.name_of(drawn) or "—",
        "rows": rows,
        "summary": [("Tentativas registradas", len(sends)), ("Enviadas com sucesso", count("ENVIADA")),
                    ("Incertas (não confirmadas)", count("INCERTA")), ("Falhas", count("FALHOU")),
                    ("Números sem WhatsApp", count("NÚMERO SEM")),
                    ("Mensagens apagadas após envio", sum(1 for r in sends if r["delete"].startswith("APAGADA"))),
                    ("Mensagens NÃO apagadas", sum(1 for r in sends if r["delete"].startswith("ATENÇÃO"))),
                    ("Mantidas (destinatário = operador)", sum(1 for r in sends if r["delete"].startswith("MANTIDA")))],
    }


def _body(snap):
    out = [DOUBLE, "BOLETIM DE URNA — AMIGO SECRETO".center(78), DOUBLE,
           "Emitido em ......................: " + snap["emitted"],
           "Fuso horário ....................: " + snap["tz"],
           "Participantes cadastrados .......: {}".format(snap["people"]),
           "Nome do sorteio .................: " + snap["draw_name"],
           "Sorteio realizado em ............: " + snap["draw_at"],
           "Sigilo ..........................: este boletim NÃO informa quem tirou quem", "",
           LINE, "RESUMO DOS ENVIOS", LINE]
    out += ["{} {}: {}".format(label, "." * (32 - len(label)), n) for label, n in snap["summary"]]
    out += ["", LINE, "REGISTRO CRONOLÓGICO", LINE]
    if not snap["rows"]:
        out.append("(nenhum registro)")
    for r in snap["rows"]:
        if r["kind"] == "ENVIO":
            out.append("[{}] ENVIO  Mensagem para {} | número {} | {}".format(br(r["at"]), r["who"], r["phone"], r["status"]))
            if r["text"]:
                out.append("{}Obs.: {}".format(" " * 24, r["text"]))
            if r["delete"]:
                out.append("{}Exclusão: {}".format(" " * 24, r["delete"]))
        else:
            out.append("[{}] EVENTO {}".format(br(r["at"]), r["text"]))
    return "\n".join(out) + "\n"


def _digest(snap):
    return hashlib.sha256(_body(snap).encode("utf-8")).hexdigest()


def build_text(snap=None):
    snap = snap or snapshot()
    return _body(snap) + "\n" + LINE + "\nHASH SHA-256 (do conteúdo acima):\n" + _digest(snap) + "\n" + DOUBLE + "\n"


def build_pdf():
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    snap = snapshot()

    def safe(text):  # fontes padrão do PDF não têm emoji: troca o que não cabe em Latin-1
        return escape((text or "").encode("cp1252", "replace").decode("cp1252"))

    base = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=base["BodyText"], fontSize=8, leading=10)
    h1 = ParagraphStyle("h1", parent=base["Title"], fontSize=18, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=4)
    mono = ParagraphStyle("mono", parent=small, fontName="Courier", fontSize=7.5, leading=9)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm, title="Boletim de Urna - Amigo Secreto")
    ink, line = colors.HexColor("#1c1917"), colors.HexColor("#d6d3d1")
    story = [Paragraph("BOLETIM DE URNA — AMIGO SECRETO", h1),
             Paragraph("Sorteio: <b>{}</b> · realizado em {}".format(safe(snap["draw_name"]), snap["draw_at"]), small),
             Paragraph("Emitido em {} · Fuso {} · Participantes: {}".format(
                 snap["emitted"], safe(snap["tz"]), snap["people"]), small),
             Paragraph("Sigilo: este boletim <b>não</b> informa quem tirou quem. Números anonimizados.", small),
             Paragraph("Resumo dos envios", h2)]
    t = Table([[label, str(n)] for label, n in snap["summary"]], colWidths=[70 * mm, 20 * mm])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("LINEBELOW", (0, 0), (-1, -1), 0.3, line),
                           ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    story += [t, Paragraph("Registro cronológico", h2)]

    head = ["Data/hora", "Tipo", "Participante", "Número (anonimizado)", "Situação", "Detalhe"]
    data = [head]
    for r in snap["rows"]:
        data.append([Paragraph(br(r["at"]), small), Paragraph(r["kind"], small), Paragraph(safe(r["who"]), small),
                     Paragraph(safe(r["phone"]), small), Paragraph(safe(r["status"]), small),
                     Paragraph(safe(r["text"] + (" | Exclusão: " + r["delete"] if r["delete"] else "")), small)])
    if len(data) == 1:
        data.append(["(nenhum registro)", "", "", "", "", ""])
    tbl = Table(data, colWidths=[30 * mm, 16 * mm, 50 * mm, 38 * mm, 48 * mm, 80 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ink), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, 0), 8), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f4")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, line)]))
    story += [tbl, Spacer(1, 8 * mm), Paragraph("Hash SHA-256 do conteúdo (equivalente ao boletim .txt desta emissão)", h2),
              Paragraph(_digest(snap), mono)]

    def footer(canvas, d):
        canvas.saveState(); canvas.setFont("Helvetica", 8); canvas.setFillColor(colors.grey)
        canvas.drawString(14 * mm, 8 * mm, "Boletim de Urna — Amigo Secreto — emitido em " + snap["emitted"])
        canvas.drawRightString(landscape(A4)[0] - 14 * mm, 8 * mm, "Página {}".format(d.page)); canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def build_csv():
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["data_hora", "tipo", "participante", "numero_anonimizado", "situacao", "detalhe", "exclusao"])
    for r in collect():
        w.writerow([br(r["at"]), r["kind"], r["who"], r["phone"], r["status"], r["text"], r["delete"]])
    return "\ufeff" + buf.getvalue()  # BOM para abrir corretamente no Excel
