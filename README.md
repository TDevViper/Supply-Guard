# 🚚 SupplyGuard

## AI-Powered Supply Chain Risk Monitoring & Analysis Platform

SupplyGuard is an intelligent supply chain monitoring platform designed to identify, analyze, and visualize potential risks affecting global supply chains. The platform combines AI-driven analysis, real-time data processing, interactive visualizations, and geographic risk mapping to help organizations make informed decisions.

---

# 🎯 Problem Statement

Global supply chains are vulnerable to disruptions caused by geopolitical events, natural disasters, transportation issues, market fluctuations, and operational bottlenecks.

Traditional monitoring systems often struggle to provide centralized, real-time visibility into these risks.

SupplyGuard addresses this challenge by providing:

- Risk identification and analysis
- Interactive risk visualization
- Geographic monitoring
- AI-assisted decision support
- Real-time supply chain insights

---

# ✨ Features

## Risk Monitoring

- Identify potential supply chain disruptions
- Analyze risk severity levels
- Monitor critical supply chain events

## AI-Powered Analysis

- Automated risk assessment
- Intelligent insight generation
- Data-driven decision support

## Interactive Dashboards

- Risk metrics visualization
- Trend analysis
- Performance monitoring

## Geographic Visualization

- Interactive maps
- Global supply chain visibility
- Regional risk tracking

## Modern User Interface

- Responsive design
- Real-time data presentation
- Interactive visual components

---

# 🛠 Tech Stack

## Frontend

- React.js
- Vite
- Tailwind CSS
- React Router
- Recharts
- Leaflet / react-leaflet (risk map)

## Backend

- FastAPI
- Python

## AI & Analytics

- Machine Learning
- Risk Analysis Engine
- Data Processing Pipelines

## APIs

- REST API Architecture

---

# 🏗 System Architecture

```text
User
  ↓
React Frontend
  ↓
REST API Layer
  ↓
FastAPI Backend
  ↓
Risk Analysis Services
  ↓
Data Processing & Analytics
  ↓
Visualization & Insights
```

---

# 📂 Project Structure

```bash
frontend/src/
├── components/   # map, charts, chat, cards
├── pages/        # Home
├── services/     # api.js
└── constants.js  # colours, flags, icons

backend/app/
├── routes/       # news, risk, chat, status
├── services/     # nlp (Ollama + rules), news, risk engine, chat, geo
├── models/
├── data/
└── main.py
```

---

# 🚀 Installation Guide

## Clone Repository

```bash
git clone https://github.com/arpit7799/SupplyGuard.git
cd SupplyGuard
```

## Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # optional: add NEWS_API_KEY, change the Ollama model
uvicorn app.main:app --reload
```

Backend runs on `http://localhost:8000` (interactive docs at `/docs`).

**Optional - local AI.** Install [Ollama](https://ollama.com) and run `ollama pull phi3:mini`.
Without it SupplyGuard still works: headlines are classified by a rule-based fallback, and the UI
says which method was used.

**Optional - live news.** Put a free [NewsAPI](https://newsapi.org) key in `backend/.env`.
Without it, `backend/app/data/sample_news.json` is used.

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:3000` and proxies `/api` to the backend.

---

# 🔌 API Endpoints

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/` | Health check |
| GET | `/api/news?limit=30` | Headlines with `risk`, `category`, `country`, and `method` (`ollama` / `rules`) |
| GET | `/api/risk?limit=30` | Highest-risk event per country, with counts, coordinates and a 0-100 `score` |
| POST | `/api/chat` | AI analyst. Body: `{"message": "...", "history": []}` |
| GET | `/api/status` | News source and AI availability |

---

# 🔮 Future Improvements

- Real-time event streaming
- Predictive risk forecasting
- LLM-powered supply chain assistant
- Multi-user authentication
- Enterprise dashboard
- Cloud deployment
- Alerting and notification system
- Advanced AI analytics

---

# 📸 Screenshots

## Dashboard

![Dashboard](screenshots/dashboard.png)

## Risk Analysis View

![Risk Analysis](screenshots/risk-analysis.png)

## Global Risk Map

![Global Risk Map](screenshots/global-map.png)

---

# 👨‍💻 Author

**Arpit Pandey**

Computer Science & Engineering Student

AI • Software Engineering • Full Stack Development
