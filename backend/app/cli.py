"""python -m app.cli create-operator "<name>" | create-lender "<name>"  -> prints the API key once."""
import sys

from .db import get_sessionmaker
from .security import create_operator

if len(sys.argv) == 3 and sys.argv[1] in ("create-operator", "create-lender"):
    role = "lender" if sys.argv[1] == "create-lender" else "operator"
    with get_sessionmaker().begin() as s:
        op, key = create_operator(s, sys.argv[2], role=role)
    print(f"{role}_id={op.id}\napi_key={key}  (store it now; only its hash is kept)")
else:
    sys.exit('usage: python -m app.cli create-operator|create-lender "<name>"')
