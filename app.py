import streamlit as st
import pandas as pd
import io, random
import matplotlib.pyplot as plt
from catalogo import CATALOGO
from motor import convertir_a_pico_largo, evaluar_union, dibujar_barra, generar_pdf

st.set_page_config(page_title="Optimizador Cerrajería UAHE", layout="wide")
st.title("🏗️ Optimizador de Cortes, Combinaciones Exactas y Empalmes")

if "despiece" not in st.session_state:
    st.session_state.despiece = pd.DataFrame({
        "Perfil": list(("P. Aleta nº1 (PDS 26)",) * 9),
        "Referencia": list(("Pieza 950", "Pieza 918", "Pieza 2191", "Pieza 2028", "Pieza 5410", "Pieza 5435", "Pieza 5425", "Pieza 4998", "Pieza 4697")),
        "Posición Sierra": list(("Tumbado (Cara Ancha)",) * 9),
        "Medida (mm)": list((950.0, 918.0, 2191.0, 2028.0, 5410.0, 5435.0, 5425.0, 4998.0, 4697.0)),
        "Tipo Medida": list(("Pico Largo - Pico Largo",) * 9),
        "Cantidad": list((22, 2, 2, 2, 4, 2, 2, 2, 2)),
        "Grado Izq (°)": list((45.0,) * 9),
        "Grado Der (°)": list((45.0,) * 9),
        "Forma": list(("Trapecio (/\\)",) * 9),
        "Guarda Mano": list((True,) * 9),
        "Admite Empalme": list((True, False, False, False, False, False, False, False, False)),
    })

st.sidebar.header("1. Parámetros de Sierra y Barras")
largo_tubos = st.sidebar.number_input("Largo barra Tubos / PDS / Comerciales (mm)", 100, 24000, 6000, 500)
largo_vigas = st.sidebar.number_input("Largo barra Vigas Estructurales (mm)", 100, 24000, 12000, 500)
grosor_disco = st.sidebar.number_input("Grosor del disco / cinta (mm)", 0.0, 20.0, 3.0, 0.5)
despunte = st.sidebar.number_input("Despunte inicial de limpieza (mm)", 0, 500, 15, 5)

st.sidebar.markdown("---")
st.sidebar.subheader("🔗 Gestión de Empalmes")
permitir_empalmes = st.sidebar.checkbox("Permitir empalmar retales sobrantes", value=True)
retal_minimo = st.sidebar.number_input("Retal mínimo aprovechable para empalme (mm)", 50, 3000, 250, 50)

st.sidebar.markdown("---")
st.sidebar.subheader("📐 Plano de AutoCAD (Opcional)")
archivo_plano = st.sidebar.file_uploader("Sube captura de AutoCAD (PNG/JPG)", type=list(("png", "jpg", "jpeg")))

if archivo_plano is not None:
    with st.expander("📐 Vista previa del Plano de AutoCAD adjunto", expanded=True):
        st.image(archivo_plano, use_container_width=True)

def llenar_una_barra_optima(pendientes, largo_barra, despunte, grosor_disco, rng):
    mejor_combo, menor_retal = None, largo_barra + 1
    for intento in range(600):
        orden = list(pendientes)
        if intento == 0:
            orden.sort(key=lambda x: x["medida"], reverse=True)
        else:
            rng.shuffle(orden)
            if intento % 2 == 0:
                orden.sort(key=lambda x: (x["medida"] > largo_barra * 0.65, rng.random()), reverse=True)
        barra_actual, indices_usados = None, list()
        for idx_p, p in enumerate(orden):
            if barra_actual is None:
                desp_p = 0.0 if p["a_izq"] < 89.0 else despunte
                cons = p["medida"] + grosor_disco
                if (largo_barra - desp_p) >= cons:
                    p_n = p.copy()
                    p_n["ahorro"], p_n["saneado"], p_n["corte_unico"] = 0.0, 0.0, False
                    barra_actual = dict(restante=(largo_barra - desp_p) - cons, piezas=list((p_n,)), desp=desp_p)
                    indices_usados.append(idx_p)
            else:
                delta, un, san, p_t = evaluar_union(barra_actual["piezas"][-1], p, grosor_disco)
                cons = p_t["medida"] + delta
                if barra_actual["restante"] >= cons:
                    p_t["ahorro"], p_t["saneado"], p_t["corte_unico"] = max(0.0, grosor_disco - delta), san, un
                    barra_actual["piezas"].append(p_t)
                    barra_actual["restante"] -= cons
                    indices_usados.append(idx_p)
        if barra_actual is not None and barra_actual["restante"] < menor_retal:
            menor_retal = barra_actual["restante"]
            mejor_combo = (barra_actual, list((orden[i]["_uid"] for i in indices_usados)))
            if menor_retal <= 15.0:
                break
    return mejor_combo


