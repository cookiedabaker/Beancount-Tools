#!/usr/bin/env python3
import beangulp

from importers.td import TDSavingsImporter, TDChequingImporter
from settings import TD_ACCOUNTS

TD_IMPORTERS = {
    "savings": TDSavingsImporter, 
    "chequing": TDChequingImporter
}

OWN_NUMBERS = [entry["number"] for entry in TD_ACCOUNTS.values()]

CONFIG = [
    TD_IMPORTERS[kind](entry["account"], entry["number"], own_numbers=OWN_NUMBERS)
    for kind, entry in TD_ACCOUNTS.items()
]

if __name__ == "__main__":
    ingest = beangulp.Ingest(CONFIG)
    ingest()
