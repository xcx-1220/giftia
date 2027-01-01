"""Closed inventory shared by the game gateway and the next release packer."""
from pathlib import Path

BASELINE = "e667698aa5a5a46355316af7aca23a204a9090b4"
BASELINE_SUM = "c1eae79f5fd3ca8fd1b6bfa10e72bca808bb9f156ad1d7ac01d3937930cd0467"
CHANGES = ("harness/web_gateway.py", "harness/role_service.py", "harness/web/index.html",
           "harness/web/chat.js", "harness/web/chat.css", "harness/web/sw.js")
TOOLS = frozenset(("giftia/__init__.py", "giftia/bond.py", "giftia/cli.py", "giftia/lifespan.py",
                   "giftia/requests.py", "giftia/trigger.py", "giftia/ws.py", "harness/continuity.py",
                   "harness/fixtures.py", "harness/isla-bundle/package.json", "harness/mock_model.py",
                   "harness/pdf_pages.py", "harness/r3_deploy.py", "harness/stage1.py", "harness/stage5_recovery.py",
                   "harness/switch_model.py", "harness/campus_release.py"))
ART = ("april bridge cover date dusk east farewell food garden gift lantern map mood piano picnic platform quiet radio rain seedling things water west winter xiyin")
SCENES = ("auditorium bridge bridgeeye calendar canteen2 canteen3 court eastavenue easttower entry gate "
          "gymwater hum lake mood pittcourt residence southhall street teach track white xiyin")
SCRIPTS = "activities board borrow camera chapter club connection game garden lamp leisure outdoor radio spring story studio term ui walk winter workshop yard-story yard-nights yard-pair yard yard-craft yard-ui"
STYLES = "leisure play radio studio style term yard"
GAME = ("index.html", "art/stamp.svg", "audio/tape.js", "audio/night.mp3", "audio/spring.mp3", "audio/theme.mp3", "audio/winter.mp3",
        *(f"art/{f}.png" for f in ART.split()),
        *(f"campus/{f}.js" for f in SCENES.split()),
        *(f"src/{f}.js" for f in SCRIPTS.split()),
        *(f"src/{f}.css" for f in STYLES.split()))
ADDITIONS = tuple(map(Path, ("harness/campus_files.py", "harness/campus_memory.py", "harness/web_campus.py"))) + tuple(
    Path("game", name) for name in GAME)
