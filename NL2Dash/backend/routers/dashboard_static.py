"""
Static Dashboard generation endpoint.
"""
import sqlite3
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.middleware.wsgi import WSGIMiddleware
from backend.config import settings
from backend.security import verify_api_key
from backend.services.d3_generator import D3DashboardGenerator
from backend.services.dash_generator import generate_dashboard_code
from backend.services.d3_persona_engine import auto_fill_spec, generate as d3_generate
from backend.dependencies import get_schema_linker
from pathlib import Path
import pandas as pd
import numpy as np
import os
import time

logger = logging.getLogger("NL2Dash.StaticDashboard")
router = APIRouter(prefix="/api/boards", tags=["Static Dashboards"])

# Cache mounted generated Dash boards
_MOUNTED_DASH_APPS = set()

STATIC_BIRD_BENCH_QUERIES = {
    "california_schools": {
        "schools": 'SELECT s.School, s.District, s.County, s.City, s.Zip, s.StatusType, s.Charter, f."Free Meal Count (K-12)" as free_meals, f."FRPM Count (K-12)" as frpm, sa.AvgScrMath as math_score, sa.AvgScrRead as read_score FROM schools s LEFT JOIN frpm f ON s.CDSCode = f.CDSCode LEFT JOIN satscores sa ON s.CDSCode = sa.cds LIMIT 5000',
        "frpm": 'SELECT f.*, s.School AS school_name, s.District AS district_name FROM frpm f LEFT JOIN schools s ON f.CDSCode = s.CDSCode LIMIT 5000',
        "satscores": 'SELECT sa.*, s.School AS school_name, s.District AS district_name FROM satscores sa LEFT JOIN schools s ON sa.cds = s.CDSCode LIMIT 5000'
    },
    "card_games": {
        "cards": 'SELECT c.name as card_name, c.manaCost, c.type, c.rarity, c.power, c.toughness, s.name as set_name, s.releaseDate FROM cards c LEFT JOIN sets s ON c.setCode = s.code LIMIT 5000',
        "sets": 'SELECT s.* FROM sets s LIMIT 5000',
        "rulings": 'SELECT r.date, r.text, c.name as card_name FROM rulings r LEFT JOIN cards c ON r.uuid = c.uuid LIMIT 5000'
    },
    "codebase_community": {
        "users": 'SELECT u.DisplayName, u.Reputation, u.UpVotes, u.DownVotes, u.Views, COUNT(p.Id) as post_count FROM users u LEFT JOIN posts p ON u.Id = p.OwnerUserId GROUP BY u.Id LIMIT 5000',
        "posts": 'SELECT p.Title, p.Score, p.ViewCount, p.AnswerCount, p.CommentCount, u.DisplayName as owner FROM posts p LEFT JOIN users u ON p.OwnerUserId = u.Id LIMIT 5000',
        "comments": 'SELECT c.Score, c.CreationDate, u.DisplayName as owner, p.Title as post_title FROM comments c LEFT JOIN users u ON c.UserId = u.Id LEFT JOIN posts p ON c.PostId = p.Id LIMIT 5000',
        "badges": 'SELECT b.Name, b.Date, u.DisplayName as earner, u.Reputation FROM badges b LEFT JOIN users u ON b.UserId = u.Id LIMIT 5000',
        "tags": 'SELECT t.TagName, t.Count FROM tags t LIMIT 5000'
    },
    "debit_card_specializing": {
        "transactions_1k": 'SELECT t.Date, t.Amount, t.Price, c.Segment, g.Country FROM transactions_1k t LEFT JOIN customers c ON t.CustomerID = c.CustomerID LEFT JOIN gasstations g ON t.GasStationID = g.GasStationID LIMIT 5000',
        "customers": 'SELECT c.* FROM customers c LIMIT 5000',
        "gasstations": 'SELECT g.* FROM gasstations g LIMIT 5000',
        "products": 'SELECT p.* FROM products p LIMIT 5000',
        "yearmonth": 'SELECT ym.* FROM yearmonth ym LIMIT 5000'
    },
    "european_football_2": {
        "Match": 'SELECT m.date, m.home_team_goal, m.away_team_goal, t1.team_long_name as home_team, t2.team_long_name as away_team, l.name as league_name FROM Match m LEFT JOIN Team t1 ON m.home_team_api_id = t1.team_api_id LEFT JOIN Team t2 ON m.away_team_api_id = t2.team_api_id LEFT JOIN League l ON m.league_id = l.id LIMIT 5000',
        "Team": 'SELECT t.team_long_name, t.team_short_name, sum(m.home_team_goal) as home_goals FROM Team t LEFT JOIN Match m ON t.team_api_id = m.home_team_api_id GROUP BY t.team_api_id LIMIT 5000',
        "Player": 'SELECT p.player_name, p.height, p.weight, p.birthday FROM Player p LIMIT 5000',
        "League": 'SELECT l.name as league_name, c.name as country_name FROM League l LEFT JOIN Country c ON l.country_id = c.id LIMIT 5000',
        "Country": 'SELECT c.name as country_name FROM Country c LIMIT 5000'
    },
    "financial": {
        "trans": 'SELECT t.date, t.amount, t.balance, t.type as trans_type, a.district_id FROM trans t LEFT JOIN account a ON t.account_id = a.account_id LIMIT 5000',
        "account": 'SELECT a.*, d.A2 as district_name, d.A3 as region FROM account a LEFT JOIN district d ON a.district_id = d.district_id LIMIT 5000',
        "loan": 'SELECT l.amount as loan_amount, l.duration, l.payments, l.status, a.district_id FROM loan l LEFT JOIN account a ON l.account_id = a.account_id LIMIT 5000',
        "client": 'SELECT c.*, d.A2 as district_name, d.A3 as region FROM client c LEFT JOIN district d ON c.district_id = d.district_id LIMIT 5000',
        "district": 'SELECT d.* FROM district d LIMIT 5000'
    },
    "formula_1": {
        "results": 'SELECT res.points, res.position, res.laps, res.milliseconds, r.name as race_name, r.year, c.name as constructor_name, d.forename, d.surname FROM results res LEFT JOIN races r ON res.raceId = r.raceId LEFT JOIN constructors c ON res.constructorId = c.constructorId LEFT JOIN drivers d ON res.driverId = d.driverId LIMIT 5000',
        "races": 'SELECT r.year, r.name as race_name, r.date, c.name as circuit_name, c.location, c.country FROM races r LEFT JOIN circuits c ON r.circuitId = c.circuitId LIMIT 5000',
        "drivers": 'SELECT d.forename, d.surname, d.nationality, d.dob FROM drivers d LIMIT 5000',
        "constructors": 'SELECT c.name, c.nationality FROM constructors c LIMIT 5000'
    },
    "student_club": {
        "event": 'SELECT e.event_name, e.event_date, e.type, count(a.link_to_member) as attendance_count FROM event e LEFT JOIN attendance a ON e.event_id = a.link_to_event GROUP BY e.event_id LIMIT 5000',
        "member": 'SELECT m.first_name, m.last_name, m.position, count(a.link_to_event) as attended_events FROM member m LEFT JOIN attendance a ON m.member_id = a.link_to_member GROUP BY m.member_id LIMIT 5000',
        "budget": 'SELECT b.category, b.spent, b.amount as budget_amount, e.event_name FROM budget b LEFT JOIN event e ON b.link_to_event = e.event_id LIMIT 5000',
        "attendance": 'SELECT a.link_to_event, m.first_name, m.last_name, e.event_name FROM attendance a LEFT JOIN member m ON a.link_to_member = m.member_id LEFT JOIN event e ON a.link_to_event = e.event_id LIMIT 5000'
    },
    "superhero": {
        "superhero": 'SELECT h.superhero_name, h.height_cm, h.weight_kg, p.publisher_name, a.alignment, g.gender, r.race FROM superhero h LEFT JOIN publisher p ON h.publisher_id = p.id LEFT JOIN alignment a ON h.alignment_id = a.id LEFT JOIN gender g ON h.gender_id = g.id LEFT JOIN race r ON h.race_id = r.id LIMIT 5000',
        "superpower": 'SELECT sp.power_name, count(hp.hero_id) as heroes_with_power FROM superpower sp LEFT JOIN hero_power hp ON sp.id = hp.power_id GROUP BY sp.id LIMIT 5000',
        "hero_power": 'SELECT hp.hero_id, h.superhero_name, sp.power_name FROM hero_power hp LEFT JOIN superhero h ON hp.hero_id = h.id LEFT JOIN superpower sp ON hp.power_id = sp.id LIMIT 5000',
        "alignment": 'SELECT a.alignment, count(h.id) as hero_count FROM alignment a LEFT JOIN superhero h ON a.id = h.alignment_id GROUP BY a.id LIMIT 5000'
    },
    "thrombosis_prediction": {
        "Patient": 'SELECT p.SEX, p.Birthday, p.Diagnosis, e."Examination Date", e."aCL IgG", e."aCL IgM", e.Thrombosis FROM Patient p LEFT JOIN Examination e ON p.ID = e.ID LIMIT 5000',
        "Examination": 'SELECT e.*, p.SEX, p.Diagnosis FROM Examination e LEFT JOIN Patient p ON e.ID = p.ID LIMIT 5000',
        "Laboratory": 'SELECT l.* FROM Laboratory l LIMIT 5000'
    },
    "toxicology": {
        "molecule": 'SELECT m.label, count(a.atom_id) as atom_count FROM molecule m LEFT JOIN atom a ON m.molecule_id = a.molecule_id GROUP BY m.molecule_id LIMIT 5000',
        "atom": 'SELECT a.element, m.label as molecule_label FROM atom a LEFT JOIN molecule m ON a.molecule_id = m.molecule_id LIMIT 5000',
        "bond": 'SELECT b.bond_type, count(b.bond_id) as count FROM bond b GROUP BY b.bond_type LIMIT 5000'
    }
}

