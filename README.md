# NBA-Dashboard

A dashboard for the current NBA and NCAA Division I men's basketball seasons, live at
https://courtsdash.vercel.app. It works in any browser and installs to a phone's home screen. Data comes from
[sportsdataverse](https://github.com/sportsdataverse/sportsdataverse-py), ESPN, NBA.com and Wikipedia.

The React front end is in `web/`, the Python API is in `backend/` and the scripts that fetch the data are in `pipeline/`.

To add it to an iPhone, open the address in Safari, tap Share, then Add to Home Screen.

## Pages

Switch between the leagues with NBA | NCAA at the top. Both have the same pages:

- **Home:** your favourite teams, today's or the next games, latest results, and conference and player leaders
- **Schedule:** a calendar to step through day by day, or a list of upcoming and completed games, for any team;
  upcoming games show each team's estimated chance to win
- **Game details:** select any finished game for its score, team stats and box scores
- **Teams:** all 30 teams, or one conference; select a team for its next games, roster and player averages
- **Standings:** East, West and league tables
- **Playoff bracket:** based on current seeds, with a projected winner for every series
- **Players:** league leaders you can rank by any stat, search and filter by games played
- **Player pages:** averages, points by game, a shot chart and a game log; select any player's name
- **Compare players:** two players side by side, per game or per 36 minutes
- **Availability:** who is unavailable, and when each player may be back
- **Transactions:** every trade, signing and waiver since 1 July, from NBA.com. Call-ups are players given a standard
  contract by the team they had a two-way contract with. Short G League assignments and recalls are not included,
  because the G League does not allow automated downloads of them.
- **History:** every champion since 1946-47 with that season's awards and statistical leaders, plus
  a timeline of each team's titles and lost Finals
- **Records:** all-time top 10s for single games (optionally one per player), careers, team seasons and
  awards, each compared with the current season

Favourite teams are saved on each device.

### What is different for NCAA

- **Standings** cover the AP Top 25, each of the 32 conferences, or all 365 teams. The schedule opens on the Top 25.
- **Win chances** use point margins adjusted for how strong each team's opponents were, and add 3.5 points at home.
- **Averages** include the postseason, and Compare shows numbers per 40 minutes.
- **The bracket** is the real NCAA tournament, from Selection Sunday on. There are no projections.
- **Availability** explains that no source publishes injuries for all of Division I.
- **Transactions** explains that there are none, because there is no source for college transfers here.
- **Records** have no list of three-pointers in a game or of team seasons, because no maintained source was found.

## Setup

Requires Python 3.13 and Node 20.19 or later.

```bash
python3 -m venv venv
venv/bin/python -m pip install -r requirements-dev.txt
npm --prefix web install
```

## Run

Fetch the latest data (about 30 seconds for each league). The college data is not committed, because of its size, so
the NCAA pages need the second command:

```bash
venv/bin/python pipeline/refresh_dashboard.py
venv/bin/python pipeline/refresh_ncaa.py
```

Then run these in two terminals and open http://localhost:5173:

```bash
venv/bin/python -m uvicorn backend.main:app --reload
```

```bash
npm --prefix web run dev
```

After changing what the API returns, run `npm --prefix web run types` to update the front end's types.

## Data

On your computer, the API reads the files in `data/`. Run the refresh scripts again to update them. If one source
fails, its table keeps the previous data and the script tells you which one.

The live site updates itself:

- **Data:** the "Refresh data" GitHub workflow fetches new data about every 30 minutes during games and
  publishes it to the `data-latest` release. The API picks it up within a few minutes. To refresh sooner, run
  the workflow from the repo's Actions tab. GitHub pauses it after 60 days without activity in the repo.
- **Scores:** GitHub often skips scheduled runs, so the API looks up any game that has started but has no stored
  result on ESPN's scoreboard, at most every 20 seconds. Standings, averages and box scores wait for the workflow.
- **Deploys:** Vercel publishes every change to `main`.

### Champions, awards and records

These are in CSV files in `data/`, built from Wikipedia. Every Monday the "Refresh history and records" GitHub workflow
rebuilds them for both leagues. If anything changed, it opens a pull request that lists the changes. Check them, then
merge it to update the live site. You can also run the workflow from the repo's Actions tab.

If a script cannot read a page, its files stay as they were and the run is marked as failed. This can happen for a week
or two after a season ends, until Wikipedia lists that season's champion and every award.

To rebuild them on your computer, run `refresh_ncaa.py` first if you do not have the college data, then:

```bash
venv/bin/python pipeline/build_history.py
venv/bin/python pipeline/build_records.py
venv/bin/python pipeline/build_ncaa_history.py
venv/bin/python pipeline/build_ncaa_records.py
```

## How the numbers work

These are for the NBA. See above for what is different for NCAA.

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

## Tests

```bash
venv/bin/python -m pytest tests
npm --prefix web test
```
