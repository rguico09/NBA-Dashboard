# NBA-Dashboard

A Streamlit dashboard for the current NBA season, with data from
[sportsdataverse](https://github.com/sportsdataverse/sportsdataverse-py).

## Pages

- **Home:** your favourite teams, today's or the next games, latest results, conference and player leaders
- **Teams:** all 30 teams, or one conference or division; select a team for its next games, roster and
  player averages, or its star to make it a favourite
- **Player pages:** averages, points by game, a shot chart and a game log; select any player's name
- **Schedule:** step through day by day, or list upcoming and completed games, for any team; upcoming
  games show each team's estimated chance to win
- **Game details:** select any finished game for its score, team stats and box scores
- **History:** every champion since 1946-47 with that season's awards and statistical leaders, plus
  a timeline of each team's titles and lost Finals
- **Records:** all-time top 10s for single games (optionally one per player), careers, team seasons and
  awards, each compared with the current season
- **Standings:** East, West and league tables, plus a playoff bracket based on current seeds, with a projected winner for every series
- **Players:** league leaders you can rank by any stat, search and filter by games played; tick two to
  compare them side by side, per game or per 36 minutes; and who is
  unavailable, with when each player may be back

## Setup

Requires Python 3.13.

```bash
python3 -m venv venv
venv/bin/python -m pip install -r requirements-dev.txt
```

## Run

Fetch the latest data (about 30 seconds), then start the app:

```bash
venv/bin/python pipeline/refresh_dashboard.py
```

```bash
venv/bin/streamlit run app/streamlit_app.py
```

### Optional: start the app with `nba`

On macOS with zsh, run these two commands once to create a shortcut. Change
`~/Projects/NBA-Dashboard` to wherever you placed the project folder:

```bash
echo "alias nba='cd ~/Projects/NBA-Dashboard && venv/bin/streamlit run app/streamlit_app.py'" >> ~/.zshrc
source ~/.zshrc
```

You can then start the app from any folder:

```bash
nba
```

### Data

Apart from saving favourites, the app only reads files in `data/`. Scores, standings and rosters change only when you select
the refresh icon at the top of the Home page or run the refresh script again. If one source fails, its table
keeps the previous data and you are told which one.

Favourite teams are saved in `data/favourites.json`, which is not committed. Everyone using the same
running app shares them.

Past seasons are stored in `data/history_finals.csv`, `data/history_games.csv` (every Finals score)
and `data/history_awards.csv`, built from Wikipedia. Rebuild them once a year, after the Finals. Only
the pages for the new season are downloaded:

```bash
venv/bin/python pipeline/build_history.py
```

All-time records are in `data/records.csv`, also from Wikipedia. Career totals change as active
players add to them, so rebuild it whenever you want them current (after `build_history.py`, if you
are running both):

```bash
venv/bin/python pipeline/build_records.py
```

## How the numbers work

- Averages cover regular-season games a player appeared in, combined across teams after a trade.
- The NBA Cup final is excluded because it does not count toward season stats.
- Shooting percentages are total makes divided by total attempts.
- Shot charts use ESPN's play-by-play and leave out end-of-quarter heaves, which do not count as a
  player's attempts.
- Records cover the regular season only. Team records leave out the season in progress.
- Win chances compare the teams' average point margins, counting early-season margins for less, and
  add 2 points for home court except at neutral sites. They ignore injuries, rest and trades, and
  games months away use today's margins.
- The bracket places current seeds 7 and 8 provisionally, since the play-in decides them.
- Projected playoff chances build on the win chances above. They go through every way the play-in can end and
  play each series as a best-of-seven, with home games for the higher seed (or the better record in the Finals).
  They start from today's seeds, so they do not account for how seeds may still change.

## New app

A React version that installs to a phone's home screen is live at https://courtsdash.vercel.app.
It will replace the Streamlit app. The pages are in `web/` and the Python API is in `backend/`.

To add it to an iPhone, open the address in Safari, tap Share, then Add to Home Screen. Favourite teams are
saved on each device.

It also has a page that the Streamlit app does not: **Transactions**, with every trade, signing and waiver since 1 July
from NBA.com. Call-ups are players given a standard contract by the team they had a two-way contract with. Short G League
assignments and recalls are not included, because the G League does not allow automated downloads of them.

The React version also covers NCAA Division I men's basketball, with the same pages. Switch between the leagues with
NBA | NCAA at the top. Streamlit stays NBA-only. What is different for colleges:

- **Standings** cover the AP Top 25, each of the 32 conferences, or all 365 teams. The schedule opens on the Top 25.
- **Win chances** use point margins adjusted for how strong each team's opponents were, and add 3.5 points at home.
- **Averages** include the postseason, and Compare shows numbers per 40 minutes.
- **The bracket** is the real NCAA tournament, from Selection Sunday on. There are no projections.
- **Availability** explains that no source publishes injuries for all of Division I.
- **Transactions** explains that there are none, because there is no source for college transfers here.
- **Records** have no list of three-pointers in a game or of team seasons, because no maintained source was found.

- **Data:** the "Refresh data" GitHub workflow fetches new data about every 30 minutes during games and
  publishes it to the `data-latest` release. The API picks it up within a few minutes. To refresh sooner, run
  the workflow from the repo's Actions tab. GitHub pauses it after 60 days without activity in the repo.
- **Scores:** GitHub often skips scheduled runs, so the API looks up any game that has started but has no stored
  result on ESPN's scoreboard, at most every 20 seconds. Standings, averages and box scores wait for the workflow.
- **Deploys:** Vercel publishes every change to `main`.

To run it on your computer you need Node 20.19 or later. Install its packages once:

```bash
npm --prefix web install
```

Fetch the college data too (about 30 seconds). It is not committed, because of its size:

```bash
venv/bin/python pipeline/refresh_ncaa.py
```

Then run these in two terminals and open http://localhost:5173:

```bash
venv/bin/python -m uvicorn backend.main:app --reload
```

```bash
npm --prefix web run dev
```

College champions, awards and records are in `data/ncaa_*.csv`, from Wikipedia. Rebuild them once a year, after the title game:

```bash
venv/bin/python pipeline/build_ncaa_history.py
venv/bin/python pipeline/build_ncaa_records.py
```

After changing what the API returns, run `npm --prefix web run types` to update the front-end's types.

## Tests

```bash
venv/bin/python -m pytest tests
npm --prefix web test
```