@router.get("/persona")
async def get_persona_dashboard(request: Request, db_id: str, table_name: str, persona: str, api_key: str = Depends(verify_api_key)):
    """Dynamically generate, compile, and mount an interactive Dash app."""
    app_key = f"{db_id}_{table_name}_{persona.lower()}"
    mount_path = f"/api/dash_apps/{app_key}"
    
    if app_key not in _MOUNTED_DASH_APPS:
        db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
        if not db_path.exists():
            raise HTTPException(status_code=404, detail="Database not found")
            
        try:
            with sqlite3.connect(str(db_path)) as conn:
                query = STATIC_BIRD_BENCH_QUERIES.get(db_id, {}).get(table_name, f'SELECT * FROM "{table_name}" LIMIT 5000')
                df = pd.read_sql(query, conn)
                if df.empty:
                    df = pd.DataFrame({"Data": ["No Data"], "Value": [0]})
                    
            code_str = generate_dashboard_code(
                df=df,
                user_query=f"{persona} view of {table_name}",
                user_role=persona,
                data_source="INJECTED",
                url_prefix=mount_path + "/",
                dashboard_title=f"{persona.upper()} Interactive Dashboard"
            )
            
            namespace = {"pd": pd, "np": np, "df": df, "__name__": __name__}
            exec(code_str, namespace)
            
            if "app" in namespace:
                dash_app = namespace["app"]
                # Must supply the df so callbacks work! The generated code references `df = ...`
                # But it actually expects to execute `pd.read_csv`, wait!
                # We can just inject the DataFrame directly into the namespace!
                dash_app.server.config["SECRET_KEY"] = "nl2dash"
                request.app.mount(mount_path, WSGIMiddleware(dash_app.server))
                _MOUNTED_DASH_APPS.add(app_key)
            else:
                raise ValueError("Failed to resolve dash app from generated Python script.")
                
        except Exception as e:
            logger.error(f"Error compiling Dash app: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Dash Generator failed: {str(e)}")
            
    return {"status": "mounted", "url": mount_path + "/"}