def optimizar_lista_piezas(piezas_indiv, largo_barra, despunte, grosor_disco, permitir_emp, retal_min):
    rng = random.Random(123)
    todas = list((dict(p, _uid=uid) for uid, p in enumerate(piezas_indiv)))
    barras = list()

    # 1. Mezclar TODAS las piezas (largas + cortas) para sacar el máximo de piezas ENTERAS sin soldar
    while todas:
        # Si ya solo quedan piezas que admiten empalme y los retales limpios actuales bastan para formarlas, paramos
        if permitir_emp and all(x["empalme"] for x in todas):
            retales_ok = list((b["restante"] for b in barras if b["restante"] >= retal_min))
            necesario_total = sum(x["medida"] + (grosor_disco * 2) for x in todas)
            if sum(retales_ok) >= necesario_total and len(todas) <= len(retales_ok):
                break

        res = llenar_una_barra_optima(todas, largo_barra, despunte, grosor_disco, rng)
        if res is None:
            break
        barra_llena, uids_usados = res
        barras.append(barra_llena)
        todas = list((p for p in todas if p["_uid"] not in uids_usados))

    # 2. Solo para las piezas empalmables que no cupieron enteras, soldar retales limpios
    avisos_emp, sin_retal = list(), list()
    pool_retales = list((dict(barra_idx=idx, largo=b["restante"]) for idx, b in enumerate(barras) if b["restante"] >= retal_min))

    for p in todas:
        necesario = p["medida"] + (grosor_disco * 2)
        pool_retales.sort(key=lambda r: r["largo"], reverse=True)
        grupo_elegido, suma_actual = list(), 0.0
        for r in pool_retales:
            grupo_elegido.append(r)
            suma_actual += r["largo"]
            if suma_actual >= necesario:
                break

        if permitir_emp and p["empalme"] and suma_actual >= necesario:
            detalle_txt = list()
            for r in grupo_elegido:
                idx_b = r["barra_idx"]
                barras[idx_b]["restante"] = 0.0
                p_ret = dict(p, medida=r["largo"], ref=f"Retal para empalme -> {p['ref']}", a_izq=90.0, a_der=90.0, ahorro=0.0, saneado=0.0, corte_unico=False)
                barras[idx_b]["piezas"].append(p_ret)
                detalle_txt.append(f"Barra #{idx_b+1} ({r['largo']:.0f} mm)")
                pool_retales.remove(r)
            sobrante = suma_actual - necesario
            avisos_emp.append(f"🔗 **Empalme en taller:** Soldar **{' + '.join(detalle_txt)}** (= **{suma_actual:.0f} mm**) y cortar pieza **{p['ref']}** de **{p['medida']:.0f} mm** [{p['a_izq']:g}°/{p['a_der']:g}°] (sobran {sobrante:.0f} mm).")
        else:
            sin_retal.append(p)

    # 3. Si quedara alguna sin retal suficiente, abrir barra nueva
    while sin_retal:
        res = llenar_una_barra_optima(sin_retal, largo_barra, despunte, grosor_disco, rng)
        if res is None:
            break
        barra_llena, uids_usados = res
        barras.append(barra_llena)
        sin_retal = list((p for p in sin_retal if p["_uid"] not in uids_usados))

    return barras, avisos_emp



st.subheader("2. Despiece de Obra (Con mezcla inteligente de largas + cortas y Empalmes)")
config_col = {
    "Perfil": st.column_config.SelectboxColumn("Perfil (Catálogo UAHE)", options=list(CATALOGO.keys()), required=True),
    "Posición Sierra": st.column_config.SelectboxColumn("Posición Sierra", options=list(("Tumbado (Cara Ancha)", "Vertical / Canto")), default="Tumbado (Cara Ancha)"),
    "Medida (mm)": st.column_config.NumberColumn("Medida (mm)", min_value=1, step=10),
    "Tipo Medida": st.column_config.SelectboxColumn("Cómo está medida", options=list(("Pico Largo - Pico Largo", "Pico Corto - Pico Largo")), default="Pico Largo - Pico Largo"),
    "Cantidad": st.column_config.NumberColumn("Cant.", min_value=1, step=1),
    "Grado Izq (°)": st.column_config.NumberColumn("Grado Izq (°)", min_value=15.0, max_value=90.0, step=0.5, format="%.1f°"),
    "Grado Der (°)": st.column_config.NumberColumn("Grado Der (°)", min_value=15.0, max_value=90.0, step=0.5, format="%.1f°"),
    "Forma": st.column_config.SelectboxColumn("Forma Corte", options=list(("Paralelo (//)", "Trapecio (/\\)")), default="Paralelo (//)"),
    "Guarda Mano": st.column_config.CheckboxColumn("Guarda Mano"),
    "Admite Empalme": st.column_config.CheckboxColumn("Admite Empalme"),
}
tabla_piezas = st.data_editor(st.session_state.despiece, column_config=config_col, num_rows="dynamic", use_container_width=True)

