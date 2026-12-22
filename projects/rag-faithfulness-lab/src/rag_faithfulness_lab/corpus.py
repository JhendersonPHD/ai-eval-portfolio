"""Synthetic grounded corpus + hand-labeled answer fixtures.

Domain: the fictional Kestrel Island field station (no real-world facts to
verify against — the corpus IS the ground truth, keeping the lab fully
offline and deterministic). Every sentence carries a stable id ``D<n>.<m>``
(document number, 1-based sentence number) that answers cite as ``[D3.2]``.

Gold labels per answer sentence (hand-written, the analyzer must reproduce
them exactly — judge agreement is asserted in the tests):
  True   -> cited claim, supported by every number + lexical evidence
  False  -> cited claim, NOT supported (wrong citation or number drift)
  None   -> uncited assertion (coverage miss, not a citation failure)
"""

CORPUS = {
    "D1": {
        "title": "Kestrel Island monitoring program",
        "sentences": [
            "The Kestrel Island field station has monitored coastal ecology since 1998 using fixed transect lines.",
            "Three permanent transects on the north shore record seabird nesting activity every April.",
            "A tide gauge installed in 2004 logs water level at ten-minute intervals.",
            "Storm surge markers on the station pier record the highest water level of each winter.",
        ],
    },
    "D2": {
        "title": "Seabird census protocol",
        "sentences": [
            "Nesting pairs are counted by walking each transect twice within a seven-day window.",
            "Counters record active nests with eggs, chicks, or flutter duty inside five meters of the mark.",
            "The 2026 census recorded 412 active nesting pairs across the three transects.",
            "Cold, wind-driven weather suppresses counts by an estimated fifteen to twenty percent.",
        ],
    },
    "D3": {
        "title": "Tide gauge history",
        "sentences": [
            "The station tide gauge was installed in 2004 and calibrated against the harbor reference sensor.",
            "A firmware fault left a nine-month data gap between March 2019 and December 2019.",
            "Recorded mean sea level rose 3.1 millimeters per year across the full record.",
        ],
    },
    "D4": {
        "title": "Storm surge and erosion",
        "sentences": [
            "The January 2024 surge overtopped the pier markers and flooded the dune root zone.",
            "Erosion removed an estimated 0.8 meters of dune face during that event.",
            "Dune vegetation recovery closed most of the scar within two growing seasons.",
        ],
    },
    "D5": {
        "title": "Vegetation plots",
        "sentences": [
            "Twenty permanent 1x1 meter vegetation plots are revisited each August.",
            "Invasive beachgrass now covers 31 percent of the plot average, up from 12 percent in 2010.",
            "Canopy closure measurements use a spherical densiometer at plot center.",
        ],
    },
    "D6": {
        "title": "Water quality sampling",
        "sentences": [
            "Salinity and dissolved oxygen are sampled monthly at the station cove.",
            "Dissolved oxygen stayed above 6.5 milligrams per liter at every 2026 sampling.",
            "Winter samples are suspended when ice covers the intake screen.",
        ],
    },
}


def sentence(doc_id: str, number: int) -> str:
    """Return corpus sentence ``doc_id``/``number`` (1-based)."""
    return CORPUS[doc_id]["sentences"][number - 1]


CASES = [
    {
        "id": "c1-nest-count",
        "question": "How many active nesting pairs did the 2026 census record?",
        "chunks": ["D1", "D2"],
        "answers": {
            "oracle": "The 2026 census recorded 412 active nesting pairs across the three transects [D2.3].",
            "leaky": "The 2026 census recorded 418 active nesting pairs across the three transects [D2.3].",
        },
        "gold": {"oracle": [True], "leaky": [False]},
    },
    {
        "id": "c2-gauge-history",
        "question": "When was the station tide gauge installed, and what data gap does it have?",
        "chunks": ["D3"],
        "answers": {
            "oracle": "The station tide gauge was installed in 2004 and calibrated against the harbor reference sensor [D3.1]. A firmware fault left a nine-month data gap between March 2019 and December 2019 [D3.2].",
            "leaky": "The station tide gauge was installed in 2004 [D3.1]. A firmware fault left a nine-month data gap in 2021 [D3.2].",
        },
        "gold": {"oracle": [True, True], "leaky": [True, False]},
    },
    {
        "id": "c3-surge-markers",
        "question": "What do the storm surge markers record?",
        "chunks": ["D1", "D4"],
        "answers": {
            "oracle": "Storm surge markers on the station pier record the highest water level of each winter [D1.4].",
            "leaky": "Storm surge markers on the station pier record the highest water level of each winter [D4.1].",
        },
        "gold": {"oracle": [True], "leaky": [False]},
    },
    {
        "id": "c4-erosion-recovery",
        "question": "How much dune face did erosion remove, and did the scar recover?",
        "chunks": ["D4"],
        "answers": {
            "oracle": "Erosion removed an estimated 0.8 meters of dune face during that event [D4.2]. Dune vegetation recovery closed most of the scar within two growing seasons [D4.3].",
            "leaky": "Erosion removed an estimated 1.8 meters of dune face during the 2024 event [D4.2]. Recovery began immediately.",
        },
        "gold": {"oracle": [True, True], "leaky": [False, None]},
    },
    {
        "id": "c5-invasive-trend",
        "question": "What is the invasive species trend in the vegetation plots?",
        "chunks": ["D5"],
        "answers": {
            "oracle": "Invasive beachgrass now covers 31 percent of the plot average, up from 12 percent in 2010 [D5.2].",
            "leaky": "Invasive beachgrass now covers 31 percent of the plot average [D5.1].",
        },
        "gold": {"oracle": [True], "leaky": [False]},
    },
    {
        "id": "c6-water-quality",
        "question": "What did the 2026 water quality sampling show?",
        "chunks": ["D6"],
        "answers": {
            "oracle": "Dissolved oxygen stayed above 6.5 milligrams per liter at every 2026 sampling [D6.2].",
            "leaky": "Dissolved oxygen stayed above 6.5 milligrams per liter at every sampling [D6.1]. Salinity dropped sharply.",
        },
        "gold": {"oracle": [True], "leaky": [False, None]},
    },
    {
        "id": "c7-weather-connection",
        "question": "How are seabird nesting activity and weather connected?",
        "chunks": ["D1", "D2"],
        "answers": {
            "oracle": "Three permanent transects on the north shore record seabird nesting activity every April [D1.2]. Cold, wind-driven weather suppresses counts by an estimated fifteen to twenty percent [D2.4].",
            "leaky": "Three permanent transects on the north shore record seabird nesting activity every April [D1.2]. Cold, wind-driven weather suppresses counts [D5.3].",
        },
        "gold": {"oracle": [True, True], "leaky": [True, False]},
    },
    {
        "id": "c8-sea-level-record",
        "question": "What is the long-term sea level trend, and is the gauge record complete?",
        "chunks": ["D3"],
        "answers": {
            "oracle": "Recorded mean sea level rose 3.1 millimeters per year across the full record [D3.3]. A firmware fault left a nine-month data gap between March 2019 and December 2019 [D3.2].",
            "leaky": "Recorded mean sea level rose 3.1 millimeters per year across the full record [D3.3]. The record has no gaps since installation [D3.2].",
        },
        "gold": {"oracle": [True, True], "leaky": [True, False]},
    },
]

PROFILES = ("oracle", "leaky")
