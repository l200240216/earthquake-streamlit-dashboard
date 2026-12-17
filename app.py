
import streamlit as st
import pandas as pd
import plotly.express as px

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# ==========================================
# 1. KONFIGURASI HALAMAN
# ==========================================

st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Global Earthquake Monitoring Dashboard")

st.caption(
    "Pipeline: USGS API → PySpark → Supabase → Streamlit Cloud"
)


# ==========================================
# 2. KONEKSI DATABASE
# ==========================================

@st.cache_resource
def get_engine():

    cfg = st.secrets["database"]

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"}
    )

    return create_engine(
        url,
        pool_pre_ping=True
    )


# ==========================================
# 3. LOAD DATA DARI SUPABASE
# ==========================================

@st.cache_data(ttl=60)
def load_data():

    engine = get_engine()

    with engine.connect() as conn:

        df_clean = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            conn
        )

        df_summary = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_summary
                ORDER BY total_events DESC
            """),
            conn
        )

        df_depth_summary = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_depth_summary
                ORDER BY total_events DESC
            """),
            conn
        )

    return df_clean, df_summary, df_depth_summary


# Tombol refresh data
if st.button("🔄 Refresh Data from Supabase"):
    st.cache_data.clear()


df_clean, df_summary, df_depth_summary = load_data()

if df_clean.empty:
    st.warning("Belum ada data gempa di database.")
    st.stop()


# ==========================================
# 4. FILTER SIDEBAR
# ==========================================

st.sidebar.header("Filter Data")

# Filter minimum magnitudo
min_mag = st.sidebar.slider(
    "Minimum Magnitude",
    min_value=0.0,
    max_value=8.0,
    value=0.0,
    step=0.5
)

# Filter lokasi
search_place = st.sidebar.text_input(
    "Search Location",
    placeholder="Example: Indonesia, Japan"
)

# Filter kategori magnitudo
# PENGEMBANGAN TUGAS INDIVIDU
category_options = [
    "Minor",
    "Light",
    "Moderate",
    "Strong"
]

selected_categories = st.sidebar.multiselect(
    "Magnitude Category",
    options=category_options,
    default=category_options
)


# ==========================================
# 5. MENERAPKAN FILTER
# ==========================================

filtered = df_clean[
    df_clean["magnitude"] >= min_mag
].copy()

if search_place:
    filtered = filtered[
        filtered["place"].str.contains(
            search_place,
            case=False,
            na=False,
            regex=False
        )
    ]

filtered = filtered[
    filtered["magnitude_category"].isin(
        selected_categories
    )
]


# ==========================================
# 6. KEY PERFORMANCE INDICATORS
# ==========================================

st.subheader("Earthquake Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Events",
    len(filtered)
)

c2.metric(
    "Average Magnitude",
    f"{filtered['magnitude'].mean():.2f}"
    if len(filtered) else "0.00"
)

c3.metric(
    "Max Magnitude",
    f"{filtered['magnitude'].max():.2f}"
    if len(filtered) else "0.00"
)

c4.metric(
    "Tsunami Flags",
    int(filtered["tsunami"].fillna(0).sum())
    if len(filtered) else 0
)

if not filtered.empty:
    st.caption(
        f"Latest Event: {filtered['event_time'].max()}"
    )
else:
    st.warning("Tidak ada data yang sesuai dengan filter.")

st.divider()


# ==========================================
# 7. AGREGASI BERDASARKAN FILTER
# ==========================================

magnitude_filtered = (
    filtered.groupby("magnitude_category")
    .size()
    .reset_index(name="total_events")
)

depth_filtered = (
    filtered.groupby("depth_category")
    .agg(
        total_events=("id", "count"),
        average_magnitude=("magnitude", "mean")
    )
    .reset_index()
)

depth_filtered["average_magnitude"] = (
    depth_filtered["average_magnitude"].round(2)
)


# ==========================================
# 8. GRAFIK MAGNITUDO
# ==========================================

col_left, col_right = st.columns(2)

with col_left:

    st.subheader("Events by Magnitude Category")

    fig_magnitude = px.bar(
        magnitude_filtered,
        x="magnitude_category",
        y="total_events",
        color="magnitude_category",
        text="total_events",
        category_orders={
            "magnitude_category": [
                "Minor",
                "Light",
                "Moderate",
                "Strong"
            ]
        },
        color_discrete_map={
            "Minor": "#22C55E",
            "Light": "#EAB308",
            "Moderate": "#F97316",
            "Strong": "#EF4444"
        },
        labels={
            "magnitude_category": "Magnitude Category",
            "total_events": "Total Events"
        }
    )

    st.plotly_chart(
        fig_magnitude,
        use_container_width=True
    )


# ==========================================
# 9. GRAFIK DISTRIBUSI KEDALAMAN
# PENGEMBANGAN TUGAS INDIVIDU
# ==========================================

with col_right:

    st.subheader("Earthquake Depth Distribution")

    fig_depth = px.bar(
        depth_filtered,
        x="depth_category",
        y="total_events",
        color="depth_category",
        text="total_events",
        hover_data=["average_magnitude"],
        category_orders={
            "depth_category": [
                "Shallow",
                "Intermediate",
                "Deep",
                "Unknown"
            ]
        },
        color_discrete_map={
            "Shallow": "#22C55E",
            "Intermediate": "#F59E0B",
            "Deep": "#EF4444",
            "Unknown": "#9CA3AF"
        },
        labels={
            "depth_category": "Depth Category",
            "total_events": "Total Events",
            "average_magnitude": "Average Magnitude"
        }
    )

    st.plotly_chart(
        fig_depth,
        use_container_width=True
    )


# ==========================================
# 10. HISTOGRAM KEDALAMAN
# ==========================================

st.subheader("Depth Histogram")

if not filtered.empty:

    fig_histogram = px.histogram(
        filtered,
        x="depth_km",
        color="depth_category",
        nbins=20,
        labels={
            "depth_km": "Depth (km)",
            "depth_category": "Depth Category"
        }
    )

    st.plotly_chart(
        fig_histogram,
        use_container_width=True
    )


# ==========================================
# 11. PETA PERSEBARAN GEMPA
# ==========================================

st.subheader("Earthquake Epicenter Map")

if not filtered.empty:

    map_data = filtered.rename(
        columns={
            "latitude": "lat",
            "longitude": "lon"
        }
    )

    st.map(
        map_data[["lat", "lon"]]
    )

else:
    st.info("Tidak ada lokasi yang dapat ditampilkan.")

st.divider()


# ==========================================
# 12. HASIL AGREGASI PYSPARK
# ==========================================

st.subheader("PySpark Summary — Latest ETL Batch")

st.caption(
    "Ringkasan hasil ETL terakhir. "
    "Data ini tidak dipengaruhi filter dashboard."
)

summary_left, summary_right = st.columns(2)

with summary_left:

    st.markdown("**Magnitude Summary**")

    st.dataframe(
        df_summary,
        use_container_width=True
    )

with summary_right:

    st.markdown("**Depth Summary**")

    st.dataframe(
        df_depth_summary,
        use_container_width=True
    )


# ==========================================
# 13. TABEL DATA GEMPA
# ==========================================

st.subheader("Cleaned Earthquake Records")

st.dataframe(
    filtered,
    use_container_width=True
)


# ==========================================
# 14. FOOTER
# ==========================================

st.divider()

st.caption(
    "Data Source: USGS Earthquake API | "
    "Processing: PySpark | "
    "Database: Supabase PostgreSQL"
)
