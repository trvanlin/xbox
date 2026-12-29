#!/usr/bin/env python3
"""
Import a TrueAchievements export into ta-data.json.

Usage (on your Mac, from this repo's folder):
    python3 scripts/import_ta.py [path/to/TA List.xlsx]

Defaults to ~/Desktop/TA List.xlsx. Ported from the home dashboard's
import_ta.py: same name mapping, but it writes ta-data.json instead of
patching dashboard.html. Push the changed file with GitHub Desktop; the next
hourly update folds it into xbox-data.json.
"""
import json, os, sys
from datetime import date
import openpyxl

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TA_FILE = os.path.join(ROOT, 'ta-data.json')
TA_XLSX = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/Desktop/TA List.xlsx')

# TA game names -> xbl.io names used on the page
TA_TO_DASH = {
    "ARCADE GAME SERIES: Pac-Man":              "ARCADE GAME SERIES: PAC-MAN",
    "Assassin's Creed IV: Black Flag":          "Assassin's Creed IV Black Flag",
    "Assassin's Creed Mirage":                  "Assassin's Creed® Mirage",
    "Batman: Arkham Knight":                    "Batman™: Arkham Knight",
    "Battlefield":                              "Battlefield™",
    "Call of Duty":                             "Call of Duty®",
    "Call of Duty: Advanced Warfare":           "Call of Duty®: Advanced Warfare",
    "Call of Duty: Black Ops":                  "Call of Duty®: Black Ops",
    "Call of Duty: Black Ops Cold War":         "Call of Duty®: Black Ops Cold War - Xbox Series X|S",
    "Call of Duty: Ghosts":                     "Call of Duty®: Ghosts",
    # xbl.io calls CoD4 (2007) "Modern Warfare®". Don't map the 2019 game to it.
    "Call of Duty 4: Modern Warfare":           "Modern Warfare®",
    "Call of Duty: Modern Warfare":             "Call of Duty®: Modern Warfare®",  # 2019
    "Call of Duty: Modern Warfare 2 (2009)":    "Modern Warfare® 2",
    "Call of Duty: Vanguard":                   "Call of Duty®: Vanguard - Xbox Series X|S",
    "Call of Duty: World at War":               "Call of Duty®: WaW",
    "Cities: Skylines":                         "Cities: Skylines - Windows 10 Edition",
    "Dragon Age: Inquisition":                  "Dragon Age™: Inquisition",
    "Far Cry 5":                                "Far Cry® 5",
    "Ghostbusters: The Video Game":             "Ghostbusters",
    "Guitar Hero III: Legends of Rock":         "Guitar Hero III",
    "HELLDIVERS 2":                             "HELLDIVERS™ 2",
    "HITMAN":                                   "HITMAN™",
    "HITMAN World of Assassination":            "HITMAN 3",
    "HUMANKIND":                                "HUMANKIND™",
    "Just Dance: Disney Party 2":               "Just Dance® Disney Party 2",
    "Kinect Adventures":                        "Kinect Adventures!",
    "LEGO Star Wars: The Force Awakens":        "LEGO® STAR WARS™: The Force Awakens",
    "LEGO Star Wars: The Skywalker Saga":       "LEGO® Star Wars™: The Skywalker Saga",
    "MONOPOLY Plus":                            "MONOPOLY PLUS",
    "Madden NFL 21":                            "Madden NFL 21 Xbox Series X|S",
    "Madden NFL 25 (2013)":                     "Madden NFL 25",
    "Marvel: Ultimate Alliance (Xbox 360)":     "Marvel Ult. Alliance",
    "Matchpoint: Tennis Championships":         "Matchpoint - Tennis Championships",
    "Outriders":                                "OUTRIDERS",
    "PAYDAY 2: Crimewave Edition":              "PAYDAY 2: CRIMEWAVE EDITION",
    "Pac-Man Museum+":                          "PAC-MAN MUSEUM+",
    "Pinball FX2":                              "Pinball FX2 Windows 10 Edition",
    "Planet Coaster":                           "Planet Coaster: Console Edition",
    "Railway Empire 2":                         "Railway Empire 2 (Win)",
    "Risk":                                     "RISK",
    "Rush: A Disney Pixar Adventure":           "Rush: A DisneyPixar Adventure",
    "The Elder Scrolls V: Skyrim":              "Skyrim",
    "Your Shape: Fitness Evolved 2012":         "Your Shape™ Fitness Evolved 2012",
    "Sea of Thieves":                           "Sea of Thieves: 2026 Edition",
    "Sid Meier's Civilization Revolution":      "Civilization Revolution",
    "Star Wars Battlefront":                    "STAR WARS™ Battlefront™",
    "Star Wars: Squadrons":                     "STAR WARS™: Squadrons",
    "THIEF":                                    "Thief",
    "Tetris Effect: Connected":                 "Tetris® Effect: Connected",
    "The Witcher 3: Wild Hunt - Remastered":    "The Witcher 3: Wild Hunt — Remastered",
    "Tom Clancy's Ghost Recon Wildlands":       "Tom Clancy’s Ghost Recon Wildlands",
    "Tom Clancy's The Division 2":              "Tom Clancy’s The Division 2",
    "Train Sim World 2":                        "Train Sim World® 2",
    "Trivial Pursuit Live!":                    "TRIVIAL PURSUIT LIVE!",
    "Watch_Dogs 2":                             "Watch Dogs®2",
    "You Suck at Parking":                      "You Suck at Parking® Complete Edition",
    "theHunter: Call of the Wild":              "theHunter: Call of the Wild™",
}
MEDIA_TITLES = {
    'Amazon Video', 'VUDU Movies & TV', 'Netflix', 'YouTube',
    'NFL on Xbox One', 'Movies & TV', 'ESPN', 'Hulu',
    'Groove Music', 'TrueAchievements',
}

def main():
    print(f'Reading {TA_XLSX}...')
    ws = openpyxl.load_workbook(TA_XLSX).active
    try:
        with open(TA_FILE, encoding='utf-8') as f:
            out = json.load(f)
    except (OSError, ValueError):
        out = {}
    today, n = date.today().isoformat(), 0
    for r in range(2, ws.max_row + 1):
        name, ach = ws.cell(r, 2).value, ws.cell(r, 3).value
        if not name or not ach or ' of ' not in str(ach) or name in MEDIA_TITLES:
            continue
        try:
            earned, total = (int(x.replace(',', '')) for x in str(ach).split(' of '))
        except ValueError:
            continue
        if total <= 0:
            continue
        out[TA_TO_DASH.get(name, name)] = {'ta_total': total, 'ta_earned': earned, 'ta_synced': today}
        n += 1
    with open(TA_FILE, 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(out.items())), f, ensure_ascii=False, indent=1)
    print(f'  {n} games written to ta-data.json. Push it with GitHub Desktop.')

if __name__ == '__main__':
    main()
