#!/usr/bin/env python3
import beangulp

from importers.td import TDSavingsImporter, TDChequingImporter
from importers.link_transfers import link_transfers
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

from importers.td_card import TDCreditCardImporter
from settings import TD_CARD

CONFIG.append(TDCreditCardImporter(TD_CARD["account"], TD_CARD["last4"]))

from importers.td_csv import TDCsvImporter
from settings import TD_CSV

for kind, name_part in TD_CSV.items():
    entry = TD_ACCOUNTS[kind]
    CONFIG.append(TDCsvImporter(entry["account"], kind, name_part,
                                own_numbers=OWN_NUMBERS))

if __name__ == "__main__":
    ingest = beangulp.Ingest(CONFIG, hooks=[link_transfers])
    ingest()
