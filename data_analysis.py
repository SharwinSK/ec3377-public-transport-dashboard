import pandas as pd
import numpy as np
from pathlib import Path
import json
import urllib.request
import plotly.express as px
import plotly.graph_objects as go

# ============================================================
# EC3377 - SCENARIO 4: PUBLIC TRANSPORT RELIABILITY
# Complete data analysis and visualisation script
# ============================================================

# Keep this script in the same folder as the cleaned Excel file.
DATA_FILE = "Scenario_04_Public_Transport_Cleaned.xlsx"

# ------------------------------------------------------------
# 1. LOAD DATA
# ------------------------------------------------------------

df = pd.read_excel(DATA_FILE)

required_columns = [
    "Record_ID", "Date", "State", "District", "Route_ID",
    "Time_Period", "Passenger_Count", "Scheduled_Trips",
    "Completed_Trips", "Avg_Delay_Min", "Breakdown_Count",
    "Rainfall_mm", "Crowding_Index", "Satisfaction_Score",
    "Latitude", "Longitude"
]

missing_columns = [col for col in required_columns if col not in df.columns]
if missing_columns:
    raise ValueError(f"Missing required columns: {missing_columns}")

df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

numeric_columns = [
    "Passenger_Count", "Scheduled_Trips", "Completed_Trips",
    "Avg_Delay_Min", "Breakdown_Count", "Rainfall_mm",
    "Crowding_Index", "Satisfaction_Score", "Latitude", "Longitude"
]
for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Derived record-level completion rate, used in the multivariate chart.
df["Completion_Rate"] = np.where(
    df["Scheduled_Trips"] > 0,
    df["Completed_Trips"] / df["Scheduled_Trips"] * 100,
    np.nan
)

print("\n================ DATASET OVERVIEW ================")
print("Dataset shape:", df.shape)
print("\nColumns:")
print(df.columns.tolist())
print("\nDataset information:")
print(df.info())
print("\nMissing values:")
print(df.isnull().sum())
print("\nTotal missing values:", int(df.isnull().sum().sum()))
print("\nExact duplicate rows:", int(df.duplicated().sum()))
print("Duplicate Record_ID values:", int(df["Record_ID"].duplicated().sum()))
print("Date range:", df["Date"].min(), "to", df["Date"].max())

print("\n================ DESCRIPTIVE STATISTICS ================")
print(df.describe().round(2))

# ------------------------------------------------------------
# 2. OVERALL PERFORMANCE AND GROUPED ANALYSIS
# ------------------------------------------------------------

scheduled_total = df["Scheduled_Trips"].sum()
completed_total = df["Completed_Trips"].sum()
overall_completion_rate = (
    completed_total / scheduled_total * 100 if scheduled_total else np.nan
)
overall_breakdown_rate = (
    df["Breakdown_Count"].sum() / scheduled_total * 100
    if scheduled_total else np.nan
)

print("\n================ OVERALL PERFORMANCE ================")
print("Total passengers:", f'{df["Passenger_Count"].sum():,.0f}')
print("Total scheduled trips:", f'{scheduled_total:,.0f}')
print("Total completed trips:", f'{completed_total:,.0f}')
print("Total breakdowns:", f'{df["Breakdown_Count"].sum():,.0f}')
print("Average delay:", round(df["Avg_Delay_Min"].mean(), 2), "minutes")
print("Weighted completion rate:", round(overall_completion_rate, 2), "%")
print("Breakdown rate per 100 scheduled trips:", round(overall_breakdown_rate, 2))

period_order = ["AM Peak", "Midday", "PM Peak", "Night"]

period_analysis = df.groupby("Time_Period").agg(
    Average_Passengers=("Passenger_Count", "mean"),
    Average_Delay=("Avg_Delay_Min", "mean"),
    Average_Crowding=("Crowding_Index", "mean"),
    Average_Satisfaction=("Satisfaction_Score", "mean"),
    Scheduled_Trips=("Scheduled_Trips", "sum"),
    Completed_Trips=("Completed_Trips", "sum")
)
period_analysis["Completion_Rate"] = (
    period_analysis["Completed_Trips"] /
    period_analysis["Scheduled_Trips"] * 100
)
period_analysis = period_analysis.reindex(period_order).round(2)

print("\n================ PERFORMANCE BY TIME PERIOD ================")
print(period_analysis)

