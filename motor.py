import math, io
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from fpdf import FPDF

def longitud_chaflan(cara_corte, grados):
def longitud_chaflan(cara_corte, grados):
    return 0.0 if (cara_corte <= 0 or grados >= 89.9 or grados <= 0.5) else cara_corte / math.tan(math.radians(grados))

def convertir_a_pico_largo(medida, tipo_medida, ang_izq, ang_der, cara_corte, forma):
    if tipo_medida == "Pico Largo - Pico Largo" or cara_corte <= 0:
        return medida
    c_i, c_d = longitud_chaflan(cara_corte, ang_izq), longitud_chaflan(cara_corte, ang_der)
    extra = max(c_i, c_d) if forma == "Paralelo (//)" else (min(c_i, c_d) if (c_i > 0 and c_d > 0) else max(c_i, c_d))
    return round(medida + extra, 1)

def evaluar_union(ultima_p, nueva_p, disco):
    ang_sal = ultima_p["a_der"]
    cara = nueva_p["cara_corte"]
    if ang_sal >= 89.0 or (nueva_p["a_izq"] >= 89.0 and nueva_p["a_der"] >= 89.0):
        return disco, False, 0.0, nueva_p.copy()

    if not nueva_p["guarda_mano"]:
        c1 = longitud_chaflan(ultima_p["cara_corte"], ang_sal)
        for voltear, ang_ent in list(((False, nueva_p["a_izq"]), (True, nueva_p["a_der"]))):
            if ang_ent < 89.0 and (abs(ang_sal - ang_ent) <= 2.5 or abs((ang_sal + ang_ent) - 90.0) <= 2.5):
                p_res = nueva_p.copy()
                if voltear:
                    p_res["a_izq"], p_res["a_der"] = nueva_p["a_der"], nueva_p["a_izq"]
                ahorro = min(c1, longitud_chaflan(cara, ang_ent))
                return disco - ahorro, True, 0.0, p_res
        return disco, False, 0.0, nueva_p.copy()

    ang_ent = nueva_p["a_izq"]
    if ang_ent < 89.0 and abs((ang_sal + ang_ent) - 90.0) <= 2.5 and ultima_p["forma"] == "Paralelo (//)" and nueva_p["forma"] == "Paralelo (//)":
        c1, c2 = longitud_chaflan(ultima_p["cara_corte"], ang_sal), longitud_chaflan(cara, ang_ent)
        return disco - min(c1, c2), True, 0.0, nueva_p.copy()
    if ang_ent < 89.0:
        saneado = longitud_chaflan(cara, ang_ent)
        return disco + saneado, False, saneado, nueva_p.copy()
    return disco, False, 0.0, nueva_p.copy()

def dibujar_barra(largo_barra, despunte, grosor_disco, piezas, retal):
    fig, ax = plt.subplots(figsize=(12, 1.45))
    colores = list(("#1F618D", "#1E8449", "#B9770E", "#6C3483", "#A93226", "#117864"))
    ax.add_patch(patches.Rectangle((0, 0), largo_barra, 1, facecolor="#E5E7E9", edgecolor="#7F8C8D", linewidth=1))
    
    # Si la primera pieza lleva corte inclinado, el propio corte ya sanea la punta sin gastar despunte recto extra
    desp_real = 0.0 if (piezas and piezas[0]["a_izq"] < 89.0) else despunte
    if desp_real > 0:
        ax.add_patch(patches.Rectangle((0, 0), desp_real, 1, facecolor="#424949", edgecolor="black", linewidth=0.5))
    
    pos_x, inc, invertida = desp_real, largo_barra * 0.016, False
    for idx, p in enumerate(piezas):
        ahorro, saneado, unico = p.get("ahorro", 0.0), p.get("saneado", 0.0), p.get("corte_unico", False)
        if saneado > 0:
            x_ant_sup = pos_x - grosor_disco - inc
            x_ant_inf = pos_x - grosor_disco
            x_sig_inf = pos_x + saneado
            x_sig_sup = x_sig_inf + inc
            tri_saneado = list(((x_ant_inf, 0), (x_sig_inf, 0), (x_sig_sup, 1), (x_ant_sup, 1)))
            ax.add_patch(patches.Polygon(tri_saneado, closed=True, facecolor="#95A5A6", edgecolor="#566573", hatch="//", linewidth=0.6))
            pos_x += saneado
        inicio = max(desp_real, pos_x - ahorro)
        fin = inicio + p["medida"]
        if unico and p["forma"] != "Paralelo (//)":
            invertida = not invertida
        elif not unico:
            invertida = False
        if p["forma"] == "Paralelo (//)":
            p_ii, p_si = inicio, (inicio + inc if p["a_izq"] < 89 else inicio)
            p_id, p_sd = (fin - inc if p["a_der"] < 89 else fin), fin
        elif not invertida:
            p_ii, p_si = inicio, (inicio + inc if p["a_izq"] < 89 else inicio)
            p_id, p_sd = fin, (fin - inc if p["a_der"] < 89 else fin)
        else:
            p_ii, p_si = (inicio + inc if p["a_izq"] < 89 else inicio), inicio
            p_id, p_sd = (fin - inc if p["a_der"] < 89 else fin), fin
        puntos = list(((p_ii, 0), (p_id, 0), (p_sd, 1), (p_si, 1)))
        ax.add_patch(patches.Polygon(puntos, closed=True, facecolor=colores[idx % 6], edgecolor="#F4D03F" if unico else "#FFFFFF", linewidth=1.5))
        if p["medida"] > largo_barra * 0.07:
            ax.text((inicio + fin) / 2.0, 0.5, f"{p['a_izq']:g}° | {p['medida']:.0f} | {p['a_der']:g}°", color="white", ha="center", va="center", fontsize=8.5, fontweight="bold")
        pos_x = fin + grosor_disco
    if retal > largo_barra * 0.05:
        ax.text(largo_barra - (retal / 2.0), 0.5, f"Retal: {retal:.0f}", color="#2C3E50", ha="center", va="center", fontsize=8.5, fontweight="bold")
    ax.set_xlim(0, largo_barra)
    ax.set_ylim(0, 1)
    ax.axis("off")
    plt.tight_layout(pad=0.1)
    return fig

def generar_pdf(resultados_pdf, peso_total, disco, despunte, plano_img=None):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "ORDEN DE CORTE Y DESPIECE - TALLER METALICO", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Disco: {disco} mm | Despunte: {despunte} mm | Peso total acero: {peso_total:.1f} kg", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)
    if plano_img is not None:
        pdf.image(plano_img, w=180)
        pdf.ln(4)
    for bq in resultados_pdf:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_fill_color(230, 236, 245)
        pdf.cell(0, 8, f"Material: {bq['perfil']} ({bq['num_barras']} barras x {bq['largo']} mm - {bq['kilos']:.1f} kg)", new_x="LMARGIN", new_y="NEXT", fill=True)
        pdf.ln(2)
        for bi in bq["barras"]:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(0, 6, f"Barra #{bi['num']} | Aprovechamiento: {bi['aprov']:.1f}% | Retal: {bi['retal']:.0f} mm", new_x="LMARGIN", new_y="NEXT")
            pdf.image(bi["img_buf"], w=190)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.multi_cell(0, 5, bi["texto_plano"])
            pdf.ln(2)
        pdf.ln(3)
    return bytes(pdf.output())
