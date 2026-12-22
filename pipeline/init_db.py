import sqlite3

def init_db(db_path="data/nba_data.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS games (
        game_id TEXT PRIMARY KEY,
        season TEXT,
        game_date DATE,
        home_team TEXT,
        away_team TEXT,
        home_score INTEGER,
        away_score INTEGER,
        home_win BOOLEAN,
        is_playoff BOOLEAN
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS team_ratings (
        team TEXT,
        date DATE,
        elo_rating FLOAT,
        season TEXT
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS simulation_results (
        team TEXT,
        sim_run_date DATE,
        p_division FLOAT,
        p_top6_seed FLOAT,
        p_playin FLOAT,
        p_miss_playoffs FLOAT
    )
    """)
    
    conn.commit()
    conn.close()
    print("Database initialized.")

if __name__ == "__main__":
    init_db()
