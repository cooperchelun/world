"""校園揪團 GO！｜靜宜大學校園揪團平台"""
from datetime import date, time
import math
import os
from urllib.parse import quote_plus

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium
from streamlit_geolocation import streamlit_geolocation


st.set_page_config(
    page_title="校園揪團 GO！",
    page_icon="🎓",
    layout="wide",
)


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;600;700;800&display=swap');

:root {
    --navy: #17324d;
    --blue: #2f6f9f;
    --pale: #eef4f8;
    --ink: #203247;
    --muted: #718096;
}
html, body, [class*="css"] {
    font-family: 'Noto Sans TC', sans-serif;
}
.stApp {
    background: #f4f7fb;
}
[data-testid="stHeader"] {
    background: rgba(244,247,251,0.85);
}
.block-container {
    max-width: 1500px;
    padding-top: 1.6rem;
    padding-bottom: 2.5rem;
}
.hero {
    background: linear-gradient(120deg, #142d45 0%, #244f70 65%, #36799c 100%);
    border-radius: 22px;
    padding: 30px 34px;
    color: white;
    margin-bottom: 22px;
    box-shadow: 0 12px 30px rgba(23,50,77,.16);
}
.hero-kicker {
    color: #c6d8e7;
    font-size: .82rem;
    letter-spacing: 2px;
    font-weight: 700;
    margin-bottom: 8px;
}
.hero h1 {
    color: white;
    font-size: clamp(1.8rem, 3vw, 2.65rem);
    line-height: 1.25;
    margin: 0 0 10px 0;
    font-weight: 800;
}
.hero p {
    color: #e1ebf3;
    margin: 0;
    font-size: 1rem;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #fff;
    border: 1px solid #e5ebf1;
    border-radius: 17px;
    box-shadow: 0 5px 18px rgba(31,55,78,.045);
}
div[data-testid="stMetric"] {
    background: #f5f8fb;
    border: 1px solid #e8eef4;
    padding: 12px 14px;
    border-radius: 13px;
}
div[data-testid="stMetricLabel"] {
    color: #718096;
}
h1, h2, h3 {
    color: var(--ink);
    letter-spacing: -.3px;
}
h2 {
    font-weight: 800;
}
.stButton > button, .stLinkButton > a, button[kind="primary"],
[data-testid="stFormSubmitButton"] button {
