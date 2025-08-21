import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
from datetime import datetime
import time

# --- PostgreSQL Connection ---
engine = create_engine('postgresql://postgres:root@localhost:5432/Food_Waste')

# --- Streamlit Config ---
st.set_page_config(page_title="Food Waste Dashboard", layout="wide")
st.title("🍽️ Food Waste Management Dashboard")
st.write("⏱️ Auto-refreshes every 60 seconds. Click below to manually refresh.")

if 'last_refresh' not in st.session_state:
    st.session_state['last_refresh'] = datetime.now()
if st.button("🔄 Manual Refresh Now"):
    st.session_state['last_refresh'] = datetime.now()
st.caption(f"Last refreshed: {st.session_state['last_refresh'].strftime('%Y-%m-%d %H:%M:%S')}")

# --- Load Data for Filtering ---
@st.cache_data(ttl=60)
def load_data():
    return pd.read_sql('SELECT * FROM public.food_listings_data;', engine)

df = load_data()

# --- Filters ---
st.sidebar.header("Filter Food Donations")
locations = df["Location"].dropna().unique().tolist()
providers = df["Provider_ID"].dropna().unique().tolist()
food_types = df["Food_Type"].dropna().unique().tolist()

sel_location = st.sidebar.multiselect("Select Location", locations)
sel_provider = st.sidebar.multiselect("Select Provider", providers)
sel_foodtype = st.sidebar.multiselect("Select Food Type", food_types)

filtered_df = df.copy()
if sel_location:
    filtered_df = filtered_df[filtered_df["Location"].isin(sel_location)]
if sel_provider:
    filtered_df = filtered_df[filtered_df["Provider_ID"].isin(sel_provider)]
if sel_foodtype:
    filtered_df = filtered_df[filtered_df["Food_Type"].isin(sel_foodtype)]

st.subheader("📋 Filtered Food Donations")
st.dataframe(filtered_df)