route_analysis = df.groupby("Route_ID").agg(
    Record_Count=("Record_ID", "count"),
    Total_Passengers=("Passenger_Count", "sum"),
    Average_Passengers=("Passenger_Count", "mean"),
    Average_Delay=("Avg_Delay_Min", "mean"),
    Total_Breakdowns=("Breakdown_Count", "sum"),
    Average_Crowding=("Crowding_Index", "mean"),
    Scheduled_Trips=("Scheduled_Trips", "sum"),
    Completed_Trips=("Completed_Trips", "sum")
)
route_analysis["Completion_Rate"] = (
    route_analysis["Completed_Trips"] /
    route_analysis["Scheduled_Trips"] * 100
)
route_analysis = route_analysis.sort_values("Average_Delay", ascending=False).round(2)

print("\n================ ROUTE PERFORMANCE ================")
print(route_analysis)

state_analysis = df.groupby("State").agg(
    Record_Count=("Record_ID", "count"),
    Total_Passengers=("Passenger_Count", "sum"),
    Average_Passengers=("Passenger_Count", "mean"),
    Average_Delay=("Avg_Delay_Min", "mean"),
    Total_Breakdowns=("Breakdown_Count", "sum"),
    Average_Crowding=("Crowding_Index", "mean"),
    Average_Satisfaction=("Satisfaction_Score", "mean"),
    Scheduled_Trips=("Scheduled_Trips", "sum"),
    Completed_Trips=("Completed_Trips", "sum")
)
state_analysis["Completion_Rate"] = (
    state_analysis["Completed_Trips"] /
    state_analysis["Scheduled_Trips"] * 100
)
state_analysis["Breakdown_Rate"] = (
    state_analysis["Total_Breakdowns"] /
    state_analysis["Scheduled_Trips"] * 100
)
state_analysis = state_analysis.sort_values("Average_Delay", ascending=False).round(2)

print("\n================ STATE PERFORMANCE ================")
print(state_analysis)

correlation_columns = [
    "Passenger_Count", "Avg_Delay_Min", "Breakdown_Count",
    "Rainfall_mm", "Crowding_Index", "Satisfaction_Score",
    "Completion_Rate"
]
correlation_matrix = df[correlation_columns].corr()
print("\n================ CORRELATIONS ================")
print(correlation_matrix.round(2))

# ------------------------------------------------------------
# 3. FIGURE 2 - INTERACTIVE MULTIVARIATE BUBBLE CHART
# Seven dropdown views agreed with the user.
# Each view encodes X, Y, bubble size and bubble colour.
# Other variables are available in the hover information.
# ------------------------------------------------------------

bubble_options = [
    {
        "name": "1. Passenger Demand and Crowding",
        "x": "Passenger_Count", "y": "Crowding_Index",
        "size": "Avg_Delay_Min", "color": "Breakdown_Count",
        "x_label": "Passenger Count",
        "y_label": "Crowding Index",
        "size_label": "Average Delay (Minutes)",
        "color_label": "Breakdown Count"
    },
    {
        "name": "2. Operational Problems",
        "x": "Avg_Delay_Min", "y": "Breakdown_Count",
        "size": "Completed_Trips", "color": "Completion_Rate",
        "x_label": "Average Delay (Minutes)",
        "y_label": "Breakdown Count",
        "size_label": "Completed Trips",
        "color_label": "Completion Rate (%)"
    },
    {
        "name": "3. Weather and Reliability",
        "x": "Rainfall_mm", "y": "Avg_Delay_Min",
        "size": "Breakdown_Count", "color": "Completion_Rate",
        "x_label": "Rainfall (mm)",
        "y_label": "Average Delay (Minutes)",
        "size_label": "Breakdown Count",
        "color_label": "Completion Rate (%)"
    },
    {
        "name": "4. Passenger Experience",
        "x": "Passenger_Count", "y": "Satisfaction_Score",
        "size": "Crowding_Index", "color": "Avg_Delay_Min",
        "x_label": "Passenger Count",
        "y_label": "Satisfaction Score",
        "size_label": "Crowding Index",
        "color_label": "Average Delay (Minutes)"
    },
    {
        "name": "5. Overall Reliability",
        "x": "Avg_Delay_Min", "y": "Completion_Rate",
        "size": "Breakdown_Count", "color": "Satisfaction_Score",
        "x_label": "Average Delay (Minutes)",
        "y_label": "Completion Rate (%)",
        "size_label": "Breakdown Count",
        "color_label": "Satisfaction Score"
    },
    {
        "name": "6. Demand and Reliability",
        "x": "Passenger_Count", "y": "Avg_Delay_Min",
        "size": "Crowding_Index", "color": "Breakdown_Count",
        "x_label": "Passenger Count",
        "y_label": "Average Delay (Minutes)",
        "size_label": "Crowding Index",
        "color_label": "Breakdown Count"
    },
    {
        "name": "7. Complete Transport Performance",
        "x": "Passenger_Count", "y": "Avg_Delay_Min",
        "size": "Crowding_Index", "color": "Satisfaction_Score",
        "x_label": "Passenger Count",
        "y_label": "Average Delay (Minutes)",
        "size_label": "Crowding Index",
        "color_label": "Satisfaction Score"
    }
]

