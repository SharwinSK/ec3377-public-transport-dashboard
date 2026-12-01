import json
import re
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ============================================================
# EC3377 - SCENARIO 4
# PUBLIC TRANSPORT RELIABILITY INTERACTIVE DASHBOARD
# Uses the same approved visual designs as Figures 2, 3 and 4.
# ============================================================

st.set_page_config(
    page_title="Public Transport Reliability Dashboard",
    page_icon="🚌",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ------------------------------------------------------------
# LIGHT BLUE THEME + BLACK TEXT
# ------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp {
        background-color: #EAF5FC;
        color: #000000 !important;
    }
    html, body, [data-testid="stAppViewContainer"],
    [data-testid="stHeader"], [data-testid="stMarkdownContainer"],
    [data-testid="stWidgetLabel"], label, p, span, li,
    h1, h2, h3, h4, h5, h6 {
        color: #000000 !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #DCEFFC;
        border-right: 1px solid #B8D8EE;
    }
    div[data-testid="stMetric"] {
        background-color: #D9EEFB;
        border: 1px solid #B7D9EF;
        padding: 15px 16px;
        border-radius: 11px;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetric"] [data-testid="stMetricValue"],
    div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
        color: #000000 !important;
    }
    div.stButton > button, div.stDownloadButton > button {
        color: #000000 !important;
        background: #D5EAF8;
        border: 1px solid #9CC6E1;
    }
    div[data-testid="stDataFrame"] {
        background: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.title("🚌 Public Transport Reliability Dashboard")
st.write("Spot delay hotspots, understand passenger pressure, and explore routes that may need service attention.")

# ------------------------------------------------------------
# 1. LOAD AND PREPARE DATA
# ------------------------------------------------------------
DATA_FILE = "Scenario_04_Public_Transport_Cleaned.xlsx"

@st.cache_data
def load_data(file_path):
    data = pd.read_excel(file_path)
    required = [
        "Record_ID", "Date", "State", "District", "Route_ID", "Time_Period",
        "Passenger_Count", "Scheduled_Trips", "Completed_Trips", "Avg_Delay_Min",
        "Breakdown_Count", "Rainfall_mm", "Crowding_Index", "Satisfaction_Score",
        "Latitude", "Longitude"
    ]
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError(f"Missing required dataset columns: {missing}")

    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    numeric_columns = [
        "Passenger_Count", "Scheduled_Trips", "Completed_Trips", "Avg_Delay_Min",
        "Breakdown_Count", "Rainfall_mm", "Crowding_Index", "Satisfaction_Score",
        "Latitude", "Longitude"
    ]
    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data["Completion_Rate"] = np.where(
        data["Scheduled_Trips"] > 0,
        data["Completed_Trips"] / data["Scheduled_Trips"] * 100,
        np.nan
    )
    data["Service_Period"] = data["Time_Period"].map({
        "AM Peak": "Peak",
        "PM Peak": "Peak",
        "Midday": "Off-Peak",
        "Night": "Off-Peak"
    })
    return data

try:
    df = load_data(DATA_FILE)
except Exception as error:
    st.error(f"Unable to load the cleaned dataset: {error}")
    st.info("Keep dashboard.py and Scenario_04_Public_Transport_Cleaned.xlsx in the same folder.")
    st.stop()

# ------------------------------------------------------------
# 2. SIDEBAR FILTERS - SHARED BY ALL DASHBOARD CHARTS
# ------------------------------------------------------------
st.sidebar.title("Dashboard Filters")
st.sidebar.caption("These filters update all KPI cards and visualisations.")

period_options = ["Peak", "Off-Peak"]
state_options = sorted(df["State"].dropna().unique().tolist())
route_options = sorted(df["Route_ID"].dropna().unique().tolist())

if st.sidebar.button("Reset All Filters", use_container_width=True):
    for key in ["period_filter", "state_filter", "route_filter"]:
        st.session_state.pop(key, None)
    st.rerun()

selected_periods = st.sidebar.multiselect(
    "Service Period", period_options, default=period_options, key="period_filter"
)
selected_states = st.sidebar.multiselect(
    "State", state_options, default=state_options, key="state_filter"
)
selected_routes = st.sidebar.multiselect(
    "Route", route_options, default=route_options, key="route_filter"
)

filtered_df = df[
    df["Service_Period"].isin(selected_periods)
    & df["State"].isin(selected_states)
    & df["Route_ID"].isin(selected_routes)
].copy()

st.sidebar.divider()
st.sidebar.metric("Records Displayed", f"{len(filtered_df):,}")
st.sidebar.caption(f"Dataset total: {len(df):,} records")

period_text = ", ".join(selected_periods) if selected_periods else "None"

if len(selected_states) == len(state_options):
    state_text = f"All {len(state_options)} States"
elif len(selected_states) == 0:
    state_text = "None"
else:
    state_text = ", ".join(selected_states)

if len(selected_routes) == len(route_options):
    route_text = f"All {len(route_options)} Routes"
elif len(selected_routes) == 0:
    route_text = "None"
elif len(selected_routes) == 1:
    route_text = selected_routes[0]
else:
    route_text = f"{len(selected_routes)} Routes Selected"

active_filter_context = (
    f"Period: {period_text} | States: {state_text} | Routes: {route_text}"
)

if filtered_df.empty:
    st.warning("No records match these filters. Select at least one Service Period, State and Route.")
    st.stop()

# ------------------------------------------------------------
# 3. KPI CARDS
# ------------------------------------------------------------
st.subheader("Transport Performance Overview")
total_passengers = filtered_df["Passenger_Count"].sum()
average_delay = filtered_df["Avg_Delay_Min"].mean()
scheduled_total = filtered_df["Scheduled_Trips"].sum()
completed_total = filtered_df["Completed_Trips"].sum()
completion_rate = completed_total / scheduled_total * 100 if scheduled_total > 0 else np.nan
total_breakdowns = filtered_df["Breakdown_Count"].sum()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Passengers", f"{total_passengers:,.0f}")
k2.metric("Average Delay", f"{average_delay:.2f} min")
k3.metric("Completion Rate", f"{completion_rate:.2f}%" if pd.notna(completion_rate) else "N/A")
k4.metric("Total Breakdowns", f"{total_breakdowns:,.0f}")
st.divider()

# ------------------------------------------------------------
# 4. APPROVED FIGURE 3 DESIGN - DELAY BY TIME PERIOD
# Same overall/state selector, title, high/medium/low colors and legend.
# Rebuilt from filtered_df so the dashboard filters update this visual.
# ------------------------------------------------------------
period_order = ["AM Peak", "Midday", "PM Peak", "Night"]

def make_period_summary(source_df):
    summary = source_df.groupby("Time_Period", as_index=False).agg(
        Average_Delay=("Avg_Delay_Min", "mean"),
        Average_Passengers=("Passenger_Count", "mean"),
        Average_Crowding=("Crowding_Index", "mean")
    )
    summary["Time_Period"] = pd.Categorical(
        summary["Time_Period"], categories=period_order, ordered=True
    )
    return summary.sort_values("Time_Period")


def build_figure3(source_df, filter_context):
    # The selected dashboard State filters restrict which State choices appear here.
    bar_views = [("Overall", source_df)]
    for state_name in sorted(source_df["State"].dropna().unique()):
        state_data = source_df[source_df["State"] == state_name]
        if not state_data.empty:
            bar_views.append((state_name, state_data))

    fig = go.Figure()
    for view_index, (view_name, view_df) in enumerate(bar_views):
        summary = make_period_summary(view_df)
        if summary.empty:
            delays = np.array([])
        else:
            delays = summary["Average_Delay"].astype(float).to_numpy()

        if len(delays):
            low_cutoff = float(np.nanquantile(delays, 1 / 3))
            high_cutoff = float(np.nanquantile(delays, 2 / 3))
            bar_colors = [
                "#D9534F" if value > high_cutoff
                else "#F4C542" if value > low_cutoff
                else "#2E8B57"
                for value in delays
            ]
        else:
            bar_colors = []

        fig.add_trace(go.Bar(
            x=summary["Time_Period"].astype(str),
            y=delays,
            name=view_name,
            marker_color=bar_colors,
            text=[f"{value:.2f} min" for value in delays],
            textposition="outside",
            customdata=np.column_stack([
                summary["Average_Passengers"], summary["Average_Crowding"]
            ]) if len(summary) else np.empty((0, 2)),
            hovertemplate=(
                "<b>%{x}</b><br>Average Delay: %{y:.2f} minutes<br>"
                "Average Passenger Count: %{customdata[0]:.2f}<br>"
                "Average Crowding Index: %{customdata[1]:.2f}<extra></extra>"
            ),
            showlegend=False,
            visible=(view_index == 0)
        ))

    for legend_name, legend_color in [
        ("High", "#D9534F"), ("Medium", "#F4C542"), ("Low", "#2E8B57")
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers",
            marker={"size": 11, "color": legend_color, "symbol": "square"},
            name=legend_name, hoverinfo="skip", showlegend=True
        ))

    buttons = []
    for view_index, (view_name, _) in enumerate(bar_views):
        visibility = [i == view_index for i in range(len(bar_views))] + [True, True, True]
        buttons.append({
            "label": view_name,
            "method": "update",
            "args": [
                {"visible": visibility},
                {"title": {
                    "text": (
                        f"Average Delay by Time Period – {view_name}"
                    ),
                    "x": 0.5, "xanchor": "center", "y": 0.97,
                    "font": {"size": 18, "color": "#000000"}
                }}
            ]
        })

    fig.update_layout(
        title={
            "text": (
                "Average Delay by Time Period – Overall"
            ),
            "x": 0.5, "xanchor": "center", "y": 0.97,
            "font": {"size": 18, "color": "#000000"}
        },
        template="plotly_white",
        paper_bgcolor="#EAF5FC", plot_bgcolor="#FFFFFF",
        font={"color": "#000000"},
        height=570,
        showlegend=True,
        legend={"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center", "font": {"color": "#000000"}},
        xaxis={
            "title": {"text": "Time Period", "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 12},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222"
        },
        yaxis={
            "title": {"text": "Average Delay (Minutes)", "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 12},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222",
            "rangemode": "tozero"
        },
        margin={"l": 70, "r": 40, "t": 165, "b": 120},
        updatemenus=[{
            "buttons": buttons, "direction": "down", "showactive": True,
            "x": 0.01, "xanchor": "left", "y": 1.14, "yanchor": "top"
        }],
        annotations=[{
            "text": "Choose Overall or a State:", "xref": "paper", "yref": "paper",
            "x": 0.01, "y": 1.22, "showarrow": False, "xanchor": "left",
            "font": {"color": "#000000"}
        }]
    )
    return fig

# ------------------------------------------------------------
# 5. ROUTE PERFORMANCE VIEW (additional approved dashboard view)
# ------------------------------------------------------------
def build_route_performance(source_df):
    route_summary = source_df.groupby("Route_ID", as_index=False).agg(
        Average_Delay=("Avg_Delay_Min", "mean"),
        Total_Passengers=("Passenger_Count", "sum"),
        Scheduled_Trips=("Scheduled_Trips", "sum"),
        Completed_Trips=("Completed_Trips", "sum"),
        Total_Breakdowns=("Breakdown_Count", "sum")
    )
    route_summary["Completion_Rate"] = np.where(
        route_summary["Scheduled_Trips"] > 0,
        route_summary["Completed_Trips"] / route_summary["Scheduled_Trips"] * 100,
        np.nan
    )
    route_summary = route_summary.sort_values("Average_Delay", ascending=True)
    fig = px.bar(
        route_summary, x="Average_Delay", y="Route_ID", orientation="h",
        color="Average_Delay", color_continuous_scale="RdYlGn_r",
        hover_data={
            "Total_Passengers": ":,.0f", "Completion_Rate": ":.2f",
            "Total_Breakdowns": ":,.0f", "Average_Delay": ":.2f"
        },
        labels={
            "Average_Delay": "Average Delay (Minutes)", "Route_ID": "Route",
            "Total_Passengers": "Total Passengers", "Completion_Rate": "Completion Rate (%)",
            "Total_Breakdowns": "Total Breakdowns"
        },
        title=None
    )
    fig.update_layout(
        template="plotly_white", paper_bgcolor="#EAF5FC", plot_bgcolor="#FFFFFF",
        font={"color": "#000000"},
        title={"font": {"color": "#000000", "size": 19}, "x": 0.5, "xanchor": "center"},
        height=max(570, min(850, 27 * len(route_summary))),
        xaxis={
            "title": {"text": "Average Delay (Minutes)", "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 11},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222"
        },
        yaxis={
            "title": {"text": "Route", "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 11},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222"
        },
        coloraxis_colorbar={"tickfont": {"color": "#000000"}, "title": {"font": {"color": "#000000"}}}
    )
    return fig

# First dashboard row: approved Figure 3 logic and route performance.
st.subheader("1. Average Delay by Time Period")
st.plotly_chart(build_figure3(filtered_df, active_filter_context), use_container_width=True, key="dashboard_figure3", theme=None)
st.divider()
st.subheader("2. Route Performance Comparison")
st.plotly_chart(build_route_performance(filtered_df), use_container_width=True, key="dashboard_route_performance", theme=None)
st.divider()

# ------------------------------------------------------------
# 6. APPROVED FIGURE 2 DESIGN - SEVEN-OPTION MULTIVARIATE BUBBLE CHART
# Same seven combinations, labels, Viridis scale, title and dropdown.
# ------------------------------------------------------------
bubble_options = [
    {"name": "1. Passenger Demand and Crowding", "x": "Passenger_Count", "y": "Crowding_Index", "size": "Avg_Delay_Min", "color": "Breakdown_Count", "x_label": "Passenger Count", "y_label": "Crowding Index", "size_label": "Average Delay (Minutes)", "color_label": "Breakdown Count"},
    {"name": "2. Operational Problems", "x": "Avg_Delay_Min", "y": "Breakdown_Count", "size": "Completed_Trips", "color": "Completion_Rate", "x_label": "Average Delay (Minutes)", "y_label": "Breakdown Count", "size_label": "Completed Trips", "color_label": "Completion Rate (%)"},
    {"name": "3. Weather and Reliability", "x": "Rainfall_mm", "y": "Avg_Delay_Min", "size": "Breakdown_Count", "color": "Completion_Rate", "x_label": "Rainfall (mm)", "y_label": "Average Delay (Minutes)", "size_label": "Breakdown Count", "color_label": "Completion Rate (%)"},
    {"name": "4. Passenger Experience", "x": "Passenger_Count", "y": "Satisfaction_Score", "size": "Crowding_Index", "color": "Avg_Delay_Min", "x_label": "Passenger Count", "y_label": "Satisfaction Score", "size_label": "Crowding Index", "color_label": "Average Delay (Minutes)"},
    {"name": "5. Overall Reliability", "x": "Avg_Delay_Min", "y": "Completion_Rate", "size": "Breakdown_Count", "color": "Satisfaction_Score", "x_label": "Average Delay (Minutes)", "y_label": "Completion Rate (%)", "size_label": "Breakdown Count", "color_label": "Satisfaction Score"},
    {"name": "6. Demand and Reliability", "x": "Passenger_Count", "y": "Avg_Delay_Min", "size": "Crowding_Index", "color": "Breakdown_Count", "x_label": "Passenger Count", "y_label": "Average Delay (Minutes)", "size_label": "Crowding Index", "color_label": "Breakdown Count"},
    {"name": "7. Complete Transport Performance", "x": "Passenger_Count", "y": "Avg_Delay_Min", "size": "Crowding_Index", "color": "Satisfaction_Score", "x_label": "Passenger Count", "y_label": "Average Delay (Minutes)", "size_label": "Crowding Index", "color_label": "Satisfaction Score"}
]

friendly_labels = {
    "Record_ID": "Record ID", "Route_ID": "Route", "State": "State",
    "District": "District", "Time_Period": "Time Period",
    "Passenger_Count": "Passenger Count", "Scheduled_Trips": "Scheduled Trips",
    "Completed_Trips": "Completed Trips", "Avg_Delay_Min": "Average Delay (Minutes)",
    "Breakdown_Count": "Breakdown Count", "Rainfall_mm": "Rainfall (mm)",
    "Crowding_Index": "Crowding Index", "Satisfaction_Score": "Satisfaction Score",
    "Completion_Rate": "Completion Rate (%)"
}


def build_figure2(source_df, filter_context):
    fig = go.Figure()
    traces_per_option = []
    hover_columns = list(friendly_labels.keys())

    for option_index, option in enumerate(bubble_options):
        temp = px.scatter(
            source_df, x=option["x"], y=option["y"], size=option["size"],
            color=option["color"], hover_name="Route_ID", hover_data=hover_columns,
            labels=friendly_labels, size_max=22, color_continuous_scale="Viridis"
        )
        traces_per_option.append(len(temp.data))
        for trace in temp.data:
            trace.visible = (option_index == 0)
            trace.showlegend = False
            trace.marker.opacity = 0.78
            trace.marker.line = {"width": 0.7, "color": "white"}
            trace.hoverlabel = {"font": {"color": "#000000"}}
            fig.add_trace(trace)

    buttons = []
    for option_index, option in enumerate(bubble_options):
        visible = []
        for group_index, trace_count in enumerate(traces_per_option):
            visible.extend([group_index == option_index] * trace_count)
        buttons.append({
            "label": option["name"], "method": "update",
            "args": [
                {"visible": visible},
                {
                    "title": {
                        "text": option["name"],
                        "x": 0.5, "xanchor": "center", "y": 0.97
                    },
                    "xaxis": {
                        "title": {"text": option["x_label"], "font": {"color": "#000000", "size": 14}},
                        "tickfont": {"color": "#000000", "size": 11},
                        "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
                        "showline": True, "linecolor": "#222222"
                    },
                    "yaxis": {
                        "title": {"text": option["y_label"], "font": {"color": "#000000", "size": 14}},
                        "tickfont": {"color": "#000000", "size": 11},
                        "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
                        "showline": True, "linecolor": "#222222"
                    }
                }
            ]
        })

    fig.update_layout(
        title={
            "text": bubble_options[0]["name"],
            "x": 0.5, "xanchor": "center", "y": 0.97,
            "font": {"size": 18, "color": "#000000"}
        },
        template="plotly_white", paper_bgcolor="#EAF5FC", plot_bgcolor="#FFFFFF",
        font={"color": "#000000"},
        xaxis={
            "title": {"text": bubble_options[0]["x_label"], "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 11},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222"
        },
        yaxis={
            "title": {"text": bubble_options[0]["y_label"], "font": {"color": "#000000", "size": 14}},
            "tickfont": {"color": "#000000", "size": 11},
            "showgrid": False, "zeroline": False, "gridcolor": "rgba(0,0,0,0)",
            "showline": True, "linecolor": "#222222"
        },
        height=720, hovermode="closest",
        margin={"l": 95, "r": 85, "t": 205, "b": 100},
        updatemenus=[{
            "buttons": buttons, "direction": "down", "showactive": True,
            "x": 0.0, "xanchor": "left", "y": 1.16, "yanchor": "top"
        }],
        annotations=[{
            "text": "Choose an analysis view:", "xref": "paper", "yref": "paper",
            "x": 0, "y": 1.24, "showarrow": False, "xanchor": "left",
            "font": {"color": "#000000"}
        }]
    )
    return fig

st.subheader("3. Multivariate Visual")
st.plotly_chart(build_figure2(filtered_df, active_filter_context), use_container_width=True, key="dashboard_figure2", theme=None)
st.divider()

# ------------------------------------------------------------
# 7. APPROVED FIGURE 4 DESIGN - SEVEN-MEASURE MALAYSIA CHOROPLETH
# Same state-name overlay, 7 measurement dropdowns and metric-specific
# State + Route hover information. All results use filtered_df.
# ------------------------------------------------------------
GEOJSON_URL = (
    "https://raw.githubusercontent.com/atifmustaffa/"
    "malaysia-geojson/master/malaysia.state.min.geojson"
)
GEOJSON_FILE = "malaysia_state_boundaries.geojson"

@st.cache_data(show_spinner="Loading Malaysia State boundaries...")
def load_malaysia_geojson():
    geojson_path = Path(GEOJSON_FILE)
    if not geojson_path.exists():
        try:
            urllib.request.urlretrieve(GEOJSON_URL, geojson_path)
        except Exception as error:
            raise RuntimeError(
                "Unable to download Malaysia State boundaries. Check your connection "
                f"or place {GEOJSON_FILE} in the dashboard folder. Details: {error}"
            )
    with open(geojson_path, "r", encoding="utf-8") as file:
        return json.load(file)


def normalise_state(value):
    value = str(value).strip().lower()
    value = value.replace("&", "and")
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    aliases = {
        "pulau pinang": "penang",
        "pinang": "penang",
        "penang": "penang",
        "johore": "johor",
        "johor darul tazim": "johor",
        "melaka": "melaka",
        "malacca": "melaka",
        "negeri sembilan": "negeri sembilan",
        "pahang darul makmur": "pahang",
        "pahang": "pahang",
        "perak darul ridzuan": "perak",
        "perak": "perak",
        "selangor darul ehsan": "selangor",
        "selangor": "selangor",
        "wilayah persekutuan kuala lumpur": "kuala lumpur",
        "w p kuala lumpur": "kuala lumpur",
        "federal territory of kuala lumpur": "kuala lumpur",
        "wp kuala lumpur": "kuala lumpur",
        "kuala lumpur": "kuala lumpur"
    }
    return aliases.get(value, value)


def polygon_centroid_coordinates(geometry):
    coords = geometry.get("coordinates", [])
    geom_type = geometry.get("type", "")
    rings = coords[:1] if geom_type == "Polygon" else ([polygon[0] for polygon in coords if polygon] if geom_type == "MultiPolygon" else [])
    points = [point for ring in rings for point in ring]
    if not points:
        return None
    return float(np.mean([point[0] for point in points])), float(np.mean([point[1] for point in points]))


def build_figure4(source_df, geojson, filter_context):
    features = geojson.get("features", [])
    if not features:
        raise ValueError("The Malaysia GeoJSON contains no geographic features.")

    # Check properties across every feature, because some GeoJSON files
    # may omit a property from the first feature. One matching State is
    # sufficient when the dashboard is filtered to a single State.
    candidate_properties = sorted({
        key
        for feature in features
        for key in feature.get("properties", {}).keys()
    })
    dataset_state_names = {
        normalise_state(value) for value in source_df["State"].dropna().unique()
    }

    property_scores = {}
    for property_name in candidate_properties:
        geo_names = {
            normalise_state(feature.get("properties", {}).get(property_name, ""))
            for feature in features
            if feature.get("properties", {}).get(property_name) not in (None, "")
        }
        property_scores[property_name] = len(geo_names.intersection(dataset_state_names))

    state_property = max(property_scores, key=property_scores.get) if property_scores else None

    # Prefer common state-name fields when their match score is tied.
    preferred_fields = [
        "state_name", "name", "state", "STATE_NAME", "NAME_1"
    ]
    if state_property is not None:
        best_score = property_scores[state_property]
        for preferred in preferred_fields:
            if preferred in property_scores and property_scores[preferred] == best_score:
                state_property = preferred
                break

    if state_property is None or property_scores.get(state_property, 0) == 0:
        raise ValueError(
            "Could not match the selected dataset State names to any GeoJSON property. "
            f"Properties available: {candidate_properties}. "
            f"Selected dataset States: {sorted(dataset_state_names)}. "
            "Check the State names in the boundary file."
        )

    state_map = source_df.groupby("State").agg(
        Record_Count=("Record_ID", "count"),
        Average_Delay=("Avg_Delay_Min", "mean"),
        Total_Passengers=("Passenger_Count", "sum"),
        Total_Breakdowns=("Breakdown_Count", "sum"),
        Average_Satisfaction=("Satisfaction_Score", "mean"),
        Average_Rainfall=("Rainfall_mm", "mean"),
        Scheduled_Trips=("Scheduled_Trips", "sum"),
        Completed_Trips=("Completed_Trips", "sum")
    ).reset_index()
    state_map["Completion_Rate"] = np.where(
        state_map["Scheduled_Trips"] > 0,
        state_map["Completed_Trips"] / state_map["Scheduled_Trips"] * 100,
        np.nan
    )
    state_map["Breakdown_Rate"] = np.where(
        state_map["Scheduled_Trips"] > 0,
        state_map["Total_Breakdowns"] / state_map["Scheduled_Trips"] * 100,
        np.nan
    )
    state_map["State_Key"] = state_map["State"].map(normalise_state)

    map_rows = []
    for feature in features:
        geo_name = feature.get("properties", {}).get(state_property)
        if geo_name is None:
            continue
        match = state_map[state_map["State_Key"] == normalise_state(geo_name)]
        if not match.empty:
            row = match.iloc[0].to_dict()
            row["Geo_State"] = str(geo_name)
        else:
            row = {
                "Geo_State": str(geo_name), "State": str(geo_name), "Record_Count": 0,
                "Average_Delay": np.nan, "Total_Passengers": np.nan,
                "Total_Breakdowns": np.nan, "Average_Satisfaction": np.nan,
                "Average_Rainfall": np.nan, "Completion_Rate": np.nan,
                "Breakdown_Rate": np.nan
            }
        map_rows.append(row)
    map_df = pd.DataFrame(map_rows)

    route_state = source_df.groupby(["State", "Route_ID"]).agg(
        Route_Average_Delay=("Avg_Delay_Min", "mean"),
        Route_Passengers=("Passenger_Count", "sum"),
        Route_Breakdowns=("Breakdown_Count", "sum"),
        Route_Average_Satisfaction=("Satisfaction_Score", "mean"),
        Route_Average_Rainfall=("Rainfall_mm", "mean"),
        Route_Scheduled=("Scheduled_Trips", "sum"),
        Route_Completed=("Completed_Trips", "sum")
    ).reset_index()
    route_state["Route_Completion_Rate"] = np.where(
        route_state["Route_Scheduled"] > 0,
        route_state["Route_Completed"] / route_state["Route_Scheduled"] * 100,
        np.nan
    )
    route_state["Route_Breakdown_Rate"] = np.where(
        route_state["Route_Scheduled"] > 0,
        route_state["Route_Breakdowns"] / route_state["Route_Scheduled"] * 100,
        np.nan
    )

    route_metric_definitions = {
        "Average_Delay": ("Average Delay", "minutes", "Route_Average_Delay", ".2f"),
        "Total_Passengers": ("Total Passengers", "passengers", "Route_Passengers", ",.0f"),
        "Total_Breakdowns": ("Total Breakdowns", "breakdowns", "Route_Breakdowns", ",.0f"),
        "Completion_Rate": ("Completion Rate", "%", "Route_Completion_Rate", ".2f"),
        "Average_Satisfaction": ("Average Satisfaction Score", "score", "Route_Average_Satisfaction", ".2f"),
        "Average_Rainfall": ("Average Rainfall", "mm", "Route_Average_Rainfall", ".2f"),
        "Breakdown_Rate": ("Breakdown Rate", "per 100 scheduled trips", "Route_Breakdown_Rate", ".2f")
    }
    route_details_by_measure = {}
    for metric_column, (_, unit, route_column, number_format) in route_metric_definitions.items():
        state_details = {}
        for state_name, group in route_state.groupby("State"):
            group = group.sort_values(route_column, ascending=False)
            lines = []
            for _, route in group.iterrows():
                value = route[route_column]
                formatted = "No data" if pd.isna(value) else format(value, number_format)
                lines.append(f'{route["Route_ID"]}: {formatted} {unit}')
            state_details[normalise_state(state_name)] = "<br>".join(lines)
        route_details_by_measure[metric_column] = state_details

    measurements = [
        {"label": "1. Average Delay (minutes)", "column": "Average_Delay", "colorbar": "Average Delay (minutes)", "format": ".2f"},
        {"label": "2. Total Passenger Count", "column": "Total_Passengers", "colorbar": "Total Passengers", "format": ",.0f"},
        {"label": "3. Total Breakdown Count", "column": "Total_Breakdowns", "colorbar": "Total Breakdowns", "format": ",.0f"},
        {"label": "4. Average Completion Rate (%)", "column": "Completion_Rate", "colorbar": "Completion Rate (%)", "format": ".2f"},
        {"label": "5. Average Satisfaction Score", "column": "Average_Satisfaction", "colorbar": "Satisfaction Score", "format": ".2f"},
        {"label": "6. Average Rainfall (mm)", "column": "Average_Rainfall", "colorbar": "Average Rainfall (mm)", "format": ".2f"},
        {"label": "7. Breakdown Rate (per 100 scheduled trips)", "column": "Breakdown_Rate", "colorbar": "Breakdowns per 100 scheduled trips", "format": ".2f"}
    ]

    fig = go.Figure()
    for index, measure in enumerate(measurements):
        selected_routes = map_df["Geo_State"].map(
            lambda name: route_details_by_measure[measure["column"]].get(normalise_state(name), "No route records")
        )
        customdata = np.column_stack([map_df["Record_Count"].fillna(0), selected_routes])
        colorscale = "YlOrRd" if measure["column"] in [
            "Average_Delay", "Total_Breakdowns", "Total_Passengers", "Average_Rainfall", "Breakdown_Rate"
        ] else "YlGn"
        fig.add_trace(go.Choropleth(
            geojson=geojson,
            locations=map_df["Geo_State"],
            z=map_df[measure["column"]],
            featureidkey=f"properties.{state_property}",
            colorscale=colorscale,
            marker_line_color="white", marker_line_width=0.7,
            colorbar_title=measure["colorbar"],
            customdata=customdata,
            hovertemplate=(
                "<b>%{location}</b><br>" + measure["colorbar"] + ": %{z:" + measure["format"] + "}<br>"
                + "Records in this State: %{customdata[0]}<br>"
                + "Route-level " + measure["colorbar"] + ":<br>%{customdata[1]}<extra></extra>"
            ),
            visible=(index == 0), marker_opacity=0.85
        ))

    label_lons, label_lats, label_names = [], [], []
    for feature in features:
        geo_name = feature.get("properties", {}).get(state_property)
        centroid = polygon_centroid_coordinates(feature.get("geometry", {}))
        if geo_name is not None and centroid is not None:
            label_names.append(str(geo_name))
            label_lons.append(centroid[0])
            label_lats.append(centroid[1])

    # Permanent State-name overlay, retained when the measurement changes.
    fig.add_trace(go.Scattergeo(
        lon=label_lons, lat=label_lats, text=label_names, mode="text",
        textfont={"size": 9, "color": "#000000"},
        hoverinfo="skip", showlegend=False, name="State names"
    ))

    buttons = []
    for index, measure in enumerate(measurements):
        buttons.append({
            "label": measure["label"], "method": "update",
            "args": [
                {"visible": [i == index for i in range(len(measurements))] + [True]},
                {"title": {
                    "text": (
                        measure["label"]
                    ),
                    "x": 0.5, "xanchor": "center", "y": 0.97,
                    "font": {"size": 18, "color": "#000000"}
                }}
            ]
        })

    fig.update_layout(
        title={
            "text": (
                measurements[0]["label"]
            ),
            "x": 0.5, "xanchor": "center", "y": 0.97,
            "font": {"size": 18, "color": "#000000"}
        },
        template="plotly_white", paper_bgcolor="#EAF5FC", plot_bgcolor="#FFFFFF",
        font={"color": "#000000"}, height=760,
        geo={
            "fitbounds": "locations", "visible": True,
            "showland": True, "landcolor": "#E6E6E6",
            "showocean": True, "oceancolor": "#F4F8FB",
            "showlakes": True, "showframe": False, "bgcolor": "#FFFFFF"
        },
        updatemenus=[{
            "buttons": buttons, "direction": "down", "showactive": True,
            "x": 0.01, "xanchor": "left", "y": 1.14, "yanchor": "top"
        }],
        margin={"l": 10, "r": 10, "t": 150, "b": 20}
    )
    return fig

st.subheader("4. Geographic Visual")
try:
    geojson_data = load_malaysia_geojson()
    fig_map = build_figure4(filtered_df, geojson_data, active_filter_context)
    st.plotly_chart(fig_map, use_container_width=True, key="dashboard_figure4", theme=None)
except Exception as error:
    st.error(f"Unable to display the geographic performance map: {error}")
    st.info("The other dashboard charts remain available. Check the Malaysia State GeoJSON boundary file.")

