"""
Stage 3: Human Review Queue (stub)

A bare-bones Streamlit dashboard over the `opportunities` Postgres table.
Fill in the TODOs -- this intentionally does not include auth; add it
(Streamlit's built-in auth or a reverse-proxy basic-auth) before exposing this
outside your local network.
"""
import os

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://grantpipeline:changeme@localhost:5432/grantpipeline")
engine = create_engine(DATABASE_URL)

st.set_page_config(page_title="Grant Review Queue", layout="wide")
st.title("Grant / Funding Opportunity Review Queue")


@st.cache_data(ttl=60)
def load_pending() -> pd.DataFrame:
    # TODO: this assumes an `opportunities` table matching
    # schemas/opportunity.schema.json exists already (created by Stage 2 setup).
    query = text("""
        SELECT opportunity_id, title, agency_or_funder, match_score, match_rationale,
               close_date, url, status
        FROM opportunities
        WHERE status = 'pending_human_review'
        ORDER BY match_score DESC
    """)
    with engine.connect() as conn:
        return pd.read_sql(query, conn)


df = load_pending()

if df.empty:
    st.info("No opportunities waiting for review right now.")
else:
    for _, row in df.iterrows():
        with st.expander(f"{row['title']}  —  score {row['match_score']:.2f}"):
            st.write(f"**Funder:** {row['agency_or_funder']}")
            st.write(f"**Deadline:** {row['close_date']}")
            st.write(f"**Why it matched:** {row['match_rationale']}")
            st.write(f"[Open source listing]({row['url']})")

            col1, col2 = st.columns(2)
            if col1.button("Approve", key=f"approve_{row['opportunity_id']}"):
                # TODO: UPDATE opportunities SET status='approved_for_application' WHERE opportunity_id=...
                st.success("Approved — queued for Stage 4.")
            if col2.button("Reject", key=f"reject_{row['opportunity_id']}"):
                # TODO: UPDATE opportunities SET status='rejected_by_human' WHERE opportunity_id=...
                st.warning("Rejected.")

            st.text_area(
                "Answers only a human can supply (mission statement variant, EIN/UEI, financials, etc.)",
                key=f"answers_{row['opportunity_id']}",
            )
            # TODO: on submit, upsert into `application_answers` keyed by question_hash