# Friendly labels for chart hover information (not raw Excel column names).
friendly_labels = {
    "Record_ID": "Record ID",
    "Route_ID": "Route",
    "State": "State",
    "District": "District",
    "Time_Period": "Time Period",
    "Passenger_Count": "Passenger Count",
    "Scheduled_Trips": "Scheduled Trips",
    "Completed_Trips": "Completed Trips",
    "Avg_Delay_Min": "Average Delay (Minutes)",
    "Breakdown_Count": "Breakdown Count",
    "Rainfall_mm": "Rainfall (mm)",
    "Crowding_Index": "Crowding Index",
    "Satisfaction_Score": "Satisfaction Score",
    "Completion_Rate": "Completion Rate (%)"
}

hover_columns = list(friendly_labels.keys())

fig2 = go.Figure()
traces_per_option = []

for option_index, option in enumerate(bubble_options):
    temp = px.scatter(
        df,
        x=option["x"],
        y=option["y"],
        size=option["size"],
        color=option["color"],
        hover_name="Route_ID",
        hover_data=hover_columns,
        labels=friendly_labels,
        size_max=22,
        color_continuous_scale="Viridis"
    )

    traces_per_option.append(len(temp.data))
    for trace in temp.data:
        trace.visible = (option_index == 0)
        trace.showlegend = False
        trace.marker.opacity = 0.78
        trace.marker.line = {"width": 0.7, "color": "white"}
        fig2.add_trace(trace)

dropdown_buttons = []
for option_index, option in enumerate(bubble_options):
    visible = []
    for group_index, trace_count in enumerate(traces_per_option):
        visible.extend([group_index == option_index] * trace_count)

    dropdown_buttons.append({
        "label": option["name"],
        "method": "update",
        "args": [
            {"visible": visible},
            {
                "title": {"text": "Figure 2: " + option["name"], "x": 0.5, "xanchor": "center", "y": 0.97},
                "xaxis": {"title": option["x_label"]},
                "yaxis": {"title": option["y_label"]}
            }
        ]
    })

fig2.update_layout(
    title={
        "text": "Figure 2: " + bubble_options[0]["name"],
        "x": 0.5, "xanchor": "center", "y": 0.97,
        "font": {"size": 22}
    },
    xaxis_title=bubble_options[0]["x_label"],
    yaxis_title=bubble_options[0]["y_label"],
    template="plotly_white",
    height=720,
    hovermode="closest",
    margin={"l": 75, "r": 75, "t": 190, "b": 80},
    updatemenus=[{
        "buttons": dropdown_buttons,
        "direction": "down",
        "showactive": True,
        "x": 0.0, "xanchor": "left",
        "y": 1.16, "yanchor": "top"
    }],
    annotations=[{
        "text": "Choose an analysis view:",
        "xref": "paper", "yref": "paper",
        "x": 0, "y": 1.24,
        "showarrow": False, "xanchor": "left"
    }]
)
fig2.write_html("Figure_2_Interactive_Bubble_Chart.html")
print("\nFigure 2 saved: Figure_2_Interactive_Bubble_Chart.html")

# ------------------------------------------------------------
# 4. FIGURE 3 - AVERAGE DELAY BY TIME PERIOD
# Overall/State selector with clear high/low delay colour legend.
# High delay = red; low delay = green.
# ------------------------------------------------------------

