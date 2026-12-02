# Marketing IQ – Digital Marketing Intelligence Platform

Marketing IQ is a Digital Marketing Campaign Attribution and Analytics Dashboard built using Python, Streamlit, PostgreSQL, MongoDB and Plotly.

The project helps analyse digital marketing campaign performance, understand customer journeys, compare channels and evaluate revenue and refunds through an interactive dashboard.

## Problem Statement

Businesses collect marketing data from different platforms, including campaign spend, impressions, clicks, website sessions, orders and refunds. Differences in campaign names and attribution assumptions can make performance reports inconsistent.

Marketing IQ provides a centralised analytics dashboard to organise this information and compare campaign outcomes using documented assumptions.

## Key Features

- Executive Command Center
- Campaign Intelligence
- Channel Performance Analysis
- Customer Journey Analysis
- Revenue and Refund Analysis
- Strategic Recommendations
- Data Quality and Lineage
- Dataset Explorer
- Interactive charts and visualisations
- PostgreSQL and MongoDB data integration

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming |
| Streamlit | Interactive dashboard |
| Pandas and NumPy | Data processing |
| Plotly | Data visualisation |
| PostgreSQL | Structured data storage |
| MongoDB | Document-based data storage |
| SQLAlchemy | PostgreSQL connectivity |
| PyMongo | MongoDB connectivity |

## Database Architecture

The project uses two databases:

- **PostgreSQL:** Stores campaign, order and refund records.
- **MongoDB:** Stores website session and touchpoint records.

Python connects to these databases and retrieves data for analysis and dashboard visualisation.

## Project Structure

```text
Marketing-IQ/
│
├── app.py
├── analytics.py
├── db_connector.py
├── ui_components.py
├── requirements.txt
├── ATTRIBUTION_ASSUMPTIONS.md
├── .gitignore
│
├── data/
│   ├── campaigns.csv
│   ├── orders.csv
│   ├── refunds.csv
│   ├── sessions.csv
│   └── touchpoints.csv
│
└── notebooks/
    └── Final attribution notebook
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/samikshasawant7527/Marketing-IQ.git
cd Marketing-IQ
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the environment

Windows:

```bash
venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure database credentials

Create a `.env` file in the project directory and add your own database connection settings:

```env
DATABASE_URL=your_postgresql_connection_url
MONGO_URL=your_mongodb_connection_url
MONGO_DB_NAME=digital_marketing_db
```

Never upload your actual `.env` file or database credentials to GitHub.

### 6. Run the dashboard

```bash
streamlit run app.py
```

## Data Source

This project uses sample datasets for educational and demonstration purposes. The datasets include campaign, order, refund, session and touchpoint records.

The sample data does not represent a live integration with Google Ads, Meta Ads or other advertising platforms.

## Learning Outcomes

- Data cleaning and preprocessing
- Exploratory data analysis
- Digital marketing performance metrics
- Campaign attribution concepts
- SQL and NoSQL database integration
- Interactive dashboard development
- Data visualisation and reporting

## Future Enhancements

- Advanced attribution model comparison
- Automated campaign performance alerts
- Downloadable analytical reports
- Date-based performance filtering
- Enhanced campaign-level insights

---

**Developed as a TY DEV Lab project.**
