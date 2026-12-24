"""Fetches files of this repository at one commit and runs them in order: go("deploy/deploy", "lab/connect")."""
def go(*files, ref="main", scope=None):
    import requests
    for f in files:
        r = requests.get(f"https://raw.githubusercontent.com/isaactony/meridian-security/{ref}/{f}.py", timeout=60)
        r.raise_for_status()
        exec(compile(r.text, f, "exec"), scope)
