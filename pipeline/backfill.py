import time
import pandas as pd
from nba_api.stats.endpoints import leaguegamefinder
from sqlalchemy import create_engine
import sys
import random

def fetch_season_data(season, headers, max_retries=5):
    for i in range(max_retries):
        try:
            print(f"  Attempt {i+1} for season {season}...")
            gamefinder = leaguegamefinder.LeagueGameFinder(season_nullable=season, timeout=300, headers=headers)
            return gamefinder.get_data_frames()[0]
        except Exception as e:
            if i == max_retries - 1:
                print(f"  Failed to fetch {season} after {max_retries} attempts: {e}")
                raise e
            wait = (2 ** i) + random.random()
            print(f"  Attempt {i+1} failed, retrying in {wait:.2f} seconds...")
            time.sleep(wait)

def backfill_historical(seasons: list[str]):
    engine = create_engine('sqlite:///data/nba_data.db')
    
    # Common headers to mimic browser
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Referer': 'https://www.nba.com/'
    }
    
    for season in seasons:
        print(f"Fetching season: {season}")
        
        # Use new retry logic
        try:
            games = fetch_season_data(season, headers)
        except Exception:
            continue
        
        # Process games to match schema
        games['GAME_DATE'] = pd.to_datetime(games['GAME_DATE'])
        
        # Distinguish home/away
        games['is_home'] = games['MATCHUP'].str.contains(' vs. ')
        
        home_games = games[games['is_home'] == True].copy()
        away_games = games[games['is_home'] == False].copy()
        
        # Rename columns to match schema
        home_games = home_games.rename(columns={
            'GAME_ID': 'game_id',
            'GAME_DATE': 'game_date',
            'PTS': 'home_score',
            'TEAM_NAME': 'home_team'
        })
        
        away_games = away_games.rename(columns={
            'GAME_ID': 'game_id',
            'PTS': 'away_score',
            'TEAM_NAME': 'away_team'
        })
        
        # Join
        merged = pd.merge(
            home_games[['game_id', 'game_date', 'home_team', 'home_score']],
            away_games[['game_id', 'away_team', 'away_score']],
            on='game_id'
        )
        
        merged['season'] = season
        merged['home_win'] = merged['home_score'] > merged['away_score']
        merged['is_playoff'] = False # Simplified
        
        # Insert
        merged.to_sql('games', con=engine, if_exists='append', index=False)
        
        print(f"Finished {season}, sleeping...")
        time.sleep(2) # Increased sleep slightly

if __name__ == "__main__":
    # If a season is passed as argument, only fetch that.
    if len(sys.argv) > 1:
        seasons_to_backfill = [sys.argv[1]]
    else:
        seasons_to_backfill = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
    backfill_historical(seasons_to_backfill)
    print("Backfill complete.")