def make_period_summary(source_df):
    summary = (
        source_df.groupby("Time_Period", as_index=False)
        .agg(
            Average_Delay=("Avg_Delay_Min", "mean"),
            Average_Passengers=("Passenger_Count", "mean"),
            Average_Crowding=("Crowding_Index", "mean")
        )
    )
    summary["Time_Period"] = pd.Categorical(
        summary["Time_Period"],
        categories=period_order,
        ordered=True
    )
    return summary.sort_values("Time_Period")

bar_views = [("Overall", df)] + [
    (state_name, df[df["State"] == state_name])
    for state_name in sorted(df["State"].dropna().unique())
]

fig3 = go.Figure()

# One bar trace per Overall/State selection.
for view_index, (view_name, view_df) in enumerate(bar_views):
    summary = make_period_summary(view_df)
    delays = summary["Average_Delay"].astype(float).to_numpy()
    low_cutoff = float(np.nanquantile(delays, 1 / 3))
    high_cutoff = float(np.nanquantile(delays, 2 / 3))

    # Relative delay bands within the selected Overall/State view.
    # High = red, Medium = yellow, Low = green.
    bar_colors = [
        "#D9534F" if value > high_cutoff
        else "#F4C542" if value > low_cutoff
        else "#2E8B57"
        for value in delays
    ]

    fig3.add_trace(go.Bar(
        x=summary["Time_Period"].astype(str),
        y=delays,
        name=view_name,
        marker_color=bar_colors,
        text=[f"{value:.2f} min" for value in delays],
        textposition="outside",
        customdata=np.column_stack([
            summary["Average_Passengers"],
            summary["Average_Crowding"]
        ]),
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Average Delay: %{y:.2f} minutes<br>"
            "Average Passenger Count: %{customdata[0]:.2f}<br>"
            "Average Crowding Index: %{customdata[1]:.2f}"
            "<extra></extra>"
        ),
        showlegend=False,
        visible=(view_index == 0)
    ))

# Simple standardized legend: High, Medium and Low.
for legend_name, legend_color in [
    ("High", "#D9534F"),
    ("Medium", "#F4C542"),
    ("Low", "#2E8B57")
]:
    fig3.add_trace(go.Scatter(
        x=[None], y=[None], mode="markers",
        marker={"size": 11, "color": legend_color, "symbol": "square"},
        name=legend_name,
        hoverinfo="skip",
        showlegend=True
    ))

bar_buttons = []
for view_index, (view_name, _) in enumerate(bar_views):
    visibility = [i == view_index for i in range(len(bar_views))]
    visibility += [True, True, True]  # Keep High/Medium/Low legend visible.
    bar_buttons.append({
        "label": view_name,
        "method": "update",
        "args": [
            {"visible": visibility},
            {"title": {
                "text": f"Figure 3: Average Public Transport Delay by Time Period – {view_name}",
                "x": 0.5, "xanchor": "center", "y": 0.97
            }}
        ]
    })

fig3.update_layout(
    title={
        "text": "Figure 3: Average Public Transport Delay by Time Period – Overall",
        "x": 0.5, "xanchor": "center", "y": 0.97,
        "font": {"size": 22}
    },
    template="plotly_white",
    height=650,
    showlegend=True,
    legend={
        "orientation": "h",
        "y": -0.22,
        "x": 0.5,
        "xanchor": "center"
    },
    xaxis_title="Time Period",
    yaxis_title="Average Delay (Minutes)",
    yaxis_rangemode="tozero",
    margin={"l": 70, "r": 40, "t": 190, "b": 130},
    updatemenus=[{
        "buttons": bar_buttons,
        "direction": "down",
        "showactive": True,
        "x": 0.01, "xanchor": "left",
        "y": 1.15, "yanchor": "top"
    }],
    annotations=[{
        "text": "Choose Overall or a State:",
        "xref": "paper", "yref": "paper",
        "x": 0.01, "y": 1.23,
        "showarrow": False,
        "xanchor": "left"
    }]
)
fig3.write_html("Figure_3_Average_Delay_by_Period.html")

# PNG export is optional and requires Kaleido.
try:
    fig3.write_image("Figure_3_Average_Delay_by_Period.png", scale=2)
    print("Figure 3 saved: HTML and PNG")