if st.button("🚀 Calcular Cortes Máxima Optimización y PDF", type="primary"):
    st.session_state.despiece = tabla_piezas
    df_limpio = tabla_piezas.dropna(subset=list(("Perfil", "Medida (mm)", "Cantidad")))
    if df_limpio.empty:
        st.stop()
    peso_total_obra, resultados_pdf = 0.0, list()
    for nombre_perfil, grupo in df_limpio.groupby("Perfil", sort=False):
        st.markdown("---")
        alto_h, ancho_b, peso_metro, es_viga, mano_def = CATALOGO.get(nombre_perfil, (0, 0, 0.0, False, False))
        largo_barra = largo_vigas if es_viga else largo_tubos
        st.subheader(f"🔩 {nombre_perfil} ({alto_h}x{ancho_b} mm) — Barra: {largo_barra} mm | Peso: {peso_metro:.2f} kg/m")
        piezas_indiv = list()
        for _, f in grupo.iterrows():
            pos = str(f["Posición Sierra"] or "Tumbado (Cara Ancha)")
            cara_corte = alto_h if "Tumbado" in pos else ancho_b
            med_entrada = float(f["Medida (mm)"])
            t_med = str(f["Tipo Medida"] or "Pico Largo - Pico Largo")
            a_i, a_d = float(f["Grado Izq (°)"] or 90), float(f["Grado Der (°)"] or 90)
            fm = str(f["Forma"] or "Paralelo (//)")
            g_mano = bool(f["Guarda Mano"]) if pd.notna(f["Guarda Mano"]) else mano_def
            emp = bool(f["Admite Empalme"]) if pd.notna(f["Admite Empalme"]) else False
            med_ext = convertir_a_pico_largo(med_entrada, t_med, a_i, a_d, cara_corte, fm)
            for _ in range(int(f["Cantidad"])):
                piezas_indiv.append(dict(medida=med_ext, med_orig=med_entrada, tipo_med=t_med, ref=str(f["Referencia"] or ""), cara_corte=cara_corte, pos=pos, a_izq=a_i, a_der=a_d, forma=fm, guarda_mano=g_mano, empalme=emp))

        barras, avisos_emp = optimizar_lista_piezas(piezas_indiv, largo_barra, despunte, grosor_disco, permitir_empalmes, retal_minimo)
        for av in avisos_emp:
            st.info(av)
        kilos_perfil = ((len(barras) * largo_barra) / 1000.0) * peso_metro
        peso_total_obra += kilos_perfil
        st.success(f"📦 Pedido **{nombre_perfil}**: **{len(barras)} barras** de {largo_barra} mm — **Peso: {kilos_perfil:.1f} kg**")
        barras_pdf = list()
        for j, b in enumerate(barras):
            retal = max(0.0, b["restante"])
            desp_b = b.get("desp", despunte)
            aprov = (((largo_barra - retal) - desp_b) / largo_barra) * 100
            txt = list()
            for p in b["piezas"]:
                p_corta = "Tumbado" if "Tumbado" in p["pos"] else "Canto"
                n_conv = f" (corto-largo {p['med_orig']:.0f}->{p['medida']:.0f} mm)" if p["tipo_med"] == "Pico Corto - Pico Largo" else ""
                n_un = " [CORTE UNICO]" if p.get("corte_unico") else (f" [SANEADO MANO: +{p['saneado']:.0f} mm]" if p.get("saneado", 0) > 0 else "")
                txt.append(f"{p['medida']:.0f} mm [{p['a_izq']:g}°/{p['a_der']:g}° {p_corta}] ({p['ref']}){n_conv}{n_un}")
            fig = dibujar_barra(largo_barra, desp_b, grosor_disco, b["piezas"], retal)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150)
            buf.seek(0)
            with st.expander(f"📏 Barra #{j+1} ({nombre_perfil}) — Aprovechamiento: {aprov:.1f}% | Retal: {retal:.0f} mm", expanded=True):
                st.pyplot(fig)
                st.write(" ➡️ ".join(txt))
            plt.close(fig)
            barras_pdf.append(dict(num=j+1, aprov=aprov, retal=retal, img_buf=buf, texto_plano=" -> ".join(txt)))
        resultados_pdf.append(dict(perfil=nombre_perfil, num_barras=len(barras), largo=largo_barra, kilos=kilos_perfil, barras=barras_pdf))
    st.markdown("---")
    st.metric(label="⚖️ PESO TOTAL DE ACERO A PEDIR AL ALMACÉN", value=f"{peso_total_obra:.1f} kg")
    plano_bytes = io.BytesIO(archivo_plano.getvalue()) if archivo_plano is not None else None
    st.download_button("📄 Descargar Orden de Corte en PDF", generar_pdf(resultados_pdf, peso_total_obra, grosor_disco, despunte, plano_bytes), "Orden_de_Corte_Taller.pdf", "application/pdf", type="primary")
