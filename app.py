import unicodedata
import pandas as pd
import plotly.express as px
import streamlit as st

# ==============================================================================
# 1. CONFIGURACIÓN DE PÁGINA Y ESTILOS CSS (PALETA CORPORATIVA)
# ==============================================================================
st.set_page_config(
    page_title="Dashboard Matrículas - UCMC",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Paleta de colores solicitada
PALETA = ["#000000", "#830000", "#BC0202", "#FF0000"]

st.markdown(
    f"""
    <style>
        /* Barra lateral */
        [data-testid="stSidebar"] {{
            background-color: #000000;
            border-right: 2px solid #830000;
        }}
        [data-testid="stSidebar"] * {{
            color: #FFFFFF !important;
        }}
        /* Títulos principales */
        h1, h2, h3 {{
            color: #830000;
            font-weight: 700;
        }}
        /* Estilo de las pestañas (Tabs) */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
        }}
        .stTabs [data-baseweb="tab"] {{
            background-color: #F4F4F4;
            border-radius: 6px 6px 0px 0px;
            padding: 10px 16px;
            color: #000000;
            font-weight: 600;
            border-bottom: 3px solid transparent;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: #830000 !important;
            color: #FFFFFF !important;
            border-bottom: 3px solid #FF0000 !important;
        }}
        /* Caja de reseña debajo de cada gráfico */
        .resena-box {{
            background-color: #FAFAFA;
            border-left: 5px solid #BC0202;
            padding: 15px 20px;
            border-radius: 4px;
            margin-top: 12px;
            color: #000000;
            font-size: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }}
        /* Ajuste de etiquetas multiselect en sidebar */
        span[data-baseweb="tag"] {{
            background-color: #BC0202 !important;
        }}
    </style>
""",
    unsafe_allow_html=True,
)

# ==============================================================================
# 2. CARGA Y NORMALIZACIÓN DE DATOS
# ==============================================================================
RUTA_CSV = database\"Valor_de_Matricula_-_Programas_Universidad_Colegio_Mayor_de_Cundinamarca_20261126.csv"


def normalizar_texto(texto):
    """Elimina tildes, espacios extra y pasa a mayúsculas para empatar columnas."""
    texto = str(texto).strip().upper()
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


def limpiar_numero(serie):
    """Convierte textos monetarios o con comas ($ 1,200,000) a float."""
    if pd.api.types.is_numeric_dtype(serie):
        return serie.astype(float)
    limpio = (
        serie.astype(str)
        .str.replace(r"[^\d,.-]", "", regex=True)
        .str.replace(",", ".", regex=False)
    )
    # Si hay múltiples puntos (ej. separador de miles), conservar solo el decimal
    limpio = limpio.apply(
        lambda x: x.replace(".", "", x.count(".") - 1) if x.count(".") > 1 else x
    )
    return pd.to_numeric(limpio, errors="coerce")


@st.cache_data
def cargar_datos(ruta):
    # Detección automática de separador (, o ;)
    try:
        df = pd.read_csv(ruta, sep=None, engine="python", encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(ruta, sep=None, engine="python", encoding="latin-1")

    # Mapeo flexible de columnas del CSV hacia las 5 categorías solicitadas
    objetivos = {
        "NIVEL DE INGRESO": None,
        "MAXIMO NIVEL DE INGRESOS": None,
        "PROGRAMA": None,
        "VALOR DE MATRICULA": None,
        "VALOR EN SMLMV": None,
    }

    for col in df.columns:
        col_norm = normalizar_texto(col)
        if "MAXIMO" in col_norm and "INGRESO" in col_norm:
            objetivos["MAXIMO NIVEL DE INGRESOS"] = col
        elif "NIVEL" in col_norm and "INGRESO" in col_norm:
            objetivos["NIVEL DE INGRESO"] = col
        elif "PROGRAMA" in col_norm:
            objetivos["PROGRAMA"] = col
        elif "MATRICULA" in col_norm or (
            "VALOR" in col_norm and "SMLMV" not in col_norm
        ):
            objetivos["VALOR DE MATRICULA"] = col
        elif "SMLMV" in col_norm or "SMMLV" in col_norm:
            objetivos["VALOR EN SMLMV"] = col

    # Renombrar columnas encontradas al estándar solicitado
    renombres = {v: k for k, v in objetivos.items() if v is not None}
    df = df.rename(columns=renombres)

    # Validar que existan las 5 columnas
    faltantes = [k for k, v in objetivos.items() if v is None]
    if faltantes:
        st.error(
            f"No se encontraron las siguientes columnas en el CSV: {faltantes}. Columnas detectadas: {list(df.columns)}"
        )
        st.stop()

    # Limpieza de tipos de datos
    for col_cat in ["NIVEL DE INGRESO", "MAXIMO NIVEL DE INGRESOS", "PROGRAMA"]:
        df[col_cat] = df[col_cat].fillna("No especificado").astype(str).str.strip()

    df["VALOR DE MATRICULA"] = limpiar_numero(df["VALOR DE MATRICULA"]).fillna(0)
    df["VALOR EN SMLMV"] = limpiar_numero(df["VALOR EN SMLMV"]).fillna(0)

    return df


try:
    df_raw = cargar_datos(RUTA_CSV)
except FileNotFoundError:
    st.error(
        f"⚠️ No se encontró el archivo en la ruta: `{RUTA_CSV}`. Verifica que esté en la misma carpeta que este script."
    )
    st.stop()

# ==============================================================================
# 3. PANEL IZQUIERDO: FILTROS ENCADENADOS (CASCADA)
# ==============================================================================
st.sidebar.markdown("## 🎛️ Filtros Encadenados")
st.sidebar.caption("Cada selección filtra dinámicamente las opciones siguientes.")

df_filtrado = df_raw.copy()

# Filtro 1: NIVEL DE INGRESO
opciones_f1 = sorted(df_filtrado["NIVEL DE INGRESO"].unique())
sel_f1 = st.sidebar.multiselect("1. NIVEL DE INGRESO", options=opciones_f1)
if sel_f1:
    df_filtrado = df_filtrado[df_filtrado["NIVEL DE INGRESO"].isin(sel_f1)]

# Filtro 2: MAXIMO NIVEL DE INGRESOS (depende de F1)
opciones_f2 = sorted(df_filtrado["MAXIMO NIVEL DE INGRESOS"].unique())
sel_f2 = st.sidebar.multiselect("2. MAXIMO NIVEL DE INGRESOS", options=opciones_f2)
if sel_f2:
    df_filtrado = df_filtrado[df_filtrado["MAXIMO NIVEL DE INGRESOS"].isin(sel_f2)]

# Filtro 3: PROGRAMA (depende de F1 y F2)
opciones_f3 = sorted(df_filtrado["PROGRAMA"].unique())
sel_f3 = st.sidebar.multiselect("3. PROGRAMA", options=opciones_f3)
if sel_f3:
    df_filtrado = df_filtrado[df_filtrado["PROGRAMA"].isin(sel_f3)]

# Filtro 4: VALOR DE MATRICULA (depende de F1, F2 y F3)
min_mat = float(df_filtrado["VALOR DE MATRICULA"].min()) if not df_filtrado.empty else 0.0
max_mat = float(df_filtrado["VALOR DE MATRICULA"].max()) if not df_filtrado.empty else 1.0
if min_mat < max_mat:
    sel_f4 = st.sidebar.slider(
        "4. VALOR DE MATRICULA ($)",
        min_value=min_mat,
        max_value=max_mat,
        value=(min_mat, max_mat),
        format="$ %,.0f",
    )
    df_filtrado = df_filtrado[
        df_filtrado["VALOR DE MATRICULA"].between(sel_f4[0], sel_f4[1])
    ]
else:
    st.sidebar.info(f"4. VALOR DE MATRICULA: $ {min_mat:,.0f}")

# Filtro 5: VALOR EN SMLMV (depende de todos los anteriores)
min_smlmv = float(df_filtrado["VALOR EN SMLMV"].min()) if not df_filtrado.empty else 0.0
max_smlmv = float(df_filtrado["VALOR EN SMLMV"].max()) if not df_filtrado.empty else 1.0
if min_smlmv < max_smlmv:
    sel_f5 = st.sidebar.slider(
        "5. VALOR EN SMLMV",
        min_value=min_smlmv,
        max_value=max_smlmv,
        value=(min_smlmv, max_smlmv),
        step=0.01,
    )
    df_filtrado = df_filtrado[
        df_filtrado["VALOR EN SMLMV"].between(sel_f5[0], sel_f5[1])
    ]
else:
    st.sidebar.info(f"5. VALOR EN SMLMV: {min_smlmv:.2f}")

st.sidebar.markdown("---")
st.sidebar.metric("Registros Activos", f"{len(df_filtrado):,}")

# ==============================================================================
# 4. ENCABEZADO Y TABLA ÚNICA (INICIA OCULTA)
# ==============================================================================
st.title("📊 Análisis de Valores de Matrícula")
st.markdown("**Universidad Colegio Mayor de Cundinamarca** | Panel interactivo de liquidación y estratificación socioeconómica.")

if df_filtrado.empty:
    st.warning("No hay registros que coincidan con la combinación de filtros seleccionada. Ajusta los criterios en el panel izquierdo.")
    st.stop()

# Única tabla de datos, iniciando oculta (expanded=False)
with st.expander("📋 Ver / Ocultar Tabla Consolidada de Datos Filtrados", expanded=False):
    st.dataframe(
        df_filtrado[
            [
                "NIVEL DE INGRESO",
                "MAXIMO NIVEL DE INGRESOS",
                "PROGRAMA",
                "VALOR DE MATRICULA",
                "VALOR EN SMLMV",
            ]
        ].style.format(
            {
                "VALOR DE MATRICULA": "$ {:,.0f}",
                "VALOR EN SMLMV": "{:.2f} SMLMV",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

st.markdown("---")

# ==============================================================================
# 5. PESTAÑAS POR CATEGORÍA CON GRÁFICOS ESTILIZADOS Y RESEÑAS
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "1️⃣ NIVEL DE INGRESO",
        "2️⃣ MAXIMO NIVEL DE INGRESOS",
        "3️⃣ PROGRAMA",
        "4️⃣ VALOR DE MATRICULA",
        "5️⃣ VALOR EN SMLMV",
    ]
)


def estilizar_figura(fig):
    """Aplica estilo visual uniforme y profesional a cada gráfico Plotly."""
    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#000000", size=13),
        title_font=dict(size=18, color="#830000"),
        margin=dict(t=55, b=40, l=40, r=30),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, linecolor="#000000")
    fig.update_yaxes(showgrid=True, gridcolor="#E5E5E5", linecolor="#000000")
    return fig


# --- PESTAÑA 1: NIVEL DE INGRESO ---
with tab1:
    df_t1 = (
        df_filtrado.groupby("NIVEL DE INGRESO", as_index=False)
        .agg(
            Registros=("PROGRAMA", "count"),
            Matricula_Promedio=("VALOR DE MATRICULA", "mean"),
        )
        .sort_values("Registros", ascending=False)
    )
    fig1 = px.bar(
        df_t1,
        x="NIVEL DE INGRESO",
        y="Registros",
        color="NIVEL DE INGRESO",
        text_auto=True,
        color_discrete_sequence=PALETA,
        title="Distribución de Registros por Nivel de Ingreso",
    )
    fig1.update_traces(textposition="outside", showlegend=False)
    st.plotly_chart(estilizar_figura(fig1), use_container_width=True)

    st.markdown(
        """
        <div class="resena-box">
            <strong>📌 Reseña — Nivel de Ingreso:</strong> Esta categoría clasifica a los aspirantes y estudiantes según la capacidad económica acreditada por su grupo familiar. Permite evaluar el alcance de la cobertura institucional y la progresividad del sistema tarifario frente a los distintos estratos socioeconómicos.
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- PESTAÑA 2: MAXIMO NIVEL DE INGRESOS ---
with tab2:
    df_t2 = (
        df_filtrado.groupby("MAXIMO NIVEL DE INGRESOS", as_index=False)
        .agg(
            Promedio_Matricula=("VALOR DE MATRICULA", "mean"),
            Registros=("PROGRAMA", "count"),
        )
        .sort_values("Promedio_Matricula", ascending=True)
    )
    fig2 = px.bar(
        df_t2,
        x="Promedio_Matricula",
        y="MAXIMO NIVEL DE INGRESOS",
        orientation="h",
        color="Promedio_Matricula",
        color_continuous_scale=PALETA,
        text="Promedio_Matricula",
        title="Valor Promedio de Matrícula según Máximo Nivel de Ingresos",
    )
    fig2.update_traces(texttemplate="$ %{text:,.0f}", textposition="outside")
    fig2.update_coloraxes(showscale=False)
    st.plotly_chart(estilizar_figura(fig2), use_container_width=True)

    st.markdown(
        """
        <div class="resena-box">
            <strong>📌 Reseña — Máximo Nivel de Ingresos:</strong> Establece el techo salarial o límite superior de ingresos familiares que delimita cada rango de liquidación. Su análisis facilita identificar los umbrales de transición en los que se incrementa la tarifa de matrícula.
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- PESTAÑA 3: PROGRAMA ---
with tab3:
    df_t3 = (
        df_filtrado.groupby("PROGRAMA", as_index=False)
        .agg(
            Matricula_Promedio=("VALOR DE MATRICULA", "mean"),
            SMLMV_Promedio=("VALOR EN SMLMV", "mean"),
        )
        .sort_values("Matricula_Promedio", ascending=False)
    )
    fig3 = px.bar(
        df_t3,
        x="PROGRAMA",
        y="Matricula_Promedio",
        color="Matricula_Promedio",
        color_continuous_scale=PALETA,
        text="Matricula_Promedio",
        title="Comparativa de Matrícula Promedio por Programa Académico",
    )
    fig3.update_traces(texttemplate="$ %{text:,.0f}", textposition="outside")
    fig3.update_coloraxes(showscale=False)
    fig3.update_xaxes(tickangle=-35)
    st.plotly_chart(estilizar_figura(fig3), use_container_width=True)

    st.markdown(
        """
        <div class="resena-box">
            <strong>📌 Reseña — Programa Académico:</strong> Refleja la estructura de costos asociada a cada oferta curricular de la institución. Permite contrastar las diferencias financieras entre facultades y áreas del conocimiento según sus requerimientos técnicos, de laboratorio o clínicos.
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- PESTAÑA 4: VALOR DE MATRICULA ---
with tab4:
    fig4 = px.box(
        df_filtrado,
        x="NIVEL DE INGRESO",
        y="VALOR DE MATRICULA",
        color="NIVEL DE INGRESO",
        color_discrete_sequence=PALETA,
        points="all",
        title="Dispersión, Mediana y Rangos del Valor de Matrícula ($ COP)",
    )
    fig4.update_traces(showlegend=False)
    st.plotly_chart(estilizar_figura(fig4), use_container_width=True)

    st.markdown(
        """
        <div class="resena-box">
            <strong>📌 Reseña — Valor de Matrícula:</strong> Representa el monto monetario directo en pesos colombianos liquidado por periodo académico. El diagrama de caja permite observar la concentración central (mediana), la amplitud intercuartílica y los valores extremos dentro de los filtros activos.
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- PESTAÑA 5: VALOR EN SMLMV ---
with tab5:
    df_t5 = (
        df_filtrado.groupby("PROGRAMA", as_index=False)["VALOR EN SMLMV"]
        .mean()
        .sort_values("VALOR EN SMLMV", ascending=False)
    )
    fig5 = px.area(
        df_t5,
        x="PROGRAMA",
        y="VALOR EN SMLMV",
        markers=True,
        title="Equivalencia Promedio en Salarios Mínimos (SMLMV) por Programa",
    )
    fig5.update_traces(
        line_color="#830000",
        fillcolor="rgba(188, 2, 2, 0.25)",
        marker=dict(color="#FF0000", size=8, line=dict(color="#000000", width=1.5)),
    )
    fig5.update_xaxes(tickangle=-35)
    st.plotly_chart(estilizar_figura(fig5), use_container_width=True)

    st.markdown(
        """
        <div class="resena-box">
            <strong>📌 Reseña — Valor en SMLMV:</strong> Estandariza el costo de la matrícula en unidades de Salario Mínimo Legal Mensual Vigente. Esta métrica indexada facilita realizar comparaciones históricas libres de inflación y medir el esfuerzo económico real de las familias.
        </div>
        """,
        unsafe_allow_html=True,
    )