@router.get("/jsx-persona")
async def get_jsx_persona_dashboard(db_id: str, table_name: str, persona: str, api_key: str = Depends(verify_api_key)):
    """Dynamically generate React JSX script and write it to frontend source to be picked up by Vite HMR."""
    db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="Database not found")
        
    try:
        with sqlite3.connect(str(db_path)) as conn:
            query = STATIC_BIRD_BENCH_QUERIES.get(db_id, {}).get(table_name, f'SELECT * FROM "{table_name}" LIMIT 5000')
            df = pd.read_sql(query, conn)
            if df.empty:
                df = pd.DataFrame({"Data": ["No Data"], "Value": [0]})
                
        # Fill spec using heuristics
        spec = auto_fill_spec(df, persona)
        
        # Generate raw React/JSX script
        jsx_str = d3_generate(df, persona, spec)
        
        # Write to frontend disk
        # We need the absolute path to the frontend src
        # current file is in hacklanta/NL2Dash/backend/routers, so root is two levels up
        root_dir = Path(__file__).parent.parent.parent
        target_path = root_dir / "frontend" / "src" / "pages" / "AutoGeneratedDashboard.jsx"
        
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(jsx_str)
            
        return {"status": "success", "file": str(target_path.name), "timestamp": time.time()}
            
    except Exception as e:
        logger.error(f"Error compiling JSX app: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"JSX Generator failed: {str(e)}")

@router.get("/static/{db_id}")
async def get_static_dashboard(db_id: str, api_key: str = Depends(verify_api_key)):
    """Generate a static interactive dashboard for a database via simple statistical queries."""
    db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
    if not db_path.exists():
        raise HTTPException(status_code=404, detail=f"Database {db_id} not found")

    linker = get_schema_linker()
    db_info = linker.db_info_map.get(db_id, {})
    if not db_info:
        # Fallback to pure sqlite if schema linker fails or takes too long to init
        tables = []
        try:
            with sqlite3.connect(str(db_path), timeout=5) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
        except Exception:
            raise HTTPException(status_code=404, detail=f"Cannot read schema for {db_id}")
    else:
        tables = db_info.get("table_names_original", [])
    
    sql_results = []

    try:
        with sqlite3.connect(str(db_path), timeout=10) as conn:
            cursor = conn.cursor()
            
            # Simple KPI mapping structure
            for table in tables:
                # 1. Get Row Count KPI
                cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
                count = cursor.fetchone()[0]
                sql_results.append({
                    "purpose": f"{table.replace('_', ' ').title()} Volume",
                    "columns": [f"Total {table.replace('_', ' ').title()}"],
                    "rows": [[count]],
                    "success": True
                })

                # 2. Get simple preview mapping
                cursor.execute(f'SELECT * FROM "{table}" LIMIT 5')
                cols = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                if rows:
                    sql_results.append({
                        "purpose": f"{table.replace('_', ' ').title()} Preview",
                        "columns": cols,
                        "rows": [list(row) for row in rows],
                        "success": True
                    })

        # Inject into D3 Generator
        d3_gen = D3DashboardGenerator()
        html_bundle = d3_gen.generate(f"{db_id.replace('_', ' ').title()} Data Board", sql_results)
        return {"html": html_bundle}

    except Exception as e:
        logger.error(f"Error generating static dashboard for {db_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