except Exception as error:
    print("\\nPNG export was skipped because Kaleido is not available.")
    print("The interactive Figure 3 HTML file was saved successfully.")
    print("Install with: python -m pip install -U kaleido")
    print("Details:", error)

print("\\nFigure 3 overall comparison:")
print(make_period_summary(df).round(2).to_string(index=False))

# ------------------------------------------------------------

# 5. FIGURE 4 - MALAYSIA STATE CHOROPLETH
# State-level measures:
# 1 Average delay
# 2 Total passengers
# 3 Total breakdowns
# 4 Weighted completion rate
# 5 Average satisfaction
# 6 Average rainfall
# 7 Breakdowns per 100 scheduled trips
#
# Route-level details are included in hover information.
# State areas without dataset records remain grey/no-data.
# ------------------------------------------------------------

# Public Malaysia state boundary GeoJSON repository.
# The script downloads the boundary file on first run and saves
# a local copy so it can be reused without downloading again.
GEOJSON_URL = (
    "https://raw.githubusercontent.com/atifmustaffa/"
    "malaysia-geojson/master/malaysia.state.min.geojson"
)
GEOJSON_FILE = "malaysia_state_boundaries.geojson"

def load_malaysia_geojson():
    geojson_path = Path(GEOJSON_FILE)
    if not geojson_path.exists():
        print("\nDownloading Malaysia state boundary GeoJSON...")
        try:
            urllib.request.urlretrieve(GEOJSON_URL, geojson_path)
        except Exception as error:
            raise RuntimeError(
                "Could not download the Malaysia state boundary file. "
                "Check your internet connection or place "
                f"'{GEOJSON_FILE}' in this folder. Details: {error}"
            )
    with open(geojson_path, "r", encoding="utf-8") as file:
        return json.load(file)

def normalise_state(value):
    value = str(value).strip().lower()
    aliases = {
        "pulau pinang": "penang",
        "penang": "penang",
        "wilayah persekutuan kuala lumpur": "kuala lumpur",
        "w.p. kuala lumpur": "kuala lumpur",
        "kuala lumpur": "kuala lumpur",
        "negeri sembilan": "negeri sembilan",
        "melaka": "melaka",
        "johor": "johor",
        "perak": "perak",
        "pahang": "pahang",
        "selangor": "selangor"
    }
    return aliases.get(value, value)

geojson = load_malaysia_geojson()

# Detect the state-name property in the downloaded GeoJSON.
features = geojson.get("features", [])
if not features:
    raise ValueError("The downloaded GeoJSON contains no geographic features.")

candidate_properties = list(features[0].get("properties", {}).keys())
state_property = None
dataset_state_names = {normalise_state(x) for x in df["State"].dropna().unique()}

for property_name in candidate_properties:
    values = {
        normalise_state(feature.get("properties", {}).get(property_name, ""))
        for feature in features
    }
    if len(values.intersection(dataset_state_names)) >= 3:
        state_property = property_name
        break

if state_property is None:
    raise ValueError(
        "Could not identify the state-name field in the GeoJSON. "
        f"Available properties: {candidate_properties}"
    )

# Summarise state values using totals and weighted rates.
state_map = df.groupby("State").agg(
    Record_Count=("Record_ID", "count"),
    Average_Delay=("Avg_Delay_Min", "mean"),
    Total_Passengers=("Passenger_Count", "sum"),
    Total_Breakdowns=("Breakdown_Count", "sum"),
    Average_Satisfaction=("Satisfaction_Score", "mean"),
    Average_Rainfall=("Rainfall_mm", "mean"),
    Scheduled_Trips=("Scheduled_Trips", "sum"),
    Completed_Trips=("Completed_Trips", "sum")
).reset_index()

state_map["Completion_Rate"] = (
    state_map["Completed_Trips"] /
    state_map["Scheduled_Trips"] * 100
)
state_map["Breakdown_Rate"] = (
    state_map["Total_Breakdowns"] /
    state_map["Scheduled_Trips"] * 100
)
state_map["State_Key"] = state_map["State"].map(normalise_state)

# Build a lookup between GeoJSON feature name and dataset state.
geo_name_lookup = {}
for feature in features:
    geo_name = feature.get("properties", {}).get(state_property)
    if geo_name is not None:
        geo_name_lookup[normalise_state(geo_name)] = str(geo_name)

