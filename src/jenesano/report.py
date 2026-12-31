"""PDF report builder (reportlab) – a one-stop summary for a decision maker."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TEXT = colors.HexColor("#0b0b0b")
MUTED = colors.HexColor("#52514e")
BLUE = colors.HexColor("#2a78d6")
GRID = colors.HexColor("#e4e3df")


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=20, textColor=TEXT, spaceAfter=4, alignment=0),
        "sub": ParagraphStyle("s", parent=ss["Normal"], fontSize=10, textColor=MUTED, spaceAfter=14),
        "h": ParagraphStyle("h", parent=ss["Heading2"], fontSize=13, textColor=BLUE, spaceBefore=10, spaceAfter=6),
        "p": ParagraphStyle("p", parent=ss["Normal"], fontSize=9.5, leading=13, textColor=TEXT),
        "small": ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, leading=10, textColor=MUTED),
    }


def _table(rows, col_widths=None):
    t = Table(rows, colWidths=col_widths, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, BLUE),
                ("LINEBELOW", (0, 1), (-1, -1), 0.3, GRID),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def fmt_cop(x):
    return f"$ {x/1e6:,.1f} M".replace(",", ".")


def build_report(path: Path, energy: dict, ind_with: dict, ind_without: dict, mc: dict, balance, figures: dict[str, Path], source_note: str):
    st = _styles()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm)
    story = []
    story.append(Paragraph("Microcentral hidroeléctrica de Jenesano (50 kW)", st["title"]))
    story.append(Paragraph(f"Informe automático de viabilidad técnica y económica · generado el {date.today():%d/%m/%Y} · jenesano-hydro-analytics v1.0", st["sub"]))

    story.append(Paragraph("1. Resumen ejecutivo", st["h"]))
    viable = "viable" if ind_with["viable"] else "no viable"
    story.append(
        Paragraph(
            f"Con un caudal de diseño de 0,49 m<super>3</super>/s y una altura neta de 13,7 m la microcentral entrega "
            f"<b>{energy['power_at_design_flow_kw']:.1f} kW</b> en bornes y genera "
            f"<b>{energy['annual_energy_mwh']:.0f} MWh/año</b> (factor de planta {energy['plant_factor_on_nominal']*100:.0f} % sobre 50 kW). "
            f"Con los incentivos de la Ley 1715 el proyecto es <b>{viable}</b>: VPN de <b>{fmt_cop(ind_with['npv'])}</b>, "
            f"TIR de {ind_with['irr']*100:.1f} % frente a un WACC de {ind_with['wacc']*100:.1f} %, y un LCOE real de "
            f"{ind_with['lcoe_real_cop_kwh']:.0f} COP/kWh frente a una tarifa evitada de {ind_with['price_cop_kwh']:.0f} COP/kWh. "
            f"Sin incentivos el VPN es {fmt_cop(ind_without['npv'])}. En la simulación de Monte Carlo ({mc['n']:,} casos) "
            f"la probabilidad de VPN positivo con incentivos es del <b>{mc['prob_npv_positive']*100:.0f} %</b>.",
            st["p"],
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<i>{source_note}</i>", st["small"]))

    story.append(Paragraph("2. Recurso hidrológico y energía", st["h"]))
    story.append(
        _table(
            [
                ["Indicador", "Valor"],
                ["Potencia en bornes con el caudal de diseño", f"{energy['power_at_design_flow_kw']:.1f} kW"],
                ["Energía media anual", f"{energy['annual_energy_mwh']:.0f} MWh/año"],
                ["Energía que ofrece el río (altura bruta, η = 0,80)", f"{energy['resource_energy_mwh']:.0f} MWh/año"],
                ["Factor de planta (sobre 50 kW / sobre bornes)", f"{energy['plant_factor_on_nominal']*100:.1f} % / {energy['plant_factor_on_terminals']*100:.1f} %"],
                ["Tiempo a plena carga / carga parcial / parada", f"{energy['share_full']*100:.1f} % / {energy['share_partial']*100:.1f} % / {energy['share_stopped']*100:.1f} %"],
                ["Caudal del río para plena carga / para parada", f"{energy['full_load_river_flow_m3s']:.2f} / {energy['stop_river_flow_m3s']:.2f} m<super>3</super>/s"],
                ["Generación diaria mediana", f"{energy['daily_energy_median_kwh']:,.0f} kWh/día"],
            ],
            col_widths=[10.5 * cm, 6.5 * cm],
        )
    )
    story.append(Spacer(1, 8))
    for key in ("fdc", "power_duration", "monthly_balance"):
        if key in figures:
            story.append(Image(str(figures[key]), width=17 * cm, height=17 * cm * 4.2 / 8))
            story.append(Spacer(1, 4))
    story.append(PageBreak())

    story.append(Paragraph("3. Evaluación económica (20 años, COP corrientes)", st["h"]))
    rows = [["Indicador", "Sin incentivos", "Con incentivos (Ley 1715)"]]
    for label, key, f in [
        ("Inversión total", "capex", fmt_cop),
        ("Inversión específica", "usd_per_kw", lambda x: f"{x:,.0f} USD/kW"),
        ("WACC", "wacc", lambda x: f"{x*100:.2f} %"),
        ("VPN", "npv", fmt_cop),
        ("TIR", "irr", lambda x: f"{x*100:.1f} %"),
        ("Relación beneficio/costo", "benefit_cost", lambda x: f"{x:.2f}"),
        ("Recuperación simple", "payback_simple", lambda x: "No se recupera" if x is None else f"{x:.1f} años"),
        ("Recuperación descontada", "payback_discounted", lambda x: "No se recupera" if x is None else f"{x:.1f} años"),
        ("LCOE real", "lcoe_real_cop_kwh", lambda x: f"{x:.0f} COP/kWh"),
    ]:
        rows.append([label, f(ind_without[key]), f(ind_with[key])])
    story.append(_table(rows, col_widths=[6.5 * cm, 5.2 * cm, 5.3 * cm]))
    story.append(Spacer(1, 8))
    for key in ("cash_flow", "tornado", "montecarlo"):
        if key in figures:
            story.append(Image(str(figures[key]), width=17 * cm, height=17 * cm * 4.2 / 8))
            story.append(Spacer(1, 4))

    story.append(Paragraph("4. Riesgo (Monte Carlo)", st["h"]))
    story.append(
        _table(
            [
                ["Estadístico del VPN con incentivos", "Valor"],
                ["Media", fmt_cop(mc["npv_mean"])],
                ["Mediana", fmt_cop(mc["npv_median"])],
                ["Percentil 5", fmt_cop(mc["npv_p5"])],
                ["Percentil 95", fmt_cop(mc["npv_p95"])],
                ["Probabilidad de VPN ≥ 0", f"{mc['prob_npv_positive']*100:.0f} %"],
            ],
            col_widths=[10.5 * cm, 6.5 * cm],
        )
    )
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Fuentes: caudales medios diarios del IDEAM (estación Puente Adriana, 2005–2024); consumo residencial del SUI "
            "(Superservicios, 2025); tarifas de EBSA; cotización de tubería PEAD (Obraductos, nov-2026); Ley 1715 de 2014. "
            "Metodología y supuestos completos en la monografía de grado de Cristian Pérez (UNIAGRARIA, 2026).",
            st["small"],
        )
    )
    doc.build(story)
    return path
