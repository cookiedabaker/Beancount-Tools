#!/usr/bin/env python3
import beangulp

from importers.td import TDSavingsImporter, TDChequingImporter
from settings import TD_ACCOUNTS

TD_IMPORTERS = {
    "savings": TDSavingsImporter, 
    "chequing": TDChequingImporter
}

CONFIG = [
    TD_IMPORTERS[kind](entry["account"], entry["number"])
    for kind, entry in TD_ACCOUNTS.items()
]

if __name__ == "__main__":
    ingest = beangulp.Ingest(CONFIG)
    ingest()
