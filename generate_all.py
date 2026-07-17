import os
import glob
import sqlite3
import pandas as pd
from dashboard_template import auto_fill_spec, generate

OUT_DIR = "dashboards"
os.makedirs(OUT_DIR, exist_ok=True)

QUERIES = {
    "debit_card_specializing": """
        SELECT t.Date, t.Amount, p.Description as Category, t.Price, c.Segment
        FROM transactions_1k t
        JOIN products p ON t.ProductID = p.ProductID
        JOIN customers c ON t.CustomerID = c.CustomerID
    """,
    "financial": """
        SELECT t.date, t.type, t.operation, t.amount, t.balance, a.frequency
        FROM trans t
        JOIN account a ON t.account_id = a.account_id
    """,
    "formula_1": """
        SELECT ra.year, ra.name as race_name, re.points, re.laps, c.name as constructor, d.forename || ' ' || d.surname as driver
        FROM results re
        JOIN races ra ON re.raceId = ra.raceId
        JOIN constructors c ON re.constructorId = c.constructorId
        JOIN drivers d ON re.driverId = d.driverId
    """,
    "california_schools": """
        SELECT s.County, s.City, s.School, sa.AvgScrMath as Math, sa.AvgScrRead as Read, sa.AvgScrWrite as Write
        FROM schools s
        JOIN satscores sa ON s.CDSCode = sa.cds
    """,
    "card_games": """
        SELECT c.name, c.type, c.rarity, c.convertedManaCost as Cost, CAST(c.power AS INTEGER) as power, CAST(c.toughness AS INTEGER) as toughness, s.name as set_name
        FROM cards c
        JOIN sets s ON c.setCode = s.code
        WHERE typeof(c.power)='text' OR typeof(c.toughness)='text'
    """,
    "european_football_2": """
        SELECT date, season, home_team_goal, away_team_goal, B365H, B365A
        FROM Match
    """,
    "thrombosis_prediction": """
        SELECT p.Birthday, p.SEX as gender, p.Diagnosis as patient_diagnosis, e.Diagnosis as exam_diagnosis, e.Thrombosis, e.ANA
        FROM Patient p
        JOIN Examination e ON p.ID = e.ID
    """,
    "toxicology": """
        SELECT m.label as category, a.element, 1.0 as count
        FROM molecule m
        JOIN atom a ON m.molecule_id = a.molecule_id
    """,
    "student_club": """
        SELECT e.event_name, e.event_date, e.type, b.amount as budget_amount, b.spent as budget_spent, b.category
        FROM event e
        JOIN budget b ON e.event_id = b.link_to_event
    """,
    "superhero": """
        SELECT s.superhero_name, s.height_cm, s.weight_kg, p.publisher_name, a.alignment, g.gender
        FROM superhero s
        JOIN publisher p ON s.publisher_id = p.id
        JOIN alignment a ON s.alignment_id = a.id
        JOIN gender g ON s.gender_id = g.id
    """,
    "codebase_community": """
        SELECT p.CreaionDate as date, p.Score, p.ViewCount, p.AnswerCount, p.CommentCount, t.TagName
        FROM posts p
        LEFT JOIN tags t ON p.Id = t.ExcerptPostId
    """
}

def main():
    dbs = glob.glob("NL2Dash/bird/data_minidev/MINIDEV/dev_databases/*/*.sqlite")
    
    for db_path in dbs:
        db_name = os.path.basename(db_path).replace(".sqlite", "")
        if db_name not in QUERIES:
            print(f"Skipping {db_name}, no query mapped.")
            continue
            
        print(f"\\nProcessing {db_name}...")
        conn = sqlite3.connect(db_path)
        
        try:
            df = pd.read_sql(QUERIES[db_name], conn)
        except Exception as e:
            print(f"[ERROR] SQL execution failed for {db_name}: {e}")
            continue
            
        if df.empty:
            print(f"[WARNING] DataFrame is empty for {db_name}")
            continue
            
        # Parse dates strings using pandas
        for col in df.select_dtypes(include="object").columns:
            try:
                # specifically to catch yyMMdd format in 'financial' or basic string dates
                df[col] = pd.to_datetime(df[col], infer_datetime_format=True)
            except (ValueError, TypeError):
                pass
                
        # Fill NaN values to avoid JS errors where numeric is expected
        for col in df.select_dtypes(include=["float64", "int64"]).columns:
            df[col] = df[col].fillna(0)
            
        for persona in ["CEO", "CFO", "CTO"]:
            print(f"  Generating {persona} dashboard...")
            try:
                spec = auto_fill_spec(df, persona)
                jsx = generate(df, persona, spec)
                
                out_path = os.path.join(OUT_DIR, f"{db_name}_{persona}.jsx")
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(jsx)
                print(f"  [OK] Saved -> {out_path}")
            except Exception as e:
                 print(f"  [ERROR] Generator failed for {persona}: {e}")

if __name__ == "__main__":
    main()
