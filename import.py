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

if __name__ == "__main__":
    ingest = beangulp.Ingest(CONFIG, hooks=[link_transfers])
    ingest()
