#!/usr/bin/env python3
import beangulp
from importers.td import TDSavingsImporter

CONFIG = [
    TDSavingsImporter("Assets:TD:Savings"),
]

if __name__ == "__main__":
    ingest = beangulp.Ingest(CONFIG)
    ingest()
