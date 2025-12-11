import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta
import re
from io import BytesIO

# Page config
st.set_page_config(page_title="Job Market Analytics", layout="wide", page_icon="💼")

# Database setup
@st.cache_data
def init_db():
    conn = sqlite3.connect('jobs.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            company TEXT,
            location TEXT,
            salary_min REAL,
            salary_max REAL,
            salary_avg REAL,
            posted_date DATE,
            description TEXT,
            skills TEXT,
            scraped_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Sample data generator
# Sample data generator
@st.cache_data
def generate_sample_jobs(n=500):
    companies = ['Google', 'Amazon', 'Microsoft', 'Apple', 'Meta', 'Tesla', 'Netflix', 'Uber', 'Airbnb', 'Stripe']
    cities = ['Delhi', 'Mumbai', 'Bangalore', 'Hyderabad', 'Ahmedabad', 'Chennai', 'Kolkata', 'Surat', 'Pune', 'Jaipur']  # 10 Indian cities
    roles = ['Data Scientist', 'Software Engineer', 'Product Manager', 'Data Analyst', 'ML Engineer', 'DevOps', 'UX Designer']
    skills_list = ['Python', 'SQL', 'AWS', 'Docker', 'React', 'TensorFlow', 'Tableau', 'Pandas', 'Kubernetes', 'Salesforce']
    
    data = []
    for _ in range(n):
        row = {
            'title': np.random.choice(roles),
            'company': np.random.choice(companies),
            'location': f"{np.random.choice(cities)}, India",
            'salary_min': np.random.uniform(80000, 180000),
            'salary_max': np.random.uniform(120000, 250000),
            'salary_avg': np.random.uniform(100000, 200000),
            'posted_date': (datetime.now() - timedelta(days=np.random.randint(1, 90))).strftime('%Y-%m-%d'),
            'description': 'Exciting opportunity to work on cutting-edge projects',
            'skills': '|'.join(np.random.choice(skills_list, np.random.randint(3, 8)))
        }
        data.append(row)
    return pd.DataFrame(data)


# Load data
@st.cache_data
def load_data():
    init_db()
    conn = sqlite3.connect('jobs.db')
    
    df_check = pd.read_sql('SELECT COUNT(*) as count FROM jobs', conn)
    if df_check['count'][0] == 0:
        df = generate_sample_jobs(1000)
        df.to_sql('jobs', conn, if_exists='append', index=False)
    
    df = pd.read_sql('SELECT * FROM jobs', conn)
    conn.close()
    return df

# Filter function (NO WIDGETS - pure computation)
@st.cache_data
def apply_filters(df, city_filter, role_filter, min_salary_filter, date_range_filter):
    filtered = df[
        (df['location'].str.split(', ').str[0].isin(city_filter)) &
        (df['title'].isin(role_filter)) &
        (df['salary_avg'] >= min_salary_filter) &
        (df['posted_date'] >= str(date_range_filter[0])) &
        (df['posted_date'] <= str(date_range_filter[1]))
    ]
    return filtered

# Main app
def main():
    st.title("Job Market Analytics Dashboard")
    st.markdown("---")
    
    # Load raw data
    df = load_data()
    
    # 🔥 FIXED: All widgets OUTSIDE cached functions
    st.sidebar.header("Filters")
    
    # Extract unique options (non-widget computation)
    cities = df['location'].str.split(', ').str[0].unique().tolist()
    roles = df['title'].unique().tolist()
    
    # Widgets (NOT cached)
    selected_cities = st.sidebar.multiselect("City", options=cities, default=cities[:3])
    selected_roles = st.sidebar.multiselect("Job Role", options=roles, default=roles[:3])
    min_salary = st.sidebar.slider("Min Salary ($)", 0, 300000, 50000)
    date_range = st.sidebar.date_input("Date Range", value=(pd.to_datetime(df['posted_date']).min().date(), pd.to_datetime(df['posted_date']).max().date()))
    
    # Apply filters (now widgets are outside)
    filtered_df = apply_filters(df, selected_cities, selected_roles, min_salary, date_range)
    
    # Key Metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Jobs", len(filtered_df), delta=f"+{len(filtered_df)}")
    with col2:
        avg_salary = filtered_df['salary_avg'].mean()
        st.metric("Avg Salary", f"${avg_salary:,.0f}", delta="$5K")
    with col3:
        top_city = filtered_df['location'].str.split(', ').str[0].value_counts().index[0] if len(filtered_df) > 0 else "N/A"
        st.metric("Top City", top_city)
    with col4:
        top_skill = filtered_df['skills'].str.split('|').explode().value_counts().index[0] if len(filtered_df) > 0 else "N/A"
        st.metric("Hot Skill", top_skill)
    
    st.markdown("---")
    
    # Dashboard Tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Overview", "Salary", "Location", "Skills", "Trends"])
    
    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            fig1 = px.bar(filtered_df['title'].value_counts().head(10), title="Top Job Roles")
            st.plotly_chart(fig1, use_container_width=True)
        with col2:
            fig2 = px.bar(filtered_df['company'].value_counts().head(10), title="Top Companies Hiring")
            st.plotly_chart(fig2, use_container_width=True)
    
    with tab2:
        fig_salary = px.histogram(filtered_df, x='salary_avg', nbins=30, title="Salary Distribution")
        st.plotly_chart(fig_salary, use_container_width=True)
        
        col1, col2 = st.columns(2)
        with col1:
            fig_salary_role = px.box(filtered_df, x='title', y='salary_avg', title="Salary by Role")
            st.plotly_chart(fig_salary_role, use_container_width=True)
        with col2:
            city_salary = filtered_df.groupby(filtered_df['location'].str.split(', ').str[0])['salary_avg'].mean().reset_index()
            fig_salary_city = px.bar(city_salary, x='salary_avg', y='location', title="Avg Salary by City", orientation='h')
            st.plotly_chart(fig_salary_city, use_container_width=True)
    
    with tab3:
        city_counts = filtered_df['location'].str.split(', ').str[0].value_counts()
        fig_map = px.bar(city_counts, title="Jobs per City")
        st.plotly_chart(fig_map, use_container_width=True)
    
    with tab4:
        all_skills = filtered_df['skills'].str.split('|').explode().value_counts().head(15)
        fig_skills = px.bar(all_skills, title="Most Required Skills")
        st.plotly_chart(fig_skills, use_container_width=True)
    
    with tab5:
        filtered_df['posted_date'] = pd.to_datetime(filtered_df['posted_date'])
        trend_data = filtered_df.set_index('posted_date').resample('W').size()
        fig_trend = px.line(trend_data, title="Job Postings Over Time")
        st.plotly_chart(fig_trend, use_container_width=True)
    
    

# Resume Matcher (sidebar)
st.sidebar.markdown("---")
st.sidebar.subheader("Resume Matcher")
skills_input = st.sidebar.text_area("Enter your skills (comma separated)", 
                                   "Python, SQL, Pandas, AWS", height=80)
if st.sidebar.button("Find Best Matches") and skills_input.strip():
    df = load_data()  # Reload for matching
    user_skills = set(skills_input.lower().split(','))
    df['match_score'] = df['skills'].apply(
        lambda x: len(set(re.findall(r'[a-zA-Z]+', x.lower())) & user_skills) / max(len(user_skills), 1)
    )
    top_matches = df.nlargest(5, 'match_score')[['title', 'company', 'salary_avg', 'match_score', 'location']]
    st.sidebar.markdown("### Top Matches:")
    st.sidebar.dataframe(top_matches.style.format({'salary_avg': '${:,.0f}', 'match_score': '{:.1%}'}))
else:
    st.sidebar.info("Enter skills & click to match!")

if __name__ == "__main__":
    main()
