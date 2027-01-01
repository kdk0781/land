"""Read-only artifact sanity check, without exposing credentials or modifying data."""
import sys
from pathlib import Path
import location_hira as H
import location_regional as R
def usable(root):
    root=Path(root)
    if H.checkpoint_progress(root):return True
    base=root/'regional';r=R.read_run(base)
    if r.get('state')=='collecting':
        return bool(H.checkpoint_progress(base/'national-audit')) or any(H.checkpoint_progress(base/c) for c in R.REGIONS)
    # A consumed marker from a successful snapshot must prevent restoration
    # of a stale earlier collecting artifact.
    try:
        if H.load(root/'meta.json').get('state') in ('consumed','restart'):return True
    except (OSError,ValueError,KeyError):pass
    return r.get('state')=='consumed'
if __name__=='__main__':raise SystemExit(0 if usable(sys.argv[1]) else 1)