# --- 13 Queries Dictionary ---
queries = {
    "1️⃣ Providers and Receivers per city": """
        SELECT COALESCE(p."City", r."City") AS city,
               COUNT(DISTINCT p."Provider_ID") AS num_providers,
               COUNT(DISTINCT r."Receiver_ID") AS num_receivers
        FROM providers_data p
        FULL OUTER JOIN receivers_data r
          ON p."City" = r."City"
        GROUP BY city
        ORDER BY city;
    """,

    "2️⃣ Provider type contributing most food": """
        SELECT f."Provider_Type", SUM(f."Quantity") AS total_food
        FROM food_listings_data f
        GROUP BY f."Provider_Type"
        ORDER BY total_food DESC;
    """,

    "3️⃣ Contact info of providers in a city (e.g., Liberg)": """
SELECT "Provider_ID", "Name", "Contact", "City"
FROM providers_data
WHERE "City" = 'Liberg';
    """,

    "4️⃣ Receivers who claimed the most food": """
SELECT r."Receiver_ID",
       r."Name" AS receiver_name,
       COUNT(c."Claim_ID") AS completed_claims
FROM claims_data c
JOIN receivers_data r 
  ON c."Receiver_ID" = r."Receiver_ID"
WHERE c."Status" = 'Completed'
GROUP BY r."Receiver_ID", r."Name"
ORDER BY completed_claims DESC;
    """,

    "5️⃣ Total quantity of food available from all providers": """
        SELECT p."Provider_ID",
       p."Name" AS provider_name,
       SUM(f."Quantity") AS total_food_available
FROM food_listings_data f
JOIN providers_data p 
  ON f."Provider_ID" = p."Provider_ID"
GROUP BY p."Provider_ID", p."Name"
ORDER BY total_food_available DESC;
    """,

    "6️⃣ City with the highest number of food listings": """
        SELECT "Location", COUNT(*) AS total_listings
        FROM food_listings_data
        GROUP BY "Location"
        ORDER BY total_listings DESC
        LIMIT 5;
    """,

    "7️⃣ Most commonly available food types": """
        SELECT "Food_Type", COUNT(*) AS total_items, SUM("Quantity") AS total_quantity
        FROM food_listings_data
        GROUP BY "Food_Type"
        ORDER BY total_items DESC;
    """,

    "8️⃣ Claims made for each food item": """
SELECT f."Food_ID",
       f."Food_Name",
       COUNT(c."Claim_ID") AS total_claims
FROM claims_data c
JOIN food_listings_data f 
  ON c."Food_ID" = f."Food_ID"
GROUP BY f."Food_ID", f."Food_Name"
ORDER BY total_claims DESC;
    """,

    "9️⃣ Provider with the highest number of successful food claims": """
 SELECT p."Provider_ID",
       p."Name" AS provider_name,
       COUNT(c."Claim_ID") AS successful_claims
FROM claims_data c
JOIN food_listings_data f 
  ON c."Food_ID" = f."Food_ID"
JOIN providers_data p 
  ON f."Provider_ID" = p."Provider_ID"
WHERE c."Status" = 'Completed'
GROUP BY p."Provider_ID", p."Name"
ORDER BY successful_claims DESC
LIMIT 3;
    """,

    "🔟 Percentage of claims by status": """
        SELECT "Status",
               COUNT(*) AS num_claims,
               ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM claims_data), 2) AS percentage
        FROM claims_data
        GROUP BY "Status";
    """,

    "1️⃣1️⃣ Average quantity claimed per receiver": """
        SELECT r."Receiver_ID",
       r."Name" AS receiver_name,
       ROUND(AVG(f."Quantity"), 2) AS avg_quantity_claimed
FROM claims_data c
JOIN receivers_data r 
  ON c."Receiver_ID" = r."Receiver_ID"
JOIN food_listings_data f 
  ON c."Food_ID" = f."Food_ID"
WHERE c."Status" = 'Completed'
GROUP BY r."Receiver_ID", r."Name"
ORDER BY avg_quantity_claimed DESC;

    """,

    "1️⃣2️⃣ Meal type claimed the most": """
        SELECT f."Meal_Type", SUM(f."Quantity") AS total_claimed
        FROM claims_data c
        JOIN food_listings_data f ON c."Food_ID" = f."Food_ID"
        WHERE c."Status" = 'Completed'
        GROUP BY f."Meal_Type"
        ORDER BY total_claimed DESC;
    """,

    "1️⃣3️⃣ Total quantity donated by each provider": """
        SELECT f."Provider_ID", SUM(f."Quantity") AS total_donated
        FROM food_listings_data f
        GROUP BY f."Provider_ID"
        ORDER BY total_donated DESC;
    """,
        "1️⃣4️⃣ Top 3 provider cities by total donations": """
        SELECT p."City", SUM(f."Quantity") AS total_donated
        FROM food_listings_data f
        JOIN providers_data p ON f."Provider_ID" = p."Provider_ID"
        GROUP BY p."City"
        ORDER BY total_donated DESC
        LIMIT 3;
    """,
        "1️⃣5️⃣ Claims trend over time": """
        SELECT DATE(to_timestamp(c."Timestamp", 'MM/DD/YYYY HH24:MI')) AS claim_date,
               COUNT(*) AS total_claims
        FROM claims_data c
        GROUP BY claim_date
        ORDER BY claim_date;
    """,

    "1️⃣6️⃣ Top 5 receiver cities benefitting the most": """
        SELECT r."City", SUM(f."Quantity") AS total_claimed
        FROM claims_data c
        JOIN receivers_data r ON c."Receiver_ID" = r."Receiver_ID"
        JOIN food_listings_data f ON c."Food_ID" = f."Food_ID"
        WHERE c."Status" = 'Completed'
        GROUP BY r."City"
        ORDER BY total_claimed DESC
        LIMIT 5;
    """
}

# --- Display Queries + Outputs ---
st.subheader("📊 SQL Analysis Results")
for title, sql in queries.items():
    st.markdown(f"### {title}")
    try:
        dfq = pd.read_sql(sql, engine)
        st.dataframe(dfq, use_container_width=True)
    except Exception as e:
        st.error(f"❌ Query failed: {e}")

# --- Auto Refresh (every 60 seconds) ---
time.sleep(60)
st.rerun()
