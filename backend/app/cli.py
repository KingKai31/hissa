"""python -m app.cli create-operator "<name>" | create-lender "<name>"  -> prints the API key once.
python -m app.cli add-key  -> gives the operator of DEV_OPERATOR_KEY the further key in NEW_OPERATOR_KEY."""
import os
import sys

from .db import get_sessionmaker
from .security import add_key, create_operator

if len(sys.argv) == 3 and sys.argv[1] in ("create-operator", "create-lender"):
    role = "lender" if sys.argv[1] == "create-lender" else "operator"
    with get_sessionmaker().begin() as s:
        op, key = create_operator(s, sys.argv[2], role=role)
    print(f"{role}_id={op.id}\napi_key={key}  (store it now; only its hash is kept)")
elif sys.argv[1:] == ["add-key"]:
    with get_sessionmaker().begin() as s:
        op_id = add_key(s, os.environ["DEV_OPERATOR_KEY"], os.environ["NEW_OPERATOR_KEY"])
    print(f"operator_id={op_id} now also accepts NEW_OPERATOR_KEY")
else:
    sys.exit('usage: python -m app.cli create-operator|create-lender "<name>" | add-key')
