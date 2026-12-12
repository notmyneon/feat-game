# FEAT. — data importer (prototype)

Personal-use prototype. No Spotify API or API keys. No website yet.

## GitHub Actions
1. Create a new private repository (suggested: `feat-game`).
2. Extract this archive and upload its contents to the repository root, including `.github/workflows/import.yml` (the `.github` folder may be hidden). Commit to the default branch. Alternatively create the workflow file via GitHub's Add file > Create new file and paste its contents.
3. Open Actions > Import album data > Run workflow. Default artist: Travis Scott, album: UTOPIA. For the exact original digital edition use release ID `d6091fdc-58a1-4659-8d31-7b2be5021e20` and Kworb URL `https://kworb.net/spotify/artist/0Y5tJX1MQlPlqiwlOH1tJY_songs.html`.
4. Open completed run, download `album-import` artifact. Review `review.csv` and `albums.json`. No files are automatically committed to the repository.

## Local alternative
Python 3.10+; from extracted directory:
```
python -m pip install -r requirements.txt
python -m unittest -v
python importer.py --artist "Travis Scott" --album "UTOPIA" --release-id d6091fdc-58a1-4659-8d31-7b2be5021e20 --kworb-url https://kworb.net/spotify/artist/0Y5tJX1MQlPlqiwlOH1tJY_songs.html --contact "YOUR_EMAIL_OR_PROJECT_URL"
```

## Decisions and limits
- Default automatic search picks earliest official standard digital edition, not necessarily Spotify's exact version. Supply exact release ID to override. Blank album searches up to 8 latest studio albums (excludes secondary release types).
- Candidate guests are non-lead artists in track artist credits. Uncredited vocals, samples, production, group members and aliases are not comprehensively discovered. Review featured artists manually, including non-musical guests and possible edition differences. Missing Kworb tracks or duplicates are flagged; no fuzzy matching. Track names alone cannot establish identity with certainty.
- Rank distinct stream counts from 100 (lowest) to 10 (highest); ties share points; one distinct stream count earns 100. Multi-track artist uses minimum; unknown stream count for any appearance leaves that artist unscored. All results are drafts; approval must occur before any gameplay. No artwork is downloaded, only a possible Cover Art Archive URL (availability/rights unverified).
- Use modest manual imports only, respecting provider rules; automated bulk permission from Kworb has not been confirmed. MusicBrainz requests are paced at >1 second apart. No recurring jobs or public redistribution. 
- Offline tests use synthetic HTML/JSON and cover parsing, title matching, ambiguity, scoring, repeated guests, and missing streams. Live requests not tested in the creation environment.