# Keep all GeoJSON regions. No matching dataset means a grey/no-data area.
map_state_rows = []
for feature in features:
    geo_name = feature.get("properties", {}).get(state_property)
    if geo_name is None:
        continue
    key = normalise_state(geo_name)
    matching = state_map[state_map["State_Key"] == key]
    if not matching.empty:
        row = matching.iloc[0].to_dict()
        row["Geo_State"] = str(geo_name)
        row["Has_Data"] = True
    else:
        row = {
            "Geo_State": str(geo_name),
            "State": str(geo_name),
            "Record_Count": 0,
            "Average_Delay": np.nan,
            "Total_Passengers": np.nan,
            "Total_Breakdowns": np.nan,
            "Average_Satisfaction": np.nan,
            "Average_Rainfall": np.nan,
            "Completion_Rate": np.nan,
            "Breakdown_Rate": np.nan,
            "Has_Data": False
        }
    map_state_rows.append(row)

map_df = pd.DataFrame(map_state_rows)

# Route-level summaries are calculated separately for each State and
# for every selectable map measurement. The hover content changes
# together with the selected map measurement.
route_state = df.groupby(["State", "Route_ID"]).agg(
    Route_Record_Count=("Record_ID", "count"),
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

# Friendly route-detail labels for each map dropdown option.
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
for measure_column, (friendly_name, unit, route_column, number_format) in route_metric_definitions.items():
    state_route_details = {}
    for state_name, group in route_state.groupby("State"):
        group = group.sort_values(route_column, ascending=False)
        route_lines = []
        for _, route in group.iterrows():
            value = route[route_column]
            if pd.isna(value):
                formatted_value = "No data"
            else:
                formatted_value = format(value, number_format)
            route_lines.append(
                f'{route["Route_ID"]}: {formatted_value} {unit}'
            )
        state_route_details[normalise_state(state_name)] = "<br>".join(route_lines)
    route_details_by_measure[measure_column] = state_route_details

measurements = [
    {
        "label": "1. Average Delay (minutes)",
        "column": "Average_Delay",
        "colorbar": "Average Delay (minutes)",
        "format": ".2f"
    },
    {
        "label": "2. Total Passenger Count",
        "column": "Total_Passengers",
        "colorbar": "Total Passengers",
        "format": ",.0f"
    },
    {
        "label": "3. Total Breakdown Count",
        "column": "Total_Breakdowns",
        "colorbar": "Total Breakdowns",
        "format": ",.0f"
    },
    {
        "label": "4. Average Completion Rate (%)",
        "column": "Completion_Rate",
        "colorbar": "Completion Rate (%)",
        "format": ".2f"
    },
    {
        "label": "5. Average Satisfaction Score",
        "column": "Average_Satisfaction",
        "colorbar": "Satisfaction Score",
        "format": ".2f"
    },
    {
        "label": "6. Average Rainfall (mm)",
        "column": "Average_Rainfall",
        "colorbar": "Average Rainfall (mm)",
        "format": ".2f"
    },
    {
        "label": "7. Breakdown Rate (per 100 scheduled trips)",
        "column": "Breakdown_Rate",
        "colorbar": "Breakdowns per 100 scheduled trips",
        "format": ".2f"
    }
]

fig4 = go.Figure()
for index, measure in enumerate(measurements):
    values = map_df[measure["column"]]
    selected_route_details = map_df["Geo_State"].map(
        lambda name: route_details_by_measure[measure["column"]].get(
            normalise_state(name), "No route records"
        )
    )
    customdata = np.column_stack([
        map_df["Record_Count"].fillna(0),
        selected_route_details
    ])

    fig4.add_trace(go.Choropleth(
        geojson=geojson,
        locations=map_df["Geo_State"],
        z=values,
        featureidkey=f"properties.{state_property}",
        colorscale="YlOrRd" if measure["column"] in [
            "Average_Delay", "Total_Breakdowns",
            "Total_Passengers", "Average_Rainfall", "Breakdown_Rate"
        ] else "YlGn",
        marker_line_color="white",
        marker_line_width=0.7,
        colorbar_title=measure["colorbar"],
        customdata=customdata,
        hovertemplate=(
            "<b>%{location}</b><br>"
            + measure["colorbar"] + ": %{z:" + measure["format"] + "}<br>"
            + "Records in this State: %{customdata[0]}<br>"
            + "Route-level " + measure["colorbar"] + ":<br>%{customdata[1]}"
            + "<extra></extra>"
        ),
        visible=(index == 0),
        marker_opacity=0.85
    ))

# Add State names directly on the map.
# Labels use approximate centroids from each GeoJSON polygon.
def polygon_centroid_coordinates(geometry):
    coords = geometry.get("coordinates", [])
    geom_type = geometry.get("type", "")
    rings = []

    if geom_type == "Polygon":
        rings = coords[:1]
    elif geom_type == "MultiPolygon":
        rings = [polygon[0] for polygon in coords if polygon]
    else:
        return None

    all_points = []
    for ring in rings:
        all_points.extend(ring)

    if not all_points:
        return None

    longitudes = [point[0] for point in all_points]
    latitudes = [point[1] for point in all_points]
    return float(np.mean(longitudes)), float(np.mean(latitudes))

label_lons, label_lats, label_names = [], [], []
for feature in features:
    geo_name = feature.get("properties", {}).get(state_property)
    centroid = polygon_centroid_coordinates(feature.get("geometry", {}))
    if geo_name is not None and centroid is not None:
        label_names.append(str(geo_name))
        label_lons.append(centroid[0])
        label_lats.append(centroid[1])

# The state labels are a separate always-visible layer on top of the choropleth.
fig4.add_trace(go.Scattergeo(
    lon=label_lons,
    lat=label_lats,
    text=label_names,
    mode="text",
    textfont={"size": 9, "color": "#202020"},
    hoverinfo="skip",
    showlegend=False,
    name="State names"
))

map_buttons = []
for index, measure in enumerate(measurements):
    map_buttons.append({
        "label": measure["label"],
        "method": "update",
        "args": [
            {"visible": [i == index for i in range(len(measurements))] + [True]},
            {"title": {
                "text": "Figure 4: Malaysia Public Transport Map – " + measure["label"],
                "x": 0.5, "xanchor": "center", "y": 0.97
            }}
        ]
    })

fig4.update_layout(
    title={
        "text": "Figure 4: Malaysia Public Transport Map – " + measurements[0]["label"],
        "x": 0.5, "xanchor": "center", "y": 0.97,
        "font": {"size": 22}
    },
    template="plotly_white",
    height=800,
    geo={
        "fitbounds": "locations",
        "visible": True,
        "showland": True,
        "landcolor": "#E6E6E6",
        "showocean": True,
        "oceancolor": "#F4F8FB",
        "showlakes": True,
        "showframe": False,
        "bgcolor": "white"
    },
    updatemenus=[{
        "buttons": map_buttons,
        "direction": "down",
        "showactive": True,
        "x": 0.01, "xanchor": "left",
        "y": 1.14, "yanchor": "top"
    }],
    margin={"l": 10, "r": 10, "t": 150, "b": 20}
)

fig4.write_html("Figure_4_Malaysia_State_Choropleth.html")
print("Figure 4 saved: Figure_4_Malaysia_State_Choropleth.html")
print("\nState map data summary:")
print(state_map[[
    "State", "Record_Count", "Average_Delay", "Total_Passengers",
    "Total_Breakdowns", "Completion_Rate", "Average_Satisfaction",
    "Average_Rainfall", "Breakdown_Rate"
]].round(2).to_string(index=False))

# ------------------------------------------------------------
# 6. EXPORT SUPPORTING ANALYSIS TABLES
# ------------------------------------------------------------

with pd.ExcelWriter("Scenario_04_Analysis_Summary.xlsx") as writer:
    period_analysis.to_excel(writer, sheet_name="Time_Period_Analysis")
    route_analysis.to_excel(writer, sheet_name="Route_Analysis")
    state_analysis.to_excel(writer, sheet_name="State_Analysis")
    correlation_matrix.round(3).to_excel(writer, sheet_name="Correlation_Matrix")

print("\n============================================================")
print("ANALYSIS COMPLETED")
print("Created:")
print("- Figure_2_Interactive_Bubble_Chart.html")
print("- Figure_3_Average_Delay_by_Period.html")
print("- Figure_3_Average_Delay_by_Period.png")
print("- Figure_4_Malaysia_State_Choropleth.html")
print("- Scenario_04_Analysis_Summary.xlsx")
print("============================================================")